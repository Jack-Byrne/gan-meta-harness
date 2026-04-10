"""Tests for harness snapshot."""

from pathlib import Path

from meta_harness.context.snapshot import gather_harness_snapshot

FIXTURE_HARNESS = Path(__file__).parent / "fixtures" / "minimal_harness"


def test_gather_snapshot_contains_tree_and_pyproject() -> None:
    snap = gather_harness_snapshot(FIXTURE_HARNESS, max_depth=4)
    assert "pyproject.toml" in snap
    assert "harness_pkg" in snap
    assert "Root:" in snap


def test_snapshot_missing_dir() -> None:
    snap = gather_harness_snapshot("/nonexistent/path/xyz")
    assert "error" in snap.lower() or "not a directory" in snap.lower()
