"""Prerequisite hints for live SDK runs."""

from meta_harness import prereq


def test_live_run_stderr_lines_non_empty() -> None:
    lines = prereq.live_run_stderr_lines(prog="test")
    assert any("ANTHROPIC_API_KEY" in ln for ln in lines)
    assert any("dry-run" in ln for ln in lines)


def test_claude_cli_available_is_bool() -> None:
    assert isinstance(prereq.claude_cli_available(), bool)
