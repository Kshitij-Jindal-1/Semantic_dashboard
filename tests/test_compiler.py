"""Compiler results match hand-written SQL and a hand-checked fixture."""

from __future__ import annotations

from pathlib import Path

import duckdb
import pytest

from semantic.access import Principal
from semantic.execute import run_query
from semantic.schema import QueryRequest, load_model
from tests.fixtures import build_fixture

AUDIT_CS = Principal("audit", "cs_manager", None)
AUDIT_FINANCE = Principal("audit", "finance", None)
GOLDEN = Path(__file__).parent / "golden_sql"

CASES = [
    {
        "name": "ticket_volume",
        "sql": "ticket_volume.sql",
        "principal": AUDIT_CS,
        "request": {"metric": "ticket_volume", "from": "2026-08", "to": "2026-08"},
        "expected": [{"numerator": 4.0, "denominator": 1.0, "value": 4.0}],
    },
    {
        "name": "ticket_volume_by_priority",
        "sql": "ticket_volume_by_priority.sql",
        "principal": AUDIT_CS,
        "request": {
            "metric": "ticket_volume",
            "dimensions": ["priority"],
            "from": "2026-08",
            "to": "2026-08",
        },
        "expected": [
            {"priority": "high", "numerator": 2.0, "denominator": 1.0, "value": 2.0},
            {"priority": "low", "numerator": 2.0, "denominator": 1.0, "value": 2.0},
        ],
    },
    {
        "name": "ticket_volume_high",
        "sql": "ticket_volume_high.sql",
        "principal": AUDIT_CS,
        "request": {
            "metric": "ticket_volume",
            "filters": [{"dim": "priority", "op": "in", "values": ["high"]}],
            "from": "2026-08",
            "to": "2026-08",
        },
        "expected": [{"numerator": 2.0, "denominator": 1.0, "value": 2.0}],
    },
    {
        "name": "avg_resolution_hours",
        "sql": "avg_resolution_hours.sql",
        "principal": AUDIT_CS,
        "request": {"metric": "avg_resolution_hours", "from": "2026-08", "to": "2026-08"},
        "expected": [{"numerator": 51.0, "denominator": 3.0, "value": 17.0}],
    },
    {
        "name": "avg_resolution_hours_by_priority",
        "sql": "avg_resolution_hours_by_priority.sql",
        "principal": AUDIT_CS,
        "request": {
            "metric": "avg_resolution_hours",
            "dimensions": ["priority"],
            "from": "2026-08",
            "to": "2026-08",
        },
        "expected": [
            {"priority": "high", "numerator": 48.0, "denominator": 1.0, "value": 48.0},
            {"priority": "low", "numerator": 3.0, "denominator": 2.0, "value": 1.5},
        ],
    },
    {
        "name": "sla_breach_rate",
        "sql": "sla_breach_rate.sql",
        "principal": AUDIT_CS,
        "request": {"metric": "sla_breach_rate", "from": "2026-08", "to": "2026-08"},
        "expected": [{"numerator": 2.0, "denominator": 4.0, "value": 0.5}],
    },
    {
        "name": "sla_breach_rate_by_region",
        "sql": "sla_breach_rate_by_region.sql",
        "principal": AUDIT_CS,
        "request": {
            "metric": "sla_breach_rate",
            "dimensions": ["region"],
            "from": "2026-08",
            "to": "2026-08",
        },
        "expected": [
            {"region": "East", "numerator": 0.0, "denominator": 1.0, "value": 0.0},
            {"region": "West", "numerator": 2.0, "denominator": 3.0, "value": 2.0 / 3.0},
        ],
    },
    {
        "name": "csat",
        "sql": "csat.sql",
        "principal": AUDIT_CS,
        "request": {"metric": "csat", "from": "2026-08", "to": "2026-08"},
        "expected": [{"numerator": 2.0, "denominator": 3.0, "value": 2.0 / 3.0}],
    },
    {
        "name": "csat_by_segment",
        "sql": "csat_by_segment.sql",
        "principal": AUDIT_CS,
        "request": {"metric": "csat", "dimensions": ["segment"], "from": "2026-08", "to": "2026-08"},
        "expected": [
            {"segment": "enterprise", "numerator": 1.0, "denominator": 2.0, "value": 0.5},
            {"segment": "mid_market", "numerator": 1.0, "denominator": 1.0, "value": 1.0},
        ],
    },
    {
        "name": "nps",
        "sql": "nps.sql",
        "principal": AUDIT_CS,
        "request": {"metric": "nps", "from": "2026-08", "to": "2026-08"},
        "expected": [{"numerator": 0.0, "denominator": 3.0, "value": 0.0}],
    },
    {
        "name": "nps_by_region",
        "sql": "nps_by_region.sql",
        "principal": AUDIT_CS,
        "request": {"metric": "nps", "dimensions": ["region"], "from": "2026-08", "to": "2026-08"},
        "expected": [
            {"region": "East", "numerator": 0.0, "denominator": 2.0, "value": 0.0},
            {"region": "West", "numerator": 0.0, "denominator": 1.0, "value": 0.0},
        ],
    },
    {
        "name": "mrr",
        "sql": "mrr.sql",
        "principal": AUDIT_FINANCE,
        "request": {"metric": "mrr", "from": "2026-05", "to": "2026-05"},
        "expected": [{"numerator": 330.0, "denominator": 1.0, "value": 330.0}],
    },
    {
        "name": "mrr_by_plan",
        "sql": "mrr_by_plan.sql",
        "principal": AUDIT_FINANCE,
        "request": {"metric": "mrr", "dimensions": ["plan"], "from": "2026-05", "to": "2026-05"},
        "expected": [
            {"plan": "growth", "numerator": 80.0, "denominator": 1.0, "value": 80.0},
            {"plan": "scale", "numerator": 200.0, "denominator": 1.0, "value": 200.0},
            {"plan": "starter", "numerator": 50.0, "denominator": 1.0, "value": 50.0},
        ],
    },
    {
        "name": "mrr_may_june",
        "sql": "mrr_may_june.sql",
        "principal": AUDIT_FINANCE,
        "request": {"metric": "mrr", "from": "2026-05", "to": "2026-06"},
        "expected": [{"numerator": 580.0, "denominator": 1.0, "value": 580.0}],
    },
    {
        "name": "churn_rate",
        "sql": "churn_rate.sql",
        "principal": AUDIT_FINANCE,
        "request": {"metric": "churn_rate", "from": "2026-06", "to": "2026-06"},
        "expected": [{"numerator": 1.0, "denominator": 3.0, "value": 1.0 / 3.0}],
    },
    {
        "name": "churn_rate_by_region",
        "sql": "churn_rate_by_region.sql",
        "principal": AUDIT_FINANCE,
        "request": {"metric": "churn_rate", "dimensions": ["region"], "from": "2026-06", "to": "2026-06"},
        "expected": [
            {"region": "East", "numerator": 1.0, "denominator": 1.0, "value": 1.0},
            {"region": "West", "numerator": 0.0, "denominator": 2.0, "value": 0.0},
        ],
    },
    {
        "name": "churn_rate_by_month",
        "sql": "churn_rate_by_month.sql",
        "principal": AUDIT_FINANCE,
        "request": {"metric": "churn_rate", "dimensions": ["month"], "from": "2026-05", "to": "2026-06"},
        "expected": [
            {"month": "2026-05", "numerator": 0.0, "denominator": 3.0, "value": 0.0},
            {"month": "2026-06", "numerator": 1.0, "denominator": 3.0, "value": 1.0 / 3.0},
        ],
    },
]


