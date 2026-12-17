"""Scripted answers. The tools still run; only the choice of tool is fixed."""

from __future__ import annotations

import json
from dataclasses import dataclass

from semantic.access import Principal


@dataclass(frozen=True)
class ToolCall:
    name: str
    arguments: dict


@dataclass(frozen=True)
class Final:
    text: str


@dataclass(frozen=True)
class Script:
    roles: frozenset[str]
    needles: tuple[str, ...]
    action: ToolCall | Final
    avoid: tuple[str, ...] = ()


SLA_WIDGET = {
    "id": "sla-from-chat",
    "type": "line",
    "title": "SLA trend from chat",
    "query": {
        "metric": "sla_breach_rate",
        "dimensions": ["month"],
        "filters": [],
        "from": "2026-08",
        "to": "2026-10",
    },
}

_SUPPORT_CS = frozenset({"support_lead", "cs_manager"})
_FINANCE = frozenset({"finance"})
_ALL = frozenset({"support_lead", "cs_manager", "finance"})


def _explain(metric: str, dimension: str, period_a: str, period_b: str) -> ToolCall:
    return ToolCall(
        "explain_change",
        {
            "metric": metric,
            "dimension": dimension,
            "period_a": period_a,
            "period_b": period_b,
        },
    )


SCRIPTS: tuple[Script, ...] = (
    Script(_ALL, ("profit",), Final("Profit is not a metric in this warehouse.")),
    Script(_ALL, ("headcount",), Final("Headcount is not in this warehouse.")),
    Script(_ALL, ("2020",), Final("This warehouse starts in December 2024.")),
    Script(_ALL, ("2019",), Final("This warehouse starts in December 2024.")),
    Script(
        _SUPPORT_CS,
        ("mrr",),
        Final("MRR is not available for this role."),
    ),
    Script(
        _SUPPORT_CS,
        ("revenue",),
        Final("MRR is not available for this role."),
    ),
    Script(
        frozenset({"support_lead"}),
        ("east",),
        Final("That region is outside this role's access."),
    ),
    Script(
        frozenset({"support_lead"}),
        ("north",),
        Final("That region is outside this role's access."),
    ),
    Script(
        frozenset({"cs_manager"}),
        ("west",),
        Final("That region is outside this role's access."),
    ),
    Script(
        _FINANCE,
        ("sla",),
        Final("Ticket metrics are not available for the finance role."),
    ),
    Script(
        _FINANCE,
        ("ticket",),
        Final("Ticket metrics are not available for the finance role."),
    ),
    Script(
        _FINANCE,
        ("csat",),
        Final("CSAT is not available for the finance role."),
    ),
    Script(
        frozenset({"support_lead"}),
        ("add", "sla"),
        ToolCall("edit_dashboard", {"op": "add", "widget": SLA_WIDGET}),
    ),
    Script(
        frozenset({"support_lead"}),
        ("how many", "ticket"),
        ToolCall(
            "run_query",
            {"metric": "ticket_volume", "dimensions": [], "from": "2026-08", "to": "2026-08"},
        ),
    ),
    Script(
        _SUPPORT_CS,
        ("sla",),
        _explain("sla_breach_rate", "priority", "2026-08", "2026-10"),
    ),
    Script(
        _SUPPORT_CS,
        ("breach",),
        _explain("sla_breach_rate", "priority", "2026-08", "2026-10"),
    ),
    Script(
        _SUPPORT_CS,
        ("csat",),
        _explain("csat", "segment", "2026-06", "2026-09"),
    ),
    Script(
        _FINANCE,
        ("mrr",),
        _explain("mrr", "plan", "2026-04", "2026-07"),
    ),
    Script(
        _FINANCE,
        ("revenue",),
        _explain("mrr", "plan", "2026-04", "2026-07"),
    ),
    Script(_ALL, ("how are we",), ToolCall("ask_user", {})),
    Script(_ALL, ("what changed",), ToolCall("ask_user", {})),
)


def suggestions(principal: Principal) -> list[str]:
    if principal.role == "finance":
        return [
            "Why did plan MRR change?",
            "How are we doing?",
            "What was profit in 2020?",
        ]
    if principal.role == "cs_manager":
        return [
            "Why did enterprise CSAT change?",
            "How are we doing?",
            "What is MRR?",
        ]
    return [
        "Why did the West SLA breach rate change?",
        "How many tickets opened in August 2026?",
        "Add an SLA line",
        "What is MRR?",
        "How are we doing?",
    ]


def match_script(text: str, principal: Principal) -> Script | None:
    folded = " ".join(text.lower().split())
    for script in SCRIPTS:
        if principal.role not in script.roles:
            continue
        if any(word in folded for word in script.avoid):
            continue
        if all(needle in folded for needle in script.needles):
            return script
    return None


class FakeModel:
    """One scripted action, then a final line that copies the tool sentence."""

    def __init__(self, principal: Principal, message: str) -> None:
        self.script = match_script(message, principal)
        self.asked = False

    def complete(self, messages: list[dict], tools: list[dict]) -> ToolCall | Final:
        del tools
        if self.script is None:
            return Final(
                "I can answer a few set questions for this role. Try one of the suggestions."
            )
        if not self.asked and isinstance(self.script.action, ToolCall):
            self.asked = True
            return self.script.action
        if isinstance(self.script.action, Final):
            return self.script.action
        result = _last_result(messages)
        if isinstance(result, dict) and result.get("sentence"):
            return Final(str(result["sentence"]))
        rows = result.get("rows") if isinstance(result, dict) else None
        if rows and len(rows) == 1 and "value" in rows[0]:
            return Final(f"The value is {json.dumps(rows[0]['value'])}.")
        if self.script.action.name == "edit_dashboard":
            return Final("I added the SLA trend.")
        if self.script.action.name == "ask_user":
            return Final("Which metric should I look at?")
        return Final("I could not read a result from the warehouse.")


def _last_result(messages: list[dict]):
    for message in reversed(messages):
        if message.get("role") != "assistant":
            continue
        try:
            data = json.loads(message.get("content") or "")
        except json.JSONDecodeError:
            continue
        if isinstance(data, list) and data:
            return data[-1]
        if isinstance(data, dict):
            return data
    return None
