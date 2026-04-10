"""Combine Claude Agent SDK message export summary with harness snapshot."""

from __future__ import annotations

from pathlib import Path

from meta_harness.loaders.sdk_messages import SdkMessageLoader
from meta_harness.models import RunContext
from meta_harness.context.snapshot import gather_harness_snapshot


def build_run_context(
    messages_file: str | Path,
    harness_root: str | Path,
    *,
    snapshot_max_depth: int = 3,
) -> RunContext:
    loader = SdkMessageLoader()
    summary = loader.load(messages_file)
    snap = gather_harness_snapshot(harness_root, max_depth=snapshot_max_depth)
    return RunContext(run_summary=summary, harness_snapshot=snap)
