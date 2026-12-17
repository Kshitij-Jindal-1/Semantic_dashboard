"""The offline agent answers from tools. A key switches the client, it does not change the rules."""

import json
from pathlib import Path

import pytest

from agent.fake import FakeModel, Final
from agent.grounding import grounded
from agent.live import build_request, live_configured, parse_message
from agent.loop import answer
from data.generate import generate
from semantic.access import USERS


@pytest.fixture(scope="module")
def warehouse(tmp_path_factory):
    path = tmp_path_factory.mktemp("agent") / "warehouse.duckdb"
    generate(path)
    return path


def _answer(warehouse: Path, username: str, message: str, edits=None):
    saved = edits if edits is not None else []

    def apply_edit(payload):
        saved.append(payload)

    return answer(message, USERS[username], warehouse, apply_edit)


def test_west_sla_reply_is_the_warehouse_sentence(warehouse: Path):
    reply = _answer(warehouse, "support.west", "Why did the West SLA breach rate change?")
    assert "mix contributed more than rate" in reply.text
    assert "caused" not in reply.text
    assert reply.mode == "offline"


def test_invented_percent_is_not_repeated(warehouse: Path):
    reply = _answer(warehouse, "support.west", "SLA became 99% because of the East")
    assert "99" not in reply.text
    assert "outside this role" in reply.text


def test_ticket_count_comes_from_the_query(warehouse: Path):
    reply = _answer(warehouse, "support.west", "How many tickets opened in August 2026?")
    assert "220" in reply.text


def test_hidden_metric_is_refused_without_a_figure(warehouse: Path):
    reply = _answer(warehouse, "support.west", "What is MRR?")
    assert "not available" in reply.text
    assert "6000" not in reply.text


def test_finance_hears_the_mrr_story(warehouse: Path):
    reply = _answer(warehouse, "finance", "Why did plan MRR change?")
    assert "growth contributed 7200" in reply.text
    assert reply.mode == "offline"


def test_unclear_question_asks_for_a_metric(warehouse: Path):
    reply = _answer(warehouse, "cs.east", "How are we doing?")
    assert reply.options
    assert "MRR" not in reply.options
    assert "CSAT" in reply.options


def test_outside_the_warehouse_is_refused(warehouse: Path):
    reply = _answer(warehouse, "finance", "What was profit in 2020?")
    assert "not a metric" in reply.text
    assert "2020" not in reply.text


def test_add_widget_is_a_real_edit(warehouse: Path):
    edits = []
    reply = _answer(warehouse, "support.west", "Add an SLA line", edits)
    assert edits and edits[0]["widget"]["query"]["metric"] == "sla_breach_rate"
    assert "added" in reply.text.lower()


def test_ungrounded_number_is_rejected():
    assert grounded("The value is 220.0.", [{"result": {"value": 220.0}}])
    assert not grounded("It became 99%.", [{"result": {"value": 220.0}}])


def test_live_model_is_optional(monkeypatch):
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    assert live_configured() is False
    monkeypatch.setenv("LLM_API_KEY", "secret-key")
    assert live_configured() is True
    _url, headers, body = build_request([{"role": "user", "content": "Hi"}], [])
    assert headers["Authorization"] == "Bearer secret-key"
    assert "secret-key" not in json.dumps(body)


def test_live_tool_call_parses():
    parsed = parse_message(
        {
            "tool_calls": [
                {
                    "function": {
                        "name": "refuse",
                        "arguments": json.dumps({"message": "No."}),
                    }
                }
            ]
        }
    )
    assert parsed[0].name == "refuse"
    assert isinstance(FakeModel(USERS["finance"], "hello").complete([], []), Final)
