"""Dry-run improve session (no API calls)."""

import asyncio
from pathlib import Path

from meta_harness.agent.improve import run_improve_session

MESSAGES = Path(__file__).parent / "fixtures" / "sdk_session_minimal" / "messages.json"
HARNESS = Path(__file__).parent / "fixtures" / "minimal_harness"


def test_improve_dry_run_returns_prompts() -> None:
    result = asyncio.run(
        run_improve_session(
            messages_file=MESSAGES,
            harness_dir=HARNESS,
            dry_run=True,
        )
    )
    assert result["dry_run"] is True
    assert "agent harness code" in result["system_prompt_generator"]
    assert "Claude Agent session" in result["user_prompt"]
    assert result.get("no_critic") is False
    assert "GAN-style" in (result.get("gan_explainer") or "")
    assert result.get("critic_prompt_preview")
    assert "critic" in (result.get("system_prompt_critic") or "").lower()


def test_improve_dry_run_generator_only() -> None:
    result = asyncio.run(
        run_improve_session(
            messages_file=MESSAGES,
            harness_dir=HARNESS,
            dry_run=True,
            no_critic=True,
        )
    )
    assert result.get("no_critic") is True
    assert "Single generator" in (result.get("gan_explainer") or "")
