"""A handful of rows with answers that can be checked by hand."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

import duckdb


def build_fixture(db_path: Path) -> None:
    path = Path(db_path)
    if path.exists():
        path.unlink()
    connection = duckdb.connect(str(path))
    try:
        connection.execute(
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
        connection.execute(
            """
            CREATE TABLE subscriptions (
                customer_id INTEGER NOT NULL,
                month DATE NOT NULL,
                mrr DOUBLE NOT NULL
            )
            """
        )
        connection.execute(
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
        connection.execute(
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
        connection.executemany(
            "INSERT INTO customers VALUES (?, ?, ?, ?, ?, ?)",
            [
                (1, "West", "enterprise", "starter", date(2024, 1, 1), None),
                (2, "East", "startup", "growth", date(2024, 1, 1), date(2026, 6, 10)),
                (3, "West", "mid_market", "scale", date(2024, 1, 1), None),
            ],
        )
        connection.executemany(
            "INSERT INTO subscriptions VALUES (?, ?, ?)",
            [
                (1, date(2026, 5, 1), 50.0),
                (1, date(2026, 6, 1), 50.0),
                (1, date(2026, 7, 1), 50.0),
                (2, date(2026, 5, 1), 80.0),
                (3, date(2026, 5, 1), 200.0),
                (3, date(2026, 6, 1), 200.0),
                (3, date(2026, 7, 1), 200.0),
            ],
        )
        connection.executemany(
            "INSERT INTO tickets VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                (1, 1, datetime(2026, 8, 10, 10), datetime(2026, 8, 10, 12), "low", "billing", 24),
                (2, 1, datetime(2026, 8, 11, 10), datetime(2026, 8, 13, 10), "high", "access", 24),
                (3, 1, datetime(2026, 8, 12, 10), None, "high", "billing", 24),
                (4, 2, datetime(2026, 8, 10, 10), datetime(2026, 8, 10, 11), "low", "billing", 24),
            ],
        )
        connection.executemany(
            "INSERT INTO surveys VALUES (?, ?, ?, ?, ?)",
            [
                (1, 1, datetime(2026, 8, 15, 12), "csat", 5),
                (2, 1, datetime(2026, 8, 16, 12), "csat", 2),
                (3, 3, datetime(2026, 8, 15, 12), "csat", 4),
                (4, 2, datetime(2026, 8, 15, 12), "nps", 9),
                (5, 2, datetime(2026, 8, 16, 12), "nps", 3),
                (6, 1, datetime(2026, 8, 17, 12), "nps", 8),
            ],
        )
    finally:
        connection.close()
