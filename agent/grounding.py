"""A reply may only contain numbers that a tool already returned."""

from __future__ import annotations

import json
import re

_NUMBER = re.compile(r"\d+(?:\.\d+)?")


def numbers_in(text: str) -> set[str]:
    return set(_NUMBER.findall(text.replace(",", "")))


def grounded(reply: str, payloads: list) -> bool:
    allowed: set[str] = set()
    for payload in payloads:
        allowed |= numbers_in(json.dumps(payload, default=str))
    return numbers_in(reply) <= allowed


def last_sentence(payloads: list) -> str:
    for payload in reversed(payloads):
        if isinstance(payload, dict) and payload.get("sentence"):
            return str(payload["sentence"])
    return ""
