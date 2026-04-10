"""Export helper produces loadable JSON."""

from pathlib import Path

from claude_agent_sdk import AssistantMessage, ResultMessage, TextBlock, UserMessage

from meta_harness.loaders.sdk_messages import SdkMessageLoader
from meta_harness.serialization import messages_to_export_dict, save_messages_json


def test_messages_to_export_dict_roundtrip(tmp_path: Path) -> None:
    msgs = [
        UserMessage(content="hello"),
        AssistantMessage(
            content=[TextBlock(text="hi")],
            model="claude-test",
            session_id="s1",
        ),
        ResultMessage(
            subtype="success",
            duration_ms=1,
            duration_api_ms=1,
            is_error=False,
            num_turns=1,
            session_id="s1",
        ),
    ]
    doc = messages_to_export_dict(msgs)
    assert doc["schema_version"]
    path = tmp_path / "out.json"
    save_messages_json(msgs, path)
    s = SdkMessageLoader().load(path)
    assert s.message_count == 3
    assert s.session_id == "s1"
