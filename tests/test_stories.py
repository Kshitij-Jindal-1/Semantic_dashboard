"""The driver math recovers the three stories from the warehouse."""

from __future__ import annotations

from pathlib import Path

import pytest

from analysis.drivers import SegmentInput, explain_change
from data.generate import generate
from semantic.access import USERS
from semantic.execute import run_query
from semantic.schema import QueryRequest


@pytest.fixture(scope="module")
def warehouse(tmp_path_factory):
    path = tmp_path_factory.mktemp("stories") / "warehouse.duckdb"
    generate(path)
    return path


def _inputs(rows: list[dict], dimension: str, kind: str) -> list[SegmentInput]:
    if kind == "total":
        return [SegmentInput(name=str(row[dimension]), value=row["value"]) for row in rows]
    return [
        SegmentInput(name=str(row[dimension]), numerator=row["numerator"], denominator=row["denominator"])
        for row in rows
    ]


def _query(metric: str, dimension: str, month: str) -> QueryRequest:
    return QueryRequest.model_validate(
        {"metric": metric, "dimensions": [dimension], "from": month, "to": month}
    )


def test_west_sla_rise_is_mix(warehouse: Path):
    august = run_query(warehouse, _query("sla_breach_rate", "priority", "2026-08"), USERS["support.west"])
    october = run_query(warehouse, _query("sla_breach_rate", "priority", "2026-10"), USERS["support.west"])
    result = explain_change(
        "sla_breach_rate",
        "priority",
        "2026-08",
        "2026-10",
        "rate",
        _inputs(august, "priority", "rate"),
        _inputs(october, "priority", "rate"),
    )
    assert result.total_change == pytest.approx(0.365 - (40 / 220))
    assert result.rate_effect == pytest.approx(0.0, abs=1e-9)
    assert result.mix_effect == pytest.approx(result.total_change)
    assert "contributed" in result.sentence
    assert "mix contributed more than rate" in result.sentence
    assert "caused" not in result.sentence


def test_enterprise_csat_drop_is_rate(warehouse: Path):
    june = run_query(warehouse, _query("csat", "segment", "2026-06"), USERS["cs.east"])
    september = run_query(warehouse, _query("csat", "segment", "2026-09"), USERS["cs.east"])
    result = explain_change(
        "csat",
        "segment",
        "2026-06",
        "2026-09",
        "rate",
        _inputs(june, "segment", "rate"),
        _inputs(september, "segment", "rate"),
    )
    enterprise = next(item for item in result.segments if item.name == "enterprise")
    assert result.total_change == pytest.approx(-1 / 6)
    assert result.mix_effect == pytest.approx(0.0, abs=1e-9)
    assert enterprise.mix_effect == pytest.approx(0.0, abs=1e-9)
    assert enterprise.rate_effect == pytest.approx(-1 / 6)
    assert "rate contributed more than mix" in result.sentence
    assert "caused" not in result.sentence


def test_plan_mrr_move_is_a_total(warehouse: Path):
    april = run_query(warehouse, _query("mrr", "plan", "2026-04"), USERS["finance"])
    july = run_query(warehouse, _query("mrr", "plan", "2026-07"), USERS["finance"])
    result = explain_change(
        "mrr",
        "plan",
        "2026-04",
        "2026-07",
        "total",
        _inputs(april, "plan", "total"),
        _inputs(july, "plan", "total"),
    )
    by_name = {item.name: item.contribution for item in result.segments}
    assert by_name["starter"] == pytest.approx(-3000)
    assert by_name["growth"] == pytest.approx(7200)
    assert by_name["scale"] == pytest.approx(0)
    assert result.rate_effect is None
    assert "growth contributed 7200" in result.sentence
    assert "caused" not in result.sentence
