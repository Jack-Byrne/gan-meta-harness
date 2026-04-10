"""Stable summaries for Claude Agent SDK message exports and harness context."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class RunSummary:
    """Normalized view of a saved Claude Agent SDK session (JSON message export)."""

    artifact_dir: Path
    messages_path: Path
    envelope_schema_version: str | None
    session_id: str | None
    model_name: str | None
    message_count: int
    final_result: dict[str, Any] | None
    #: Short text for the prompt (truncated messages)
    messages_excerpt: str
    #: Heuristic strings (errors, ResultMessage.is_error, etc.)
    failure_hints: list[str] = field(default_factory=list)
    #: Optional JSON sidecars in the same directory as the messages file
    auxiliary: dict[str, str] = field(default_factory=dict)

    def to_markdown(self) -> str:
        lines = [
            "## Claude Agent session (saved messages)",
            f"- **Artifact directory**: `{self.artifact_dir}`",
            f"- **Messages file**: `{self.messages_path}`",
            f"- **Export schema**: `{self.envelope_schema_version}`",
            f"- **Session id**: `{self.session_id}`",
            f"- **Model (from stream)**: `{self.model_name}`",
            f"- **Message count**: {self.message_count}",
        ]
        if self.final_result:
            lines.append(f"- **Final result (last ResultMessage)**: `{self.final_result}`")
        if self.failure_hints:
            lines.append("### Failure / error hints")
            for h in self.failure_hints[:50]:
                lines.append(f"- {h}")
        if self.auxiliary:
            lines.append("### Other JSON files in directory")
            for k, v in self.auxiliary.items():
                lines.append(f"- `{k}`: {v}")
        lines.append("### Message excerpt")
        lines.append(self.messages_excerpt)
        return "\n".join(lines)


@dataclass
class RunContext:
    """Everything injected before the SDK agent loop (Stanford-style bootstrap, meta variant)."""

    run_summary: RunSummary
    harness_snapshot: str

    def user_prompt(self) -> str:
        return (
            f"{self.run_summary.to_markdown()}\n\n"
            "## Target harness repository snapshot\n\n"
            f"{self.harness_snapshot}\n"
        )
