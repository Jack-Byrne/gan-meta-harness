"""Stdout formatting for meta-harness CLI (stdlib only)."""

from __future__ import annotations

import textwrap
from pathlib import Path
from typing import Literal

Role = Literal["generator", "critic"]

_WIDTH = 76


def _line(char: str = "─") -> str:
    return char * _WIDTH


def _truncate_one_line(text: str, max_len: int) -> str:
    t = " ".join(text.split())
    if len(t) <= max_len:
        return t
    return t[: max_len - 1] + "…"


def fmt_startup_banner(
    *,
    messages_file: Path,
    harness_dir: Path,
    cycles: int,
    no_critic: bool,
    permission_mode: str,
    dry_run: bool,
) -> str:
    mode = "dry-run (no API calls)" if dry_run else "live (generator + model)"
    loop = (
        "generator only (--no-critic)"
        if no_critic
        else f"{cycles} cycle(s): generator → critic per cycle"
    )
    lines = [
        _line("═"),
        "  meta-harness improve",
        _line("─"),
        f"  Messages:  {messages_file}",
        f"  Harness:   {harness_dir}",
        f"  Loop:      {loop}",
        f"  Mode:      {mode}",
        f"  Perms:     {permission_mode}",
        _line("═"),
    ]
    return "\n".join(lines)


def fmt_pending_sdk_role(role: Role) -> str:
    """Printed immediately before ``query()`` so the terminal does not look stuck."""
    label = "Generator" if role == "generator" else "Critic"
    return "\n".join(
        [
            f"  … Calling SDK ({label}) — first stream messages may take a while.",
            "  … If this hangs, check ANTHROPIC_API_KEY or `claude` CLI login (see stderr note above).",
        ]
    )


def fmt_section_begin(role: Role, cycle: int, total_cycles: int) -> str:
    label = "Generator" if role == "generator" else "Critic"
    sub = f"cycle {cycle}/{total_cycles}"
    return "\n".join(
        [
            _line("─"),
            f"  ▶ {label}  ({sub})",
            _line("─"),
        ]
    )


def fmt_phase_done(
    *,
    role: Role,
    result_subtype: str | None,
    is_error: bool | None,
    assistant_preview: str,
    preview_max: int = 420,
) -> str:
    label = "Generator" if role == "generator" else "Critic"
    err = ""
    if is_error is True:
        err = "  [result error]"
    elif is_error is False:
        err = "  [ok]"
    sub = result_subtype if result_subtype is not None else "(no ResultMessage)"
    preview = ""
    stripped = assistant_preview.strip()
    if stripped:
        body = _truncate_one_line(stripped, preview_max)
        wrapped = textwrap.fill(
            body,
            width=_WIDTH - 4,
            initial_indent="  ",
            subsequent_indent="  ",
        )
        preview = f"\n  Assistant (preview):\n{wrapped}\n"
    lines = [
        f"  ◆ {label} finished{err}",
        f"     Result subtype: {sub}",
    ]
    return "\n".join(lines) + preview


def fmt_final_summary(
    *,
    harness_dir: Path,
    result_subtype: str | None,
    transcript_path: Path | None,
) -> str:
    tp = str(transcript_path) if transcript_path else "(none)"
    sub = result_subtype if result_subtype is not None else "(unknown)"
    lines = [
        "",
        _line("═"),
        "  Done — meta-harness session",
        _line("─"),
        f"  Harness (edits apply here): {harness_dir}",
        f"  Last ResultMessage.subtype: {sub}",
        f"  Transcript (--transcript):  {tp}",
        _line("═"),
    ]
    return "\n".join(lines)


def fmt_dry_run_intro() -> str:
    return "\n".join(
        [
            "",
            _line("─"),
            "  Assembled prompts (what the agents would receive)",
            _line("─"),
        ]
    )


def fmt_block_title(title: str) -> str:
    return "\n".join(["", _line("·"), f"  {title}", _line("·")])
