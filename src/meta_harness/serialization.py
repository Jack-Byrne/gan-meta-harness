"""Export Claude Agent SDK stream messages to JSON for meta-harness ingestion."""

from __future__ import annotations

import json
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any, Iterable

SCHEMA_VERSION = "meta-harness-sdk-messages-v1"


def messages_to_export_dict(messages: Iterable[Any]) -> dict[str, Any]:
    """
    Build a JSON-serializable document from SDK message objects (dataclasses).

    Use this after ``async for message in query(...)`` to save a session for
    ``meta-harness improve --messages``.
    """
    out: list[dict[str, Any]] = []
    for m in messages:
        if not is_dataclass(m):
            raise TypeError(
                f"Expected dataclass message from claude_agent_sdk, got {type(m)!r}"
            )
        name = type(m).__name__
        payload = asdict(m)
        # Avoid clobbering a future SDK field named message_type
        out.append({"message_type": name, **payload})
    return {"schema_version": SCHEMA_VERSION, "messages": out}


def save_messages_json(messages: Iterable[Any], path: str | Path) -> None:
    """Write export dict to a UTF-8 JSON file."""
    path = Path(path)
    doc = messages_to_export_dict(messages)
    path.write_text(json.dumps(doc, indent=2, default=str), encoding="utf-8")
