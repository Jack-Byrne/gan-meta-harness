"""Integration test for build_run_context."""

from pathlib import Path

from meta_harness.context.builder import build_run_context

MESSAGES = Path(__file__).parent / "fixtures" / "sdk_session_minimal" / "messages.json"
HARNESS = Path(__file__).parent / "fixtures" / "minimal_harness"


def test_build_run_context() -> None:
    rc = build_run_context(MESSAGES, HARNESS, snapshot_max_depth=3)
    text = rc.user_prompt()
    assert "Claude Agent session" in text
    assert "Target harness repository snapshot" in text
    assert "pyproject.toml" in text
    assert "claude-sonnet" in text
