"""Console formatting for CLI (stable, no trailing surprises)."""

from pathlib import Path

from meta_harness.console import (
    fmt_pending_sdk_role,
    fmt_phase_done,
    fmt_section_begin,
    fmt_startup_banner,
)


def test_startup_banner_contains_paths() -> None:
    text = fmt_startup_banner(
        messages_file=Path("/tmp/messages.json"),
        harness_dir=Path("/tmp/harness"),
        cycles=2,
        no_critic=False,
        permission_mode="acceptEdits",
        dry_run=False,
    )
    assert "messages.json" in text
    assert "harness" in text
    assert "2 cycle" in text
    assert "meta-harness improve" in text


def test_pending_sdk_note() -> None:
    t = fmt_pending_sdk_role("generator")
    assert "Calling SDK" in t
    assert "hangs" in t


def test_section_and_phase_done() -> None:
    assert "Generator" in fmt_section_begin("generator", 1, 2)
    done = fmt_phase_done(
        role="generator",
        result_subtype="success",
        is_error=False,
        assistant_preview="Hello world.",
    )
    assert "success" in done
    assert "Hello" in done

