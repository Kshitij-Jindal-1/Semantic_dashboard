"""Optional live model. Used only when LLM_API_KEY is set. The key stays in the header."""

from __future__ import annotations

import json
import os
from urllib import error, request

from agent.fake import Final, ToolCall

DEFAULT_BASE = "https://api.openai.com/v1"
DEFAULT_MODEL = "gpt-4.1-mini"


def live_configured() -> bool:
    return bool(os.environ.get("LLM_API_KEY", "").strip())


def build_request(messages: list[dict], tools: list[dict]) -> tuple[str, dict, dict]:
    key = os.environ.get("LLM_API_KEY", "").strip()
    base = os.environ.get("LLM_BASE_URL", DEFAULT_BASE).rstrip("/")
    model = os.environ.get("LLM_MODEL", DEFAULT_MODEL)
    body = {"model": model, "messages": messages, "tools": tools, "temperature": 0}
    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }
    return f"{base}/chat/completions", headers, body


def parse_message(message: dict) -> list[ToolCall] | Final:
    calls = message.get("tool_calls") or []
    if calls:
        parsed = []
        for call in calls:
            function = call.get("function") or {}
            raw = function.get("arguments") or "{}"
            arguments = json.loads(raw) if isinstance(raw, str) else raw
            parsed.append(ToolCall(function.get("name") or "", arguments))
        return parsed
    return Final(message.get("content") or "")


class LiveModel:
    def complete(self, messages: list[dict], tools: list[dict]) -> list[ToolCall] | Final:
        url, headers, body = build_request(messages, tools)
        payload = json.dumps(body).encode()
        req = request.Request(url, data=payload, headers=headers, method="POST")
        try:
            with request.urlopen(req, timeout=30) as response:
                data = json.loads(response.read().decode())
        except error.URLError as exc:
            return Final(f"The live model could not be reached ({exc.__class__.__name__}).")
        message = data["choices"][0]["message"]
        return parse_message(message)
