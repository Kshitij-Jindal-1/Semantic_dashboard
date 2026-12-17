"""Turn a structured request into one parameterized SELECT. Identifiers come from the model."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from semantic.access import Principal, allowed_metrics
from semantic.schema import (
    QueryError,
    QueryRequest,
    SemanticModel,
    iter_months,
    load_model,
    next_month,
    parse_month,
)

TODAY_AT = datetime(2026, 12, 1)

CUSTOMER_EXPR = {
    "region": "c.region",
    "segment": "c.segment",
    "plan": "c.plan",
}
TICKET_EXPR = {
    **CUSTOMER_EXPR,
    "priority": "t.priority",
    "category": "t.category",
}


@dataclass(frozen=True)
class CompiledQuery:
    sql: str
    params: tuple
    metric: str
    definition: str
    access_sql: str


def compile_query(request: QueryRequest, principal: Principal) -> CompiledQuery:
    model = load_model()
    metric = _validate(request, principal, model)
    start = parse_month(request.from_month)
    end = parse_month(request.to_month)
    if metric.fact == "customers":
        sql, params, access_sql = _compile_churn(request, principal, start, end)
    else:
        sql, params, access_sql = _compile_fact(metric.name, request, principal, start, end)
    return CompiledQuery(
        sql=sql,
        params=tuple(params),
        metric=metric.name,
        definition=metric.definition,
        access_sql=access_sql,
    )


def _validate(request: QueryRequest, principal: Principal, model: SemanticModel):
    if request.metric not in model.metrics:
        raise QueryError(f"Unknown metric {request.metric!r}.")
    metric = model.metrics[request.metric]
    if request.metric not in allowed_metrics(principal):
        raise QueryError(f"{request.metric} is not available for the {principal.role} role.")
    if len(request.dimensions) != len(set(request.dimensions)):
        raise QueryError("Dimensions cannot be repeated.")
    for dim in request.dimensions:
        if dim not in metric.dimensions:
            raise QueryError(f"{dim} is not a valid dimension for {request.metric}.")
    start = parse_month(request.from_month)
    end = parse_month(request.to_month)
    minimum = parse_month(model.min_month)
    maximum = parse_month(model.max_month)
    if start < minimum or end > maximum:
        raise QueryError(
            f"Months must be inside {model.min_month} to {model.max_month}. Partial months are refused."
        )
    if start > end:
        raise QueryError("The from month is after the to month.")
    for item in request.filters:
        if item.dim == "month":
            raise QueryError("Filter months with from and to.")
        if item.dim not in metric.dimensions:
            raise QueryError(f"{item.dim} is not a valid filter for {request.metric}.")
        allowed = dimension_allowed_values(model, item.dim)
        unknown = [value for value in item.values if value not in allowed]
        if unknown:
            raise QueryError(f"Unknown {item.dim} value {unknown[0]!r}.")
        if item.dim == "region" and principal.region is not None:
            if item.op == "not_in" or any(value != principal.region for value in item.values):
                raise QueryError(
                    "That region filter is outside this role's access. "
                    "The request was refused rather than returning an empty result."
                )
    return metric


def dimension_allowed_values(model: SemanticModel, dim: str) -> list[str]:
    return list(model.dimensions[dim]["values"])


def _access(principal: Principal) -> tuple[str, list]:
    if principal.region is None:
        return "TRUE", []
    return "c.region = ?", [principal.region]


def _filter_clauses(request: QueryRequest, expressions: dict[str, str]) -> tuple[list[str], list]:
    clauses: list[str] = []
    params: list = []
    for item in request.filters:
        marks = ", ".join("?" for _ in item.values)
        operator = "IN" if item.op == "in" else "NOT IN"
        clauses.append(f"{expressions[item.dim]} {operator} ({marks})")
        params.extend(item.values)
    return clauses, params


def _projection(dim_parts: list[tuple[str, str]], numerator: str, denominator: str) -> str:
    columns = [f"{expr} AS {name}" for name, expr in dim_parts]
    columns.append(f"{numerator} AS numerator")
    columns.append(f"{denominator} AS denominator")
    return ",\n  ".join(columns)


def _wrap(inner: str, dim_names: list[str]) -> str:
    selected = ", ".join([*dim_names, "numerator", "denominator"])
    order = ""
    if dim_names:
        order = "\nORDER BY " + ", ".join(dim_names)
    return (
        f"SELECT {selected}, numerator / NULLIF(denominator, 0) AS value\n"
        f"FROM (\n{inner}\n) metric_rows\n"
        f"WHERE denominator > 0{order}"
    )


def _dim_parts(request: QueryRequest, expressions: dict[str, str], month_expr: str) -> list[tuple[str, str]]:
    parts = []
    for name in request.dimensions:
        if name == "month":
            parts.append((name, month_expr))
        else:
            parts.append((name, expressions[name]))
    return parts


def _compile_fact(metric: str, request: QueryRequest, principal: Principal, start: date, end: date):
    finish = next_month(end)
    access_sql, access_params = _access(principal)
    if metric in {"ticket_volume", "avg_resolution_hours", "sla_breach_rate"}:
        expressions = TICKET_EXPR
        source = "tickets t JOIN customers c ON c.id = t.customer_id"
    elif metric in {"csat", "nps"}:
        expressions = CUSTOMER_EXPR
        source = "surveys s JOIN customers c ON c.id = s.customer_id"
    elif metric == "mrr":
        expressions = CUSTOMER_EXPR
        source = "subscriptions sub JOIN customers c ON c.id = sub.customer_id"
    else:
        raise QueryError(f"Unknown metric {metric!r}.")

    params: list = []
    where: list[str] = []
    if metric == "ticket_volume":
        month_expr = "strftime(t.opened_at, '%Y-%m')"
        numerator = "CAST(COUNT(*) AS DOUBLE)"
        denominator = "CAST(1 AS DOUBLE)"
        where.append("t.opened_at >= ? AND t.opened_at < ?")
        params.extend([datetime(start.year, start.month, 1), datetime(finish.year, finish.month, 1)])
    elif metric == "avg_resolution_hours":
        month_expr = "strftime(t.resolved_at, '%Y-%m')"
        numerator = "SUM((epoch(t.resolved_at) - epoch(t.opened_at)) / 3600.0)"
        denominator = "CAST(COUNT(*) AS DOUBLE)"
        where.append("t.resolved_at IS NOT NULL AND t.resolved_at >= ? AND t.resolved_at < ?")
        params.extend([datetime(start.year, start.month, 1), datetime(finish.year, finish.month, 1)])
    elif metric == "sla_breach_rate":
        month_expr = "strftime(t.opened_at, '%Y-%m')"
        numerator = (
            "CAST(SUM(CASE WHEN t.resolved_at IS NULL "
            "OR epoch(t.resolved_at) > epoch(t.opened_at) + t.sla_hours * 3600 "
            "THEN 1 ELSE 0 END) AS DOUBLE)"
        )
        denominator = "CAST(COUNT(*) AS DOUBLE)"
        where.append("t.opened_at >= ? AND t.opened_at < ?")
        where.append("epoch(t.opened_at) + t.sla_hours * 3600 < epoch(?)")
        params.extend(
            [datetime(start.year, start.month, 1), datetime(finish.year, finish.month, 1), TODAY_AT]
        )
    elif metric == "csat":
        month_expr = "strftime(s.sent_at, '%Y-%m')"
        numerator = "CAST(SUM(CASE WHEN s.score >= 4 THEN 1 ELSE 0 END) AS DOUBLE)"
        denominator = "CAST(COUNT(*) AS DOUBLE)"
        where.append("s.type = 'csat' AND s.score IS NOT NULL AND s.sent_at >= ? AND s.sent_at < ?")
        params.extend([datetime(start.year, start.month, 1), datetime(finish.year, finish.month, 1)])
    elif metric == "nps":
        month_expr = "strftime(s.sent_at, '%Y-%m')"
        numerator = (
            "CAST(SUM(CASE WHEN s.score >= 9 THEN 1 WHEN s.score <= 6 THEN -1 ELSE 0 END) AS DOUBLE)"
        )
        denominator = "CAST(COUNT(*) AS DOUBLE)"
        where.append("s.type = 'nps' AND s.score IS NOT NULL AND s.sent_at >= ? AND s.sent_at < ?")
        params.extend([datetime(start.year, start.month, 1), datetime(finish.year, finish.month, 1)])
    else:
        month_expr = "strftime(sub.month, '%Y-%m')"
        numerator = "CAST(SUM(sub.mrr) AS DOUBLE)"
        denominator = "CAST(1 AS DOUBLE)"
        where.append("sub.month >= ? AND sub.month < ?")
        params.extend([start, finish])

    where.append(access_sql)
    params.extend(access_params)
    filter_sql, filter_params = _filter_clauses(request, expressions)
    where.extend(filter_sql)
    params.extend(filter_params)
    dim_parts = _dim_parts(request, expressions, month_expr)
    group = ""
    if dim_parts:
        group = "\nGROUP BY " + ", ".join(expr for _name, expr in dim_parts)
    inner = (
        "SELECT\n  "
        + _projection(dim_parts, numerator, denominator)
        + f"\nFROM {source}\nWHERE "
        + " AND ".join(where)
        + group
    )
    return _wrap(inner, [name for name, _expr in dim_parts]), params, access_sql


def _compile_churn(request: QueryRequest, principal: Principal, start: date, end: date):
    access_sql, access_params = _access(principal)
    filter_sql, filter_params = _filter_clauses(request, CUSTOMER_EXPR)
    lost = (
        "CAST(COUNT(DISTINCT CASE WHEN c.churn_date >= {start} AND c.churn_date < {end} "
        "THEN c.id END) AS DOUBLE)"
    )
    active = (
        "CAST(COUNT(DISTINCT CASE WHEN c.start_date < {start} "
        "AND (c.churn_date IS NULL OR c.churn_date >= {start}) THEN c.id END) AS DOUBLE)"
    )
    if "month" in request.dimensions:
        months = iter_months(start, end)
        spine = "\n  UNION ALL\n  ".join("SELECT CAST(? AS DATE) AS month_start" for _ in months)
        params: list = list(months)
        numerator = lost.format(
            start="m.month_start",
            end="m.month_start + INTERVAL 1 MONTH",
        )
        denominator = active.format(start="m.month_start")
        dim_parts = []
        for name in request.dimensions:
            if name == "month":
                dim_parts.append((name, "strftime(m.month_start, '%Y-%m')"))
            else:
                dim_parts.append((name, CUSTOMER_EXPR[name]))
        where = [access_sql, *filter_sql]
        params.extend(access_params)
        params.extend(filter_params)
        group = ", ".join(expr for _name, expr in dim_parts)
        inner = (
            "SELECT\n  "
            + _projection(dim_parts, numerator, denominator)
            + "\nFROM months m\nCROSS JOIN customers c\nWHERE "
            + " AND ".join(where)
            + f"\nGROUP BY {group}"
        )
        sql = (
            "WITH months AS (\n  "
            + spine
            + "\n)\n"
            + _wrap(inner, [name for name, _expr in dim_parts])
        )
        return sql, params, access_sql

    params = [start, next_month(end), start, start]
    numerator = lost.format(start="?", end="?")
    denominator = active.format(start="?")
    dim_parts = [(name, CUSTOMER_EXPR[name]) for name in request.dimensions]
    where = [access_sql, *filter_sql]
    params.extend(access_params)
    params.extend(filter_params)
    group = ""
    if dim_parts:
        group = "\nGROUP BY " + ", ".join(expr for _name, expr in dim_parts)
    inner = (
        "SELECT\n  "
        + _projection(dim_parts, numerator, denominator)
        + "\nFROM customers c\nWHERE "
        + " AND ".join(where)
        + group
    )
    return _wrap(inner, [name for name, _expr in dim_parts]), params, access_sql
