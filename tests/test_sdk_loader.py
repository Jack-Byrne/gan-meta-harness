"""Tests for SdkMessageLoader."""

from pathlib import Path

import pytest

from meta_harness.loaders.sdk_messages import SdkMessageLoader

FIXTURE = Path(__file__).parent / "fixtures" / "sdk_session_minimal" / "messages.json"


def test_load_minimal_messages() -> None:
    loader = SdkMessageLoader()
    s = loader.load(FIXTURE)
    assert s.envelope_schema_version == "meta-harness-sdk-messages-v1"
    assert s.session_id == "sess-fixture-1"
    assert s.model_name == "claude-sonnet-4-20250514"
    assert s.message_count == 3
    assert s.final_result is not None
    assert s.final_result.get("subtype") == "success"
    assert "AssistantMessage" in s.messages_excerpt
    assert "notes.json" in s.auxiliary


def test_missing_file() -> None:
    loader = SdkMessageLoader()
    with pytest.raises(FileNotFoundError):
        loader.load(FIXTURE.parent / "nonexistent.json")
