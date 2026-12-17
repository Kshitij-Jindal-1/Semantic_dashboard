"""Seeded CX warehouse.

The generator is deterministic. Story months are written from fixed counts.
Everything else comes from Random(SEED) and is not allowed to touch those months.
"""

from __future__ import annotations

import hashlib
import random
from datetime import date, datetime, timedelta
from pathlib import Path

import duckdb

SEED = 699
TODAY = date(2026, 12, 1)
WINDOW_START = date(2024, 12, 1)
WINDOW_END = date(2026, 11, 1)
CUSTOMER_START = date(2024, 6, 1)
STORY_CHURN = date(2026, 6, 15)
EXPANSION_MONTH = date(2026, 7, 1)

REGIONS = ("North", "South", "East", "West")
SEGMENTS = ("startup", "mid_market", "enterprise")
PLANS = ("starter", "growth", "scale")
PRIORITIES = ("low", "normal", "high", "urgent")
CATEGORIES = ("billing", "access", "performance", "how_to")

STARTER_MRR = 50.0
GROWTH_MRR = 100.0
GROWTH_MRR_LATER = 160.0
SCALE_MRR = 200.0
N_CUSTOMERS = 360

# West SLA plants. Within each priority the breach rate is identical in both months,
# so a rise in the overall rate is mix, not a change in priority-level rates.
SLA_PLANT = {
    date(2026, 8, 1): (
        ("low", 80, 4),
        ("normal", 80, 8),
        ("high", 40, 16),
        ("urgent", 20, 12),
    ),
    date(2026, 10, 1): (
        ("low", 20, 1),
        ("normal", 40, 4),
        ("high", 80, 32),
        ("urgent", 60, 36),
    ),
}

# CSAT responses per region, for June and September. Counts stay 40 per segment,
# so mix does not move. Enterprise scores get worse in September.
CSAT_PLANT = {
    date(2026, 6, 1): {"enterprise": (34, 6), "startup": (32, 8), "mid_market": (32, 8)},
    date(2026, 9, 1): {"enterprise": (14, 26), "startup": (32, 8), "mid_market": (32, 8)},
}


def month_range(start: date, end: date) -> list[date]:
    months: list[date] = []
    year, month = start.year, start.month
    while (year, month) <= (end.year, end.month):
        months.append(date(year, month, 1))
        if month == 12:
            year += 1
            month = 1
        else:
            month += 1
    return months


def region_of(customer_id: int) -> str:
    return REGIONS[(customer_id - 1) % 4]


def segment_of(customer_id: int) -> str:
    return SEGMENTS[(customer_id - 1) % 3]


def plan_of(customer_id: int) -> str:
    return PLANS[(customer_id - 1) % 3]


def churn_of(customer_id: int) -> date | None:
    if plan_of(customer_id) == "starter" and customer_id % 2 == 0:
        return STORY_CHURN
    return None


def generate(db_path: Path) -> None:
    """Create or replace a DuckDB file. The same seed always writes the same rows."""
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()

    customers = _customers()
    subscriptions = _subscriptions(customers)
    tickets = _tickets(customers)
    surveys = _surveys(customers)

    con = duckdb.connect(str(path))
    try:
        con.execute(
            """
            CREATE TABLE customers (
                id INTEGER PRIMARY KEY,
                region VARCHAR NOT NULL,
                segment VARCHAR NOT NULL,
                plan VARCHAR NOT NULL,
                start_date DATE NOT NULL,
                churn_date DATE
            )
            """
        )
        con.execute(
            """
            CREATE TABLE subscriptions (
                customer_id INTEGER NOT NULL,
                month DATE NOT NULL,
                mrr DOUBLE NOT NULL
            )
            """
        )
        con.execute(
            """
            CREATE TABLE tickets (
                id INTEGER PRIMARY KEY,
                customer_id INTEGER NOT NULL,
                opened_at TIMESTAMP NOT NULL,
                resolved_at TIMESTAMP,
                priority VARCHAR NOT NULL,
                category VARCHAR NOT NULL,
                sla_hours INTEGER NOT NULL
            )
            """
        )
        con.execute(
            """
            CREATE TABLE surveys (
                id INTEGER PRIMARY KEY,
                customer_id INTEGER NOT NULL,
                sent_at TIMESTAMP NOT NULL,
                type VARCHAR NOT NULL,
                score INTEGER
            )
            """
        )
        con.executemany("INSERT INTO customers VALUES (?, ?, ?, ?, ?, ?)", customers)
        con.executemany("INSERT INTO subscriptions VALUES (?, ?, ?)", subscriptions)
        con.executemany("INSERT INTO tickets VALUES (?, ?, ?, ?, ?, ?, ?)", tickets)
        con.executemany("INSERT INTO surveys VALUES (?, ?, ?, ?, ?)", surveys)
    finally:
        con.close()


def _cell(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, float):
        return f"{value:.6f}"
    return str(value)


