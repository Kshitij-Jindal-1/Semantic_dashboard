"""Row and metric access is enforced by the compiler, not by the caller."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from semantic.access import USERS, dimension_values, visible_catalog
from semantic.compiler import compile_query
from semantic.execute import run_query
from semantic.schema import QueryError, QueryRequest
from tests.fixtures import build_fixture

SUPPORT = USERS["support.west"]
CS = USERS["cs.east"]
FINANCE = USERS["finance"]


@pytest.fixture(scope="module")
def fixture_db(tmp_path_factory):
    path = tmp_path_factory.mktemp("access") / "fixture.duckdb"
    build_fixture(path)
    return path


def _request(metric: str, **extra) -> QueryRequest:
    payload = {"metric": metric, "from": "2026-08", "to": "2026-08"}
    payload.update(extra)
    return QueryRequest.model_validate(payload)


def test_hidden_metric_is_refused(fixture_db: Path):
    with pytest.raises(QueryError, match="not available"):
        compile_query(_request("mrr", **{"from": "2026-05", "to": "2026-05"}), SUPPORT)
    with pytest.raises(QueryError, match="not available"):
        compile_query(_request("csat"), FINANCE)
    with pytest.raises(QueryError, match="not available"):
        compile_query(_request("mrr", **{"from": "2026-05", "to": "2026-05"}), CS)


def test_support_sees_only_west_rows(fixture_db: Path):
    compiled = compile_query(_request("ticket_volume"), SUPPORT)
    assert compiled.access_sql == "c.region = ?"
    assert "West" in compiled.params
    rows = run_query(fixture_db, _request("ticket_volume"), SUPPORT)
    assert rows[0]["value"] == pytest.approx(3.0)


def test_region_outside_access_is_a_loud_refusal():
    with pytest.raises(QueryError, match="outside this role"):
        compile_query(
            _request("ticket_volume", filters=[{"dim": "region", "op": "in", "values": ["East"]}]),
            SUPPORT,
        )
    with pytest.raises(QueryError, match="outside this role"):
        compile_query(
            _request(
                "ticket_volume",
                filters=[{"dim": "region", "op": "not_in", "values": ["West"]}],
            ),
            SUPPORT,
        )


def test_not_in_on_another_dimension_cannot_drop_the_region_predicate(fixture_db: Path):
    request = _request(
        "ticket_volume",
        filters=[{"dim": "priority", "op": "not_in", "values": ["low"]}],
    )
    compiled = compile_query(request, SUPPORT)
    assert compiled.access_sql == "c.region = ?"
    rows = run_query(fixture_db, request, SUPPORT)
    assert rows[0]["value"] == pytest.approx(2.0)


def test_finance_sees_every_region_and_only_its_metrics(fixture_db: Path):
    compiled = compile_query(_request("mrr", **{"from": "2026-05", "to": "2026-05"}), FINANCE)
    assert compiled.access_sql == "TRUE"
    assert "c.region = ?" not in compiled.sql
    rows = run_query(fixture_db, _request("mrr", **{"from": "2026-05", "to": "2026-05"}), FINANCE)
    assert rows[0]["value"] == pytest.approx(330.0)
    narrowed = run_query(
        fixture_db,
        _request(
            "mrr",
            filters=[{"dim": "region", "op": "not_in", "values": ["West"]}],
            **{"from": "2026-05", "to": "2026-05"},
        ),
        FINANCE,
    )
    assert narrowed[0]["value"] == pytest.approx(80.0)
    names = {item["name"] for item in visible_catalog(FINANCE)}
    assert names == {"mrr", "churn_rate"}


def test_cs_manager_can_use_nps_and_churn_inside_the_east(fixture_db: Path):
    nps = run_query(fixture_db, _request("nps"), CS)
    assert nps[0]["denominator"] == pytest.approx(2.0)
    churn = run_query(fixture_db, _request("churn_rate", **{"from": "2026-06", "to": "2026-06"}), CS)
    assert churn[0]["value"] == pytest.approx(1.0)
    tickets = run_query(fixture_db, _request("ticket_volume"), CS)
    assert tickets[0]["value"] == pytest.approx(1.0)


def test_invalid_dimension_and_smuggled_fields_are_refused():
    with pytest.raises(QueryError, match="not a valid filter"):
        compile_query(
            _request("csat", filters=[{"dim": "priority", "op": "in", "values": ["high"]}]),
            SUPPORT,
        )
    with pytest.raises(ValidationError):
        QueryRequest.model_validate(
            {"metric": "mrr", "from": "2026-05", "to": "2026-05", "sql": "select 1"}
        )
    with pytest.raises(ValidationError):
        QueryRequest.model_validate(
            {"metric": "mrr", "from": "2026-05", "to": "2026-05", "user": "finance"}
        )
    with pytest.raises(QueryError, match="Unknown metric"):
        compile_query(_request("ticket_volume; DROP TABLE tickets"), SUPPORT)


def test_dimension_values_hide_other_regions():
    assert dimension_values(SUPPORT, "region") == ["West"]
    assert dimension_values(FINANCE, "region") == ["North", "South", "East", "West"]
    assert "mrr" not in {item["name"] for item in visible_catalog(SUPPORT)}
    assert "nps" not in {item["name"] for item in visible_catalog(SUPPORT)}
