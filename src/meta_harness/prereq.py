"""Claude Agent SDK / CLI availability hints for live runs (no secrets logged)."""

from __future__ import annotations

import os
import shutil
from pathlib import Path


def anthropic_api_key_configured() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY", "").strip())


def claude_cli_available() -> bool:
    if shutil.which("claude"):
        return True
    try:
        import claude_agent_sdk

        root = Path(claude_agent_sdk.__file__).resolve().parent
        name = "claude.exe" if os.name == "nt" else "claude"
        return (root / "_bundled" / name).is_file()
    except Exception:
        return False


def live_run_stderr_lines(*, prog: str = "meta-harness") -> list[str]:
    """Short lines for stderr before a live SDK session (auth may still fail inside CLI)."""
    key = anthropic_api_key_configured()
    cli = claude_cli_available()
    return [
        f"{prog}: Live run uses the Claude Agent SDK (spawns Claude Code).",
        "  If nothing prints for a long time, the CLI is likely waiting for auth.",
        f"  Detected: ANTHROPIC_API_KEY={'set' if key else 'not set'}; "
        f"claude CLI={'yes' if cli else 'no'}",
        "  Fix: export ANTHROPIC_API_KEY, or install/login Claude Code per Anthropic docs.",
        "  Prompts-only (no model): `meta-harness improve --messages … --harness … --dry-run`.",
    ]