def fingerprint(db_path: Path) -> str:
    """Hash of every row in a stable order. Two generates must match."""
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        chunks: list[str] = []
        for table, order in (
            ("customers", "id"),
            ("subscriptions", "customer_id, month"),
            ("tickets", "id"),
            ("surveys", "id"),
        ):
            rows = con.execute(f"SELECT * FROM {table} ORDER BY {order}").fetchall()
            lines = ["|".join(_cell(value) for value in row) for row in rows]
            chunks.append(table + "\n" + "\n".join(lines))
    finally:
        con.close()
    return hashlib.sha256("\n".join(chunks).encode()).hexdigest()


def _customers() -> list[tuple]:
    rows = []
    for customer_id in range(1, N_CUSTOMERS + 1):
        rows.append(
            (
                customer_id,
                region_of(customer_id),
                segment_of(customer_id),
                plan_of(customer_id),
                CUSTOMER_START,
                churn_of(customer_id),
            )
        )
    return rows


def _subscriptions(customers: list[tuple]) -> list[tuple]:
    rows: list[tuple] = []
    for customer_id, _region, _segment, plan, _start, churn in customers:
        for month in month_range(WINDOW_START, WINDOW_END):
            if churn is not None and month >= EXPANSION_MONTH:
                continue
            if plan == "starter":
                mrr = STARTER_MRR
            elif plan == "growth":
                mrr = GROWTH_MRR_LATER if month >= EXPANSION_MONTH else GROWTH_MRR
            else:
                mrr = SCALE_MRR
            rows.append((customer_id, month, mrr))
    return rows


def _ids_for(customers: list[tuple], *, region: str | None = None, segment: str | None = None) -> list[int]:
    found = []
    for customer_id, customer_region, customer_segment, _plan, _start, _churn in customers:
        if region is not None and customer_region != region:
            continue
        if segment is not None and customer_segment != segment:
            continue
        found.append(customer_id)
    return found


def _tickets(customers: list[tuple]) -> list[tuple]:
    rows: list[tuple] = []
    next_id = 1
    west_ids = _ids_for(customers, region="West")
    for month, buckets in SLA_PLANT.items():
        for priority, count, breaches in buckets:
            for index in range(count):
                opened = datetime(month.year, month.month, 1 + (index % 27), 10, 0, 0)
                resolved = opened + timedelta(hours=48 if index < breaches else 2)
                rows.append(
                    (
                        next_id,
                        west_ids[index % len(west_ids)],
                        opened,
                        resolved,
                        priority,
                        CATEGORIES[index % len(CATEGORIES)],
                        24,
                    )
                )
                next_id += 1

    rng = random.Random(SEED)
    planted_months = set(SLA_PLANT)
    for month in month_range(WINDOW_START, WINDOW_END):
        for region in REGIONS:
            if region == "West" and month in planted_months:
                continue
            ids = _ids_for(customers, region=region)
            count = 12 + rng.randrange(8)
            for _index in range(count):
                priority = rng.choice(PRIORITIES)
                sla_hours = rng.choice((8, 24, 48, 72))
                opened = datetime(
                    month.year,
                    month.month,
                    1 + rng.randrange(27),
                    8 + rng.randrange(10),
                    0,
                    0,
                )
                breach_p = {"low": 0.05, "normal": 0.10, "high": 0.35, "urgent": 0.55}[priority]
                breach = rng.random() < breach_p
                if breach and rng.random() < 0.15:
                    resolved = None
                elif breach:
                    resolved = opened + timedelta(hours=sla_hours + 1 + rng.randrange(20))
                else:
                    resolved = opened + timedelta(hours=1 + rng.randrange(max(1, sla_hours // 2)))
                if resolved is not None and resolved >= datetime(TODAY.year, TODAY.month, TODAY.day):
                    resolved = None
                rows.append(
                    (
                        next_id,
                        ids[rng.randrange(len(ids))],
                        opened,
                        resolved,
                        priority,
                        rng.choice(CATEGORIES),
                        sla_hours,
                    )
                )
                next_id += 1
    return rows


def _surveys(customers: list[tuple]) -> list[tuple]:
    rows: list[tuple] = []
    next_id = 1
    for month, by_segment in CSAT_PLANT.items():
        sent_at = datetime(month.year, month.month, 15, 12, 0, 0)
        for region in REGIONS:
            for segment, (good, bad) in by_segment.items():
                ids = _ids_for(customers, region=region, segment=segment)
                for index, score in enumerate([5] * good + [2] * bad):
                    rows.append((next_id, ids[index % len(ids)], sent_at, "csat", score))
                    next_id += 1

    for month in month_range(WINDOW_START, WINDOW_END):
        sent_at = datetime(month.year, month.month, 8, 9, 0, 0)
        for region in REGIONS:
            ids = _ids_for(customers, region=region)
            for index in range(6):
                score = (index * 3 + month.month + REGIONS.index(region)) % 11
                rows.append((next_id, ids[index % len(ids)], sent_at, "nps", score))
                next_id += 1

    scored = len(rows)
    nulls = round(scored * 0.03 / 0.97)
    sent_at = datetime(2026, 1, 15, 12, 0, 0)
    all_ids = [row[0] for row in customers]
    for index in range(nulls):
        rows.append((next_id, all_ids[index % len(all_ids)], sent_at, "csat", None))
        next_id += 1
    return rows
