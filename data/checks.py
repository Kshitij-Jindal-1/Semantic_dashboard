"""Quality checks for the synthetic warehouse. Numbers come from SQL, not from a model."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

import duckdb

from data.generate import TODAY, WINDOW_END, WINDOW_START

ALLOWED = {
    "region": ("North", "South", "East", "West"),
    "segment": ("startup", "mid_market", "enterprise"),
    "plan": ("starter", "growth", "scale"),
    "priority": ("low", "normal", "high", "urgent"),
    "category": ("billing", "access", "performance", "how_to"),
}


@dataclass(frozen=True)
class CheckResult:
    name: str
    passed: bool
    detail: str


def run_checks(db_path: Path) -> list[CheckResult]:
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        return [
            _no_negative_duration(con),
            _no_negative_mrr(con),
            _scores_in_range(con),
            _churn_after_start(con),
            _no_orphan_keys(con),
            _sla_hours_positive(con),
            _allowed_values(con),
            _closed_months(con),
            _survey_score_coverage(con),
        ]
    finally:
        con.close()


def _scalar(con: duckdb.DuckDBPyConnection, sql: str) -> int:
    value = con.execute(sql).fetchone()[0]
    return int(value or 0)


def _no_negative_duration(con: duckdb.DuckDBPyConnection) -> CheckResult:
    bad = _scalar(
        con,
        """
        SELECT COUNT(*) FROM tickets
        WHERE resolved_at IS NOT NULL AND resolved_at < opened_at
        """,
    )
    return CheckResult("no_negative_duration", bad == 0, f"{bad} tickets resolve before they open.")


def _no_negative_mrr(con: duckdb.DuckDBPyConnection) -> CheckResult:
    bad = _scalar(con, "SELECT COUNT(*) FROM subscriptions WHERE mrr < 0")
    return CheckResult("no_negative_mrr", bad == 0, f"{bad} subscription rows have negative MRR.")


def _scores_in_range(con: duckdb.DuckDBPyConnection) -> CheckResult:
    bad = _scalar(
        con,
        """
        SELECT COUNT(*) FROM surveys
        WHERE score IS NOT NULL AND (
            type NOT IN ('csat', 'nps')
            OR (type = 'csat' AND (score < 1 OR score > 5))
            OR (type = 'nps' AND (score < 0 OR score > 10))
        )
        """,
    )
    return CheckResult("scores_in_range", bad == 0, f"{bad} survey scores are outside the scale or have an unknown type.")


def _churn_after_start(con: duckdb.DuckDBPyConnection) -> CheckResult:
    bad = _scalar(
        con,
        "SELECT COUNT(*) FROM customers WHERE churn_date IS NOT NULL AND churn_date < start_date",
    )
    return CheckResult("churn_after_start", bad == 0, f"{bad} customers churn before they start.")


def _no_orphan_keys(con: duckdb.DuckDBPyConnection) -> CheckResult:
    orphans = _scalar(
        con,
        """
        SELECT
            (SELECT COUNT(*) FROM tickets t LEFT JOIN customers c ON c.id = t.customer_id WHERE c.id IS NULL)
          + (SELECT COUNT(*) FROM surveys s LEFT JOIN customers c ON c.id = s.customer_id WHERE c.id IS NULL)
          + (SELECT COUNT(*) FROM subscriptions sub LEFT JOIN customers c ON c.id = sub.customer_id WHERE c.id IS NULL)
        """,
    )
    return CheckResult("no_orphan_keys", orphans == 0, f"{orphans} rows point at a missing customer.")


def _sla_hours_positive(con: duckdb.DuckDBPyConnection) -> CheckResult:
    bad = _scalar(con, "SELECT COUNT(*) FROM tickets WHERE sla_hours <= 0 OR sla_hours > 72")
    return CheckResult("sla_hours_positive", bad == 0, f"{bad} tickets have SLA hours outside 1 to 72.")


def _allowed_values(con: duckdb.DuckDBPyConnection) -> CheckResult:
    problems: list[str] = []
    for column, allowed in (
        ("region", ALLOWED["region"]),
        ("segment", ALLOWED["segment"]),
        ("plan", ALLOWED["plan"]),
    ):
        found = [row[0] for row in con.execute(f"SELECT DISTINCT {column} FROM customers").fetchall()]
        extra = sorted(set(found) - set(allowed))
        if extra:
            problems.append(f"{column}: {extra}")
    for column, allowed in (("priority", ALLOWED["priority"]), ("category", ALLOWED["category"])):
        found = [row[0] for row in con.execute(f"SELECT DISTINCT {column} FROM tickets").fetchall()]
        extra = sorted(set(found) - set(allowed))
        if extra:
            problems.append(f"{column}: {extra}")
    return CheckResult(
        "allowed_values",
        not problems,
        "All labels are in the known sets." if not problems else "; ".join(problems),
    )


def _as_date(value: date | datetime) -> date:
    if isinstance(value, datetime):
        return value.date()
    return value


def _closed_months(con: duckdb.DuckDBPyConnection) -> CheckResult:
    ticket_min, ticket_max = con.execute("SELECT MIN(opened_at), MAX(opened_at) FROM tickets").fetchone()
    sub_min, sub_max = con.execute("SELECT MIN(month), MAX(month) FROM subscriptions").fetchone()
    survey_min, survey_max = con.execute("SELECT MIN(sent_at), MAX(sent_at) FROM surveys").fetchone()
    future_resolved = _scalar(
        con,
        f"SELECT COUNT(*) FROM tickets WHERE resolved_at >= TIMESTAMP '{TODAY.isoformat()}'",
    )
    ok = (
        _as_date(ticket_min) >= WINDOW_START
        and _as_date(ticket_max) < TODAY
        and _as_date(survey_min) >= WINDOW_START
        and _as_date(survey_max) < TODAY
        and _as_date(sub_min) >= WINDOW_START
        and _as_date(sub_max) <= WINDOW_END
        and future_resolved == 0
    )
    detail = (
        f"Tickets {ticket_min} to {ticket_max}; surveys {survey_min} to {survey_max}; "
        f"subscription months {sub_min} to {sub_max}."
    )
    return CheckResult("closed_months", ok, detail)


def _survey_score_coverage(con: duckdb.DuckDBPyConnection) -> CheckResult:
    nulls, total = con.execute(
        "SELECT SUM(CASE WHEN score IS NULL THEN 1 ELSE 0 END), COUNT(*) FROM surveys"
    ).fetchone()
    fraction = 0.0 if not total else float(nulls) / float(total)
    ok = 0.02 <= fraction <= 0.05
    return CheckResult(
        "survey_score_coverage",
        ok,
        f"Intentional coverage gap: {fraction:.2%} of surveys have no score.",
    )
