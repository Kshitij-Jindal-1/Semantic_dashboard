"""Who can see which metrics and which rows. Identity is a Principal, never a prompt."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from semantic.schema import QueryError, iter_months, load_model, parse_month

Role = Literal["support_lead", "cs_manager", "finance"]

SUPPORT_METRICS = frozenset(
    {"ticket_volume", "avg_resolution_hours", "sla_breach_rate", "csat"}
)
CS_METRICS = SUPPORT_METRICS | frozenset({"nps", "churn_rate"})
FINANCE_METRICS = frozenset({"mrr", "churn_rate"})
ROLE_METRICS = {
    "support_lead": SUPPORT_METRICS,
    "cs_manager": CS_METRICS,
    "finance": FINANCE_METRICS,
}


@dataclass(frozen=True)
class Principal:
    user_id: str
    role: Role
    region: str | None


USERS: dict[str, Principal] = {
    "support.west": Principal("support.west", "support_lead", "West"),
    "cs.east": Principal("cs.east", "cs_manager", "East"),
    "finance": Principal("finance", "finance", None),
}


def allowed_metrics(principal: Principal) -> frozenset[str]:
    return ROLE_METRICS[principal.role]


def visible_catalog(principal: Principal) -> list[dict]:
    model = load_model()
    allowed = allowed_metrics(principal)
    catalog = []
    for name, metric in model.metrics.items():
        if name not in allowed:
            continue
        catalog.append(
            {
                "name": name,
                "label": metric.label,
                "definition": metric.definition,
                "dimensions": list(metric.dimensions),
                "driver": metric.driver,
            }
        )
    return catalog


def dimension_values(principal: Principal, dim: str) -> list[str]:
    model = load_model()
    if dim not in model.dimensions:
        raise QueryError(f"Unknown dimension {dim}.")
    if dim == "month":
        start = parse_month(model.min_month)
        end = parse_month(model.max_month)
        return [value.strftime("%Y-%m") for value in iter_months(start, end)]
    values = list(model.dimensions[dim]["values"])
    if dim == "region" and principal.region is not None:
        return [principal.region]
    return values