@pytest.fixture(scope="module")
def fixture_db(tmp_path_factory):
    path = tmp_path_factory.mktemp("fixture") / "fixture.duckdb"
    build_fixture(path)
    return path


def _rows(db_path: Path, sql: str) -> list[dict]:
    connection = duckdb.connect(str(db_path), read_only=True)
    try:
        cursor = connection.execute(sql)
        columns = [item[0] for item in cursor.description]
        rows = []
        for record in cursor.fetchall():
            row = {}
            for column, value in zip(columns, record):
                if column in {"numerator", "denominator", "value"}:
                    row[column] = None if value is None else float(value)
                else:
                    row[column] = value
            rows.append(row)
        return rows
    finally:
        connection.close()


def _assert_rows_close(actual: list[dict], expected: list[dict]) -> None:
    assert len(actual) == len(expected)
    actual_sorted = sorted(actual, key=lambda row: tuple(str(row[key]) for key in sorted(row)))
    expected_sorted = sorted(expected, key=lambda row: tuple(str(row[key]) for key in sorted(row)))
    for got, want in zip(actual_sorted, expected_sorted):
        assert set(got) == set(want)
        for key, value in want.items():
            if isinstance(value, float):
                assert got[key] == pytest.approx(value, abs=1e-9)
            else:
                assert got[key] == value


@pytest.mark.parametrize("case", CASES, ids=[case["name"] for case in CASES])
def test_compiler_matches_hand_sql(fixture_db: Path, case: dict):
    golden = _rows(fixture_db, (GOLDEN / case["sql"]).read_text(encoding="utf-8"))
    _assert_rows_close(golden, case["expected"])
    actual = run_query(fixture_db, QueryRequest.model_validate(case["request"]), case["principal"])
    _assert_rows_close(actual, golden)


def test_model_has_no_sql_and_lists_seven_metrics():
    text = (Path(__file__).resolve().parents[1] / "semantic" / "model.yaml").read_text(encoding="utf-8")
    assert "select" not in text.lower()
    model = load_model()
    assert set(model.metrics) == {
        "ticket_volume",
        "avg_resolution_hours",
        "sla_breach_rate",
        "csat",
        "nps",
        "mrr",
        "churn_rate",
    }
