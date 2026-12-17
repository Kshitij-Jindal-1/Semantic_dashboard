"""Run a compiled query against a read-only warehouse."""

from __future__ import annotations

from pathlib import Path

import duckdb

from semantic.access import Principal
from semantic.compiler import compile_query
from semantic.schema import QueryError, QueryRequest


def run_query(db_path: Path, request: QueryRequest, principal: Principal) -> list[dict]:
    compiled = compile_query(request, principal)
    sql = compiled.sql.strip().rstrip(";")
    lowered = sql.lstrip().lower()
    if not (lowered.startswith("select") or lowered.startswith("with")):
        raise QueryError("The compiler produced a statement that is not a query.")
    if ";" in sql:
        raise QueryError("Multiple statements are not allowed.")
    connection = duckdb.connect(str(db_path), read_only=True)
    try:
        cursor = connection.execute(sql, list(compiled.params))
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
