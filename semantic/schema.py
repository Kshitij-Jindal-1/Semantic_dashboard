"""Request objects and the structured semantic model. No SQL is accepted or stored."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator

MONTH_RE = re.compile(r"^\d{4}-\d{2}$")
MODEL_PATH = Path(__file__).with_name("model.yaml")
METRIC_NAMES = (
    "ticket_volume",
    "avg_resolution_hours",
    "sla_breach_rate",
    "csat",
    "nps",
    "mrr",
    "churn_rate",
)
DIMENSION_NAMES = ("month", "region", "segment", "plan", "priority", "category")


class QueryError(Exception):
    """The request is refused. The message is safe to show to the user."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class Filter(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dim: str
    op: Literal["in", "not_in"]
    values: list[str]

    @field_validator("values")
    @classmethod
    def values_not_empty(cls, values: list[str]) -> list[str]:
        if not values:
            raise ValueError("Filter values cannot be empty.")
        return values


class QueryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)
    metric: str
    dimensions: list[str] = Field(default_factory=list)
    filters: list[Filter] = Field(default_factory=list)
    from_month: str = Field(alias="from")
    to_month: str = Field(alias="to")


@dataclass(frozen=True)
class MetricDef:
    name: str
    label: str
    kind: str
    fact: str
    definition: str
    dimensions: tuple[str, ...]
    driver: str


@dataclass(frozen=True)
class SemanticModel:
    today: date
    min_month: str
    max_month: str
    dimensions: dict
    metrics: dict[str, MetricDef]


def parse_month(text: str) -> date:
    if not MONTH_RE.match(text or ""):
        raise QueryError(f"Months must look like YYYY-MM, not {text!r}.")
    year, month = int(text[:4]), int(text[5:])
    if not 1 <= month <= 12:
        raise QueryError(f"{text} is not a real month.")
    return date(year, month, 1)


def next_month(value: date) -> date:
    if value.month == 12:
        return date(value.year + 1, 1, 1)
    return date(value.year, value.month + 1, 1)


def iter_months(start: date, end_inclusive: date) -> list[date]:
    months: list[date] = []
    cursor = start
    while cursor <= end_inclusive:
        months.append(cursor)
        cursor = next_month(cursor)
    return months


@lru_cache(maxsize=1)
def load_model() -> SemanticModel:
    text = MODEL_PATH.read_text(encoding="utf-8")
    if "select" in text.lower():
        raise ValueError("model.yaml must not contain SQL.")
    raw = yaml.safe_load(text)
    dimensions = raw["dimensions"]
    missing_dims = [name for name in DIMENSION_NAMES if name not in dimensions]
    if missing_dims:
        raise ValueError(f"model.yaml is missing dimensions: {missing_dims}")
    metrics: dict[str, MetricDef] = {}
    for name in METRIC_NAMES:
        payload = raw["metrics"][name]
        metrics[name] = MetricDef(
            name=name,
            label=payload["label"],
            kind=payload["kind"],
            fact=payload["fact"],
            definition=payload["definition"],
            dimensions=tuple(payload["dimensions"]),
            driver=payload["driver"],
        )
        if metrics[name].driver not in {"rate", "total"}:
            raise ValueError(f"{name} has an unknown driver kind.")
        if metrics[name].kind not in {"count", "mean", "ratio", "sum"}:
            raise ValueError(f"{name} has an unknown metric kind.")
    return SemanticModel(
        today=date.fromisoformat(raw["today"]),
        min_month=raw["min_month"],
        max_month=raw["max_month"],
        dimensions=dimensions,
        metrics=metrics,
    )
