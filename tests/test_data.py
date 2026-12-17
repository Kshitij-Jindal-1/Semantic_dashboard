"""The seeded warehouse is stable, clean, and contains the three planted stories."""

from __future__ import annotations

import re
from pathlib import Path

import duckdb

from data.checks import run_checks
from data.generate import TODAY, fingerprint, generate

STORIES = Path(__file__).resolve().parents[1] / "data" / "stories.md"


def _numbers() -> dict[str, float]:
    found = {}
    for line in STORIES.read_text(encoding="utf-8").splitlines():
        match = re.match(r"- ([a-z0-9_]+): ([0-9.]+)", line)
        if match:
            found[match.group(1)] = float(match.group(2))
    return found


def test_same_seed_same_fingerprint(tmp_path: Path):
    first = tmp_path / "one.duckdb"
    second = tmp_path / "two.duckdb"
    generate(first)
    generate(second)
    assert fingerprint(first) == fingerprint(second)
    digest = re.search(r"sha256: ([0-9a-f]{64})", STORIES.read_text(encoding="utf-8"))
    assert digest is not None
    assert fingerprint(first) == digest.group(1)


def test_quality_checks_pass(tmp_path: Path):
    path = tmp_path / "warehouse.duckdb"
    generate(path)
    results = run_checks(path)
    failed = [item for item in results if not item.passed]
    assert failed == []
    coverage = next(item for item in results if item.name == "survey_score_coverage")
    assert "Intentional coverage gap" in coverage.detail


def test_planted_stories_match_raw_sql(tmp_path: Path):
    path = tmp_path / "warehouse.duckdb"
    generate(path)
    expected = _numbers()
    connection = duckdb.connect(str(path), read_only=True)
    try:
        sla = {
            month: (count, breaches, high_urgent)
            for month, count, breaches, high_urgent in connection.execute(
                """
                SELECT strftime(opened_at, '%Y-%m'),
                       COUNT(*),
                       SUM(CASE
                             WHEN resolved_at IS NULL
                               OR epoch(resolved_at) > epoch(opened_at) + sla_hours * 3600
                             THEN 1 ELSE 0 END),
                       SUM(CASE WHEN priority IN ('high', 'urgent') THEN 1 ELSE 0 END)
                FROM tickets t
                JOIN customers c ON c.id = t.customer_id
                WHERE c.region = 'West'
                  AND strftime(opened_at, '%Y-%m') IN ('2026-08', '2026-10')
                  AND epoch(opened_at) + sla_hours * 3600 < epoch(?)
                GROUP BY 1
                ORDER BY 1
                """,
                [TODAY],
            ).fetchall()
        }
        rates = connection.execute(
            """
            SELECT strftime(opened_at, '%Y-%m'), priority,
                   SUM(CASE
                         WHEN resolved_at IS NULL
                           OR epoch(resolved_at) > epoch(opened_at) + sla_hours * 3600
                         THEN 1 ELSE 0 END) * 1.0 / COUNT(*)
            FROM tickets t
            JOIN customers c ON c.id = t.customer_id
            WHERE c.region = 'West'
              AND strftime(opened_at, '%Y-%m') IN ('2026-08', '2026-10')
            GROUP BY 1, 2
            """,
        ).fetchall()
        csat = {
            (month, segment): (good, total)
            for month, segment, good, total in connection.execute(
                """
                SELECT strftime(sent_at, '%Y-%m'), c.segment,
                       SUM(CASE WHEN score >= 4 THEN 1 ELSE 0 END),
                       COUNT(*)
                FROM surveys s
                JOIN customers c ON c.id = s.customer_id
                WHERE c.region = 'East' AND type = 'csat' AND score IS NOT NULL
                  AND strftime(sent_at, '%Y-%m') IN ('2026-06', '2026-09')
                GROUP BY 1, 2
                """
            ).fetchall()
        }
        mrr = {
            (month, plan): total
            for month, plan, total in connection.execute(
                """
                SELECT strftime(month, '%Y-%m'), c.plan, SUM(mrr)
                FROM subscriptions s
                JOIN customers c ON c.id = s.customer_id
                WHERE month IN (DATE '2026-04-01', DATE '2026-07-01')
                GROUP BY 1, 2
                """
            ).fetchall()
        }
        latest = connection.execute("SELECT MAX(opened_at) FROM tickets").fetchone()[0]
    finally:
        connection.close()

    assert sla["2026-08"][0] == expected["west_tickets_2026_08"]
    assert sla["2026-08"][1] == expected["west_breaches_2026_08"]
    assert sla["2026-10"][0] == expected["west_tickets_2026_10"]
    assert sla["2026-10"][1] == expected["west_breaches_2026_10"]
    assert sla["2026-08"][1] / sla["2026-08"][0] == pytest_approx(expected["west_sla_2026_08"])
    assert sla["2026-10"][1] / sla["2026-10"][0] == pytest_approx(expected["west_sla_2026_10"])
    assert sla["2026-08"][2] / sla["2026-08"][0] == pytest_approx(expected["west_high_urgent_share_2026_08"])
    assert sla["2026-10"][2] / sla["2026-10"][0] == pytest_approx(expected["west_high_urgent_share_2026_10"])

    by_priority: dict[str, dict[str, float]] = {}
    for month, priority, rate in rates:
        by_priority.setdefault(priority, {})[month] = rate
    for priority, months in by_priority.items():
        assert months["2026-08"] == pytest_approx(months["2026-10"])

    for segment in ("enterprise", "startup", "mid_market"):
        assert csat[("2026-06", segment)][1] == expected["east_segment_responses"]
        assert csat[("2026-09", segment)][1] == expected["east_segment_responses"]
    assert csat[("2026-06", "enterprise")][0] / 40 == pytest_approx(expected["east_enterprise_csat_2026_06"])
    assert csat[("2026-09", "enterprise")][0] / 40 == pytest_approx(expected["east_enterprise_csat_2026_09"])
    june_good = sum(csat[("2026-06", segment)][0] for segment in ("enterprise", "startup", "mid_market"))
    sept_good = sum(csat[("2026-09", segment)][0] for segment in ("enterprise", "startup", "mid_market"))
    assert june_good / 120 == pytest_approx(expected["east_csat_2026_06"])
    assert sept_good / 120 == pytest_approx(expected["east_csat_2026_09"])

    assert mrr[("2026-04", "starter")] == expected["starter_mrr_2026_04"]
    assert mrr[("2026-07", "starter")] == expected["starter_mrr_2026_07"]
    assert mrr[("2026-04", "growth")] == expected["growth_mrr_2026_04"]
    assert mrr[("2026-07", "growth")] == expected["growth_mrr_2026_07"]
    assert mrr[("2026-04", "scale")] == expected["scale_mrr_2026_04"]
    assert mrr[("2026-07", "scale")] == expected["scale_mrr_2026_07"]
    assert latest.date() < TODAY


def pytest_approx(value: float):
    import pytest

    return pytest.approx(value, abs=1e-9)
