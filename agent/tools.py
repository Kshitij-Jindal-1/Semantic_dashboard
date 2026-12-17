"""Tools the model may call. Each one uses the signed-in principal."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from analysis.drivers import SegmentInput, explain_change
from semantic.access import Principal, visible_catalog
from semantic.execute import run_query
from semantic.schema import QueryError, QueryRequest

TOTAL_METRICS = frozenset({"ticket_volume", "mrr"})

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "get_catalog",
            "description": "List the metrics this user is allowed to query.",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_query",
            "description": "Run one metric query. Use from and to as YYYY-MM.",
            "parameters": {
                "type": "object",
                "properties": {
                    "metric": {"type": "string"},
                    "dimensions": {"type": "array", "items": {"type": "string"}},
                    "from": {"type": "string"},
                    "to": {"type": "string"},
                },
                "required": ["metric", "from", "to"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "explain_change",
            "description": "Break a metric's change between two months into mix and rate, or into segment totals.",
            "parameters": {
                "type": "object",
                "properties": {
                    "metric": {"type": "string"},
                    "dimension": {"type": "string"},
                    "period_a": {"type": "string"},
                    "period_b": {"type": "string"},
                },
                "required": ["metric", "dimension", "period_a", "period_b"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "edit_dashboard",
            "description": "Add or remove one widget. The widget query uses metric names, not SQL.",
            "parameters": {
                "type": "object",
                "properties": {
                    "op": {"type": "string", "enum": ["add", "remove"]},
                    "widget": {"type": "object"},
                    "id": {"type": "string"},
                },
                "required": ["op"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ask_user",
            "description": "Ask a clarifying question. Pass no arguments; options are filled from this user's catalog.",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "refuse",
            "description": "Refuse a request that is outside this user's access or outside the warehouse.",
            "parameters": {
                "type": "object",
                "properties": {"message": {"type": "string"}},
                "required": ["message"],
                "additionalProperties": False,
            },
        },
    },
]


@dataclass
class ToolContext:
    principal: Principal
    db_path: Path
    apply_edit: Callable[[dict], None]


def call_tool(name: str, arguments: dict, ctx: ToolContext) -> dict:
    try:
        if name == "get_catalog":
            return {"metrics": visible_catalog(ctx.principal)}
        if name == "run_query":
            request = QueryRequest.model_validate(arguments)
            rows = run_query(ctx.db_path, request, ctx.principal)
            return {"rows": rows[:50]}
        if name == "explain_change":
            return _explain(arguments, ctx)
        if name == "edit_dashboard":
            ctx.apply_edit(arguments)
            return {"saved": True, "op": arguments.get("op")}
        if name == "ask_user":
            labels = [item["label"] for item in visible_catalog(ctx.principal)]
            return {
                "question": "Which metric should I look at?",
                "options": labels,
            }
        if name == "refuse":
            return {"refused": True, "message": str(arguments.get("message") or "I cannot answer that.")}
    except QueryError as exc:
        return {"error": str(exc)}
    return {"error": f"Unknown tool {name}."}


def _explain(arguments: dict, ctx: ToolContext) -> dict:
    metric = arguments["metric"]
    dimension = arguments["dimension"]
    period_a = arguments["period_a"]
    period_b = arguments["period_b"]
    kind = "total" if metric in TOTAL_METRICS else "rate"

    def rows_for(period: str) -> list[dict]:
        request = QueryRequest.model_validate(
            {
                "metric": metric,
                "dimensions": [dimension],
                "filters": [],
                "from": period,
                "to": period,
            }
        )
        return run_query(ctx.db_path, request, ctx.principal)

    rows_a = rows_for(period_a)
    rows_b = rows_for(period_b)
    if kind == "total":
        inputs_a = [SegmentInput(name=str(row[dimension]), value=row["value"]) for row in rows_a]
        inputs_b = [SegmentInput(name=str(row[dimension]), value=row["value"]) for row in rows_b]
    else:
        inputs_a = [
            SegmentInput(
                name=str(row[dimension]),
                numerator=row["numerator"],
                denominator=row["denominator"],
            )
            for row in rows_a
        ]
        inputs_b = [
            SegmentInput(
                name=str(row[dimension]),
                numerator=row["numerator"],
                denominator=row["denominator"],
            )
            for row in rows_b
        ]
    result = explain_change(metric, dimension, period_a, period_b, kind, inputs_a, inputs_b)
    return {
        "sentence": result.sentence,
        "value_a": result.value_a,
        "value_b": result.value_b,
        "total_change": result.total_change,
        "rate_effect": result.rate_effect,
        "mix_effect": result.mix_effect,
    }
