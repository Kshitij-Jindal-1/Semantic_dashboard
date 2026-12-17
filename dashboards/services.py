"""Render widgets by compiling them again for the signed-in principal."""

from __future__ import annotations

import copy
import re
from datetime import date, datetime
from pathlib import Path

from django.conf import settings
from pydantic import ValidationError

from analysis.drivers import SegmentInput, explain_change
from semantic.access import Principal, allowed_metrics
from semantic.compiler import CompiledQuery, compile_query
from semantic.execute import run_query
from semantic.schema import QueryError, QueryRequest, load_model

WIDGET_ID = re.compile(r"^[a-z0-9-]{1,40}$")
TOTAL_METRICS = frozenset({"ticket_volume", "mrr"})


def warehouse_path() -> Path:
    path = Path(settings.WAREHOUSE_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def validate_widget(widget: dict, principal: Principal) -> None:
    if not WIDGET_ID.match(str(widget.get("id", ""))):
        raise QueryError("Widget ids use lowercase letters, numbers, and hyphens.")
    title = str(widget.get("title", "")).strip()
    if not title or len(title) > 80:
        raise QueryError("A widget needs a title of 80 characters or fewer.")
    kind = widget.get("type")
    if kind not in {"kpi", "line", "bar", "table", "driver"}:
        raise QueryError("Unknown widget type.")
    try:
        query = QueryRequest.model_validate(widget.get("query") or {})
    except ValidationError as exc:
        raise QueryError("The query is not a valid request.") from exc
    if kind == "kpi" and query.dimensions:
        raise QueryError("A KPI cannot have dimensions.")
    if kind == "line" and query.dimensions != ["month"]:
        raise QueryError("A line chart needs the month dimension and no other dimension.")
    if kind == "bar" and (len(query.dimensions) != 1 or query.dimensions[0] == "month"):
        raise QueryError("A bar chart needs exactly one dimension, and it cannot be month.")
    if kind == "driver":
        breakdown = widget.get("breakdown_dimension")
        if not breakdown or not widget.get("period_a") or not widget.get("period_b"):
            raise QueryError("A driver card needs a breakdown dimension and two periods.")
        if query.dimensions != [breakdown]:
            raise QueryError("A driver query is grouped only by its breakdown dimension.")
        for period in (widget["period_a"], widget["period_b"]):
            compile_query(
                QueryRequest(
                    metric=query.metric,
                    dimensions=[breakdown],
                    filters=query.filters,
                    from_month=period,
                    to_month=period,
                ),
                principal,
            )
    compile_query(query, principal)


def apply_patch(dashboard, principal: Principal, payload: dict) -> None:
    spec = copy.deepcopy(dashboard.spec)
    title = dashboard.title
    operation = payload.get("op")
    if operation == "set_title":
        title = str(payload.get("dashboard_title", "")).strip()
        if not title or len(title) > 80:
            raise QueryError("The dashboard needs a title of 80 characters or fewer.")
    elif operation == "remove":
        widget_id = payload.get("widget_id") or payload.get("id")
        if not any(widget.get("id") == widget_id for widget in spec):
            raise QueryError("No widget with that id.")
        spec = [widget for widget in spec if widget.get("id") != widget_id]
    elif operation in {"add", "update"}:
        widget = _widget_from_form(payload) if "widget" not in payload else payload["widget"]
        validate_widget(widget, principal)
        if operation == "add":
            if any(item.get("id") == widget["id"] for item in spec):
                raise QueryError("That widget id already exists.")
            spec.append(widget)
        else:
            if not any(item.get("id") == widget["id"] for item in spec):
                raise QueryError("No widget with that id.")
            spec = [widget if item.get("id") == widget["id"] else item for item in spec]
    else:
        raise QueryError("Unknown edit.")
    for widget in spec:
        validate_widget(widget, principal)
    dashboard.versions.create(title=dashboard.title, spec=dashboard.spec)
    dashboard.title = title
    dashboard.spec = spec
    dashboard.save()


def undo(dashboard) -> None:
    version = dashboard.versions.order_by("-id").first()
    if version is None:
        raise QueryError("Nothing to undo.")
    dashboard.title = version.title
    dashboard.spec = version.spec
    dashboard.save()
    version.delete()


def render_dashboard(dashboard, principal: Principal) -> list[dict]:
    path = warehouse_path()
    return [render_widget(widget, principal, path) for widget in dashboard.spec]


def render_widget(widget: dict, principal: Principal, path: Path) -> dict:
    base = {
        "ok": False,
        "id": widget.get("id", ""),
        "title": widget.get("title", "Widget"),
        "type": widget.get("type", ""),
        "metric": (widget.get("query") or {}).get("metric", ""),
        "error": "",
        "access_sql": "",
        "definition": "",
        "sql": "",
        "params_text": "",
        "headers": [],
        "rows": [],
        "kpi": "",
        "sentence": "",
        "effects": [],
        "breakdown_label": _dimension_label(widget.get("breakdown_dimension")),
    }
    try:
        validate_widget(widget, principal)
        query = QueryRequest.model_validate(widget["query"])
        compiled = compile_query(query, principal)
        rows = run_query(path, query, principal)
    except (QueryError, ValidationError) as exc:
        base["error"] = str(exc)
        return base
    rendered = _present(widget, compiled, rows)
    if widget.get("type") == "driver":
        rendered["sentence"], rendered["effects"] = _driver(widget, principal, path)
    return rendered


def chart_specs(rendered: list[dict], widgets: list[dict]) -> list[dict]:
    charts = []
    for widget, item in zip(widgets, rendered):
        if not item["ok"] or widget.get("type") not in {"line", "bar"}:
            continue
        metric = widget["query"]["metric"]
        dimension = "month" if widget["type"] == "line" else widget["query"]["dimensions"][0]
        percent = _percent(metric)
        charts.append(
            {
                "canvas": f"chart-{widget['id']}",
                "type": widget["type"],
                "title": widget["title"],
                "percent": percent,
                "labels": [row["label"] for row in item["chart_rows"]],
                "values": [
                    None if row["raw"] is None else (row["raw"] * 100 if percent else row["raw"])
                    for row in item["chart_rows"]
                ],
            }
        )
        item["chart_dimension"] = dimension
    return charts


def _present(widget: dict, compiled: CompiledQuery, rows: list[dict]) -> dict:
    metric = widget["query"]["metric"]
    headers = []
    display_rows = []
    chart_rows = []
    if rows:
        headers = [key for key in rows[0] if key not in {"numerator", "denominator", "value"}]
        headers.append("value")
        for row in rows:
            label_key = headers[0] if headers[:-1] else None
            display_rows.append(
                [*(str(row[key]) for key in headers[:-1]), format_value(metric, row["value"])]
            )
            if label_key:
                chart_rows.append({"label": str(row[label_key]), "raw": row["value"]})
    kpi = ""
    if widget.get("type") == "kpi":
        kpi = format_value(metric, rows[0]["value"]) if rows else "—"
    return {
        "ok": True,
        "id": widget["id"],
        "title": widget["title"],
        "type": widget["type"],
        "metric": metric,
        "error": "",
        "access_sql": compiled.access_sql,
        "definition": compiled.definition,
        "sql": compiled.sql,
        "params_text": ", ".join(_show(value) for value in compiled.params),
        "headers": headers,
        "rows": display_rows,
        "kpi": kpi,
        "sentence": "",
        "effects": [],
        "chart_rows": chart_rows,
        "breakdown_label": _dimension_label(widget.get("breakdown_dimension")),
    }


def _driver(widget: dict, principal: Principal, path: Path) -> tuple[str, list[dict]]:
    metric = widget["query"]["metric"]
    dimension = widget["breakdown_dimension"]
    kind = "total" if metric in TOTAL_METRICS else "rate"
    filters = widget["query"].get("filters") or []

    def rows_for(period: str) -> list[dict]:
        request = QueryRequest.model_validate(
            {
                "metric": metric,
                "dimensions": [dimension],
                "filters": filters,
                "from": period,
                "to": period,
            }
        )
        return run_query(path, request, principal)

    rows_a = rows_for(widget["period_a"])
    rows_b = rows_for(widget["period_b"])
    if kind == "rate" and any("numerator" not in row or "denominator" not in row for row in rows_a + rows_b):
        return "Breakdown parts are not available for this metric yet.", []
    if kind == "total":
        inputs_a = [SegmentInput(name=str(row[dimension]), value=row["value"]) for row in rows_a]
        inputs_b = [SegmentInput(name=str(row[dimension]), value=row["value"]) for row in rows_b]
    else:
        inputs_a = [
            SegmentInput(name=str(row[dimension]), numerator=row["numerator"], denominator=row["denominator"])
            for row in rows_a
        ]
        inputs_b = [
            SegmentInput(name=str(row[dimension]), numerator=row["numerator"], denominator=row["denominator"])
            for row in rows_b
        ]
    explanation = explain_change(
        metric,
        dimension,
        widget["period_a"],
        widget["period_b"],
        kind,
        inputs_a,
        inputs_b,
    )
    effects = [
        {
            "name": item.name,
            "contribution": format_value(metric, item.contribution),
            "rate_effect": "—" if item.rate_effect is None else format_value(metric, item.rate_effect),
            "mix_effect": "—" if item.mix_effect is None else format_value(metric, item.mix_effect),
            "small": item.small,
        }
        for item in explanation.segments
    ]
    return explanation.sentence, effects


def format_value(metric: str, value: float | None) -> str:
    if value is None:
        return "—"
    if _percent(metric):
        return f"{value * 100:.1f}%"
    if metric in {"mrr", "ticket_volume"} or metric.endswith("_volume"):
        return f"{value:,.0f}"
    return f"{value:.1f}"


def _dimension_label(name: str | None) -> str:
    if not name:
        return "Segment"
    payload = load_model().dimensions.get(name) or {}
    return str(payload.get("label", name))


def _percent(metric: str) -> bool:
    return metric.endswith("_rate") or metric in {"csat", "nps"}


def _show(value: object) -> str:
    if isinstance(value, datetime):
        return value.isoformat(sep=" ")
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def _widget_from_form(payload: dict) -> dict:
    dimensions = [part.strip() for part in str(payload.get("dimensions", "")).split(",") if part.strip()]
    kind = str(payload.get("type", "")).strip()
    breakdown = str(payload.get("breakdown_dimension", "")).strip()
    if kind == "driver" and breakdown:
        dimensions = [breakdown]
    return {
        "id": str(payload.get("widget_id") or payload.get("id") or "").strip(),
        "type": kind,
        "title": str(payload.get("title", "")).strip(),
        "breakdown_dimension": breakdown or None,
        "period_a": str(payload.get("period_a", "")).strip() or None,
        "period_b": str(payload.get("period_b", "")).strip() or None,
        "query": {
            "metric": str(payload.get("metric", "")).strip(),
            "dimensions": dimensions,
            "filters": [],
            "from": str(payload.get("from", "")).strip(),
            "to": str(payload.get("to", "")).strip(),
        },
    }


def catalog_for(principal: Principal) -> list[dict]:
    model = load_model()
    allowed = allowed_metrics(principal)
    return [
        {"name": name, "label": metric.label}
        for name, metric in model.metrics.items()
        if name in allowed
    ]
