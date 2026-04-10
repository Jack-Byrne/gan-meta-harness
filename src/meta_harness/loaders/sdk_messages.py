"""Load Claude Agent SDK message exports (JSON) for meta-harness analysis."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from meta_harness.models import RunSummary

# Case-sensitive for "ERROR:" / "Error:" so JSON keys like "error": null are not matched.
_ERR_PAT = re.compile(
    r"(ERROR:|Error:|Traceback|FAILED|AssertionError|permission_denied)",
    re.M,
)


def _normalize_messages_payload(data: Any) -> tuple[str | None, list[dict[str, Any]]]:
    """Return (schema_version, list of message dicts)."""
    if isinstance(data, list):
        return None, [x for x in data if isinstance(x, dict)]
    if isinstance(data, dict):
        if "messages" in data and isinstance(data["messages"], list):
            sv = data.get("schema_version")
            sv_s = str(sv) if sv is not None else None
            msgs = [x for x in data["messages"] if isinstance(x, dict)]
            return sv_s, msgs
        if "message_type" in data or "type" in data or "_meta_harness_class" in data:
            return None, [data]
    raise ValueError(
        "Expected a JSON array of messages, or an object with a 'messages' array, "
        "or a single message object with 'message_type' / 'type'."
    )


def _get_msg_class(d: dict[str, Any]) -> str:
    v = d.get("message_type") or d.get("type") or d.get("_meta_harness_class")
    return str(v) if v is not None else "unknown"


def _extract_failure_hints(message_dicts: list[dict[str, Any]]) -> list[str]:
    hints: list[str] = []
    for d in message_dicts:
        cls = _get_msg_class(d)
        blob = json.dumps(d, default=str)
        if _ERR_PAT.search(blob):
            hints.append(f"[{cls}] {_truncate(blob, 500)}")
        if cls == "ResultMessage":
            if d.get("is_error") is True:
                hints.append(_truncate(f"ResultMessage error: {d.get('errors') or d}", 600))
            if d.get("errors"):
                hints.append(_truncate(str(d["errors"]), 400))
        if cls == "AssistantMessage" and d.get("error"):
            hints.append(_truncate(f"Assistant error: {d['error']}", 500))
    seen: set[str] = set()
    out: list[str] = []
    for h in hints:
        if h not in seen:
            seen.add(h)
            out.append(h)
    return out[:40]


def _truncate(s: str, limit: int) -> str:
    s = s.strip()
    if len(s) <= limit:
        return s
    return s[: limit - 20] + "\n... [truncated]"


def _format_messages_excerpt(message_dicts: list[dict[str, Any]], max_chars: int = 24_000) -> str:
    parts: list[str] = []
    for i, d in enumerate(message_dicts):
        cls = _get_msg_class(d)
        header = f"**Message {i + 1}** — `{cls}`"
        body = json.dumps(d, indent=2, default=str)
        parts.append(f"{header}\n```json\n{_truncate(body, 4000)}\n```")
    text = "\n\n---\n\n".join(parts)
    return _truncate(text, max_chars) + f"\n\n_Total messages: {len(message_dicts)}_"


def _pick_session_id(message_dicts: list[dict[str, Any]]) -> str | None:
    for d in reversed(message_dicts):
        sid = d.get("session_id")
        if isinstance(sid, str) and sid:
            return sid
    return None


def _pick_model(message_dicts: list[dict[str, Any]]) -> str | None:
    for d in message_dicts:
        if _get_msg_class(d) == "AssistantMessage":
            m = d.get("model")
            if isinstance(m, str) and m:
                return m
    return None


def _final_result_dict(message_dicts: list[dict[str, Any]]) -> dict[str, Any] | None:
    for d in reversed(message_dicts):
        if _get_msg_class(d) == "ResultMessage":
            return {
                "subtype": d.get("subtype"),
                "is_error": d.get("is_error"),
                "num_turns": d.get("num_turns"),
                "session_id": d.get("session_id"),
                "stop_reason": d.get("stop_reason"),
                "total_cost_usd": d.get("total_cost_usd"),
                "usage": d.get("usage"),
                "errors": d.get("errors"),
                "result": d.get("result"),
            }
    return None


class SdkMessageLoader:
    """Parse a JSON file produced from Claude Agent SDK session messages."""

    def load(self, messages_file: str | Path) -> RunSummary:
        path = Path(messages_file).resolve()
        if not path.is_file():
            raise FileNotFoundError(f"Messages file not found: {path}")

        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON in {path}: {e}") from e

        schema_version, message_dicts = _normalize_messages_payload(data)
        if not message_dicts:
            raise ValueError(f"No messages found in {path}")

        artifact_dir = path.parent
        excerpt = _format_messages_excerpt(message_dicts)
        hints = _extract_failure_hints(message_dicts)
        aux = self._auxiliary_sidecars(artifact_dir, path.name)

        return RunSummary(
            artifact_dir=artifact_dir,
            messages_path=path,
            envelope_schema_version=schema_version,
            session_id=_pick_session_id(message_dicts),
            model_name=_pick_model(message_dicts),
            message_count=len(message_dicts),
            final_result=_final_result_dict(message_dicts),
            messages_excerpt=excerpt,
            failure_hints=hints,
            auxiliary=aux,
        )

    @staticmethod
    def _auxiliary_sidecars(artifact_dir: Path, skip_name: str) -> dict[str, str]:
        out: dict[str, str] = {}
        for p in sorted(artifact_dir.glob("*.json")):
            if p.name == skip_name:
                continue
            try:
                raw = p.read_text(encoding="utf-8", errors="replace")[:8000]
                out[p.name] = _truncate(raw, 3000)
            except OSError:
                continue
        return out
