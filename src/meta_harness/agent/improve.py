"""Run Claude Agent SDK: generator/critic GAN-style loop over a harness repo."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from pathlib import Path
from typing import Any

from meta_harness.console import fmt_pending_sdk_role, fmt_phase_done, fmt_section_begin
from meta_harness.context.builder import build_run_context
from meta_harness.prompts import (
    SYSTEM_CRITIC,
    SYSTEM_GENERATOR,
    USER_CRITIC_TEMPLATE,
    USER_GENERATOR_TEMPLATE,
)


async def _run_query_session(
    *,
    prompt: str,
    options: Any,
    transcript_lines: list[str] | None,
) -> tuple[str, Any | None]:
    """Run one ``query()``; return assistant text (best-effort) and final ResultMessage."""
    from claude_agent_sdk import AssistantMessage, ResultMessage, TextBlock, ThinkingBlock
    from claude_agent_sdk import query

    text_parts: list[str] = []
    final: Any | None = None
    async for message in query(prompt=prompt, options=options):
        if transcript_lines is not None:
            transcript_lines.append(repr(message))
        if isinstance(message, AssistantMessage):
            for block in message.content:
                if isinstance(block, TextBlock):
                    text_parts.append(block.text)
                elif isinstance(block, ThinkingBlock):
                    text_parts.append(f"[thinking] {block.thinking[:800]}")
        if isinstance(message, ResultMessage):
            final = message
    return "\n".join(text_parts).strip(), final


async def run_improve_session(
    *,
    messages_file: str | Path,
    harness_dir: str | Path,
    dry_run: bool = False,
    transcript_path: str | Path | None = None,
    permission_mode: str = "acceptEdits",
    model: str | None = None,
    enable_file_checkpointing: bool = False,
    cli_path: str | Path | None = None,
    extra_args: dict[str, str | None] | None = None,
    snapshot_max_depth: int = 3,
    cycles: int = 1,
    no_critic: bool = False,
    log: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """
    Build RunContext from saved SDK messages, then run a **generator** (and optionally a **critic**) loop.

    - **no_critic=True**: one generator pass only (legacy single-shot).
    - **no_critic=False**: for each of ``cycles`` iterations, run generator then critic.
      The critic is read-only (no Edit); its text feeds the next generator round.

    Returns metadata, per-round results, and the last ResultMessage when applicable.
    """
    from claude_agent_sdk import ClaudeAgentOptions, ResultMessage

    if cycles < 1:
        raise ValueError("cycles must be >= 1")

    ctx = build_run_context(
        messages_file, harness_dir, snapshot_max_depth=snapshot_max_depth
    )
    user_body = ctx.user_prompt()

    harness_path = Path(harness_dir).resolve()
    artifact_path = Path(messages_file).resolve()
    artifact_dir = artifact_path.parent

    base_opts = dict(
        cwd=harness_path,
        add_dirs=[artifact_dir],
        model=model,
        enable_file_checkpointing=enable_file_checkpointing,
        cli_path=cli_path,
        extra_args=extra_args or {},
    )

    critique_text = ""
    round_results: list[dict[str, Any]] = []
    last_result: ResultMessage | None = None
    all_transcript: list[str] = []

    def generator_prompt(cycle: int) -> str:
        critique_section = (
            f"\n\n## Critique to address (from critic, cycle {cycle - 1})\n{critique_text}\n"
            if critique_text.strip()
            else ""
        )
        return USER_GENERATOR_TEMPLATE.format(
            task_body=user_body,
            critique_section=critique_section,
        )

    critic_prompt = lambda c: USER_CRITIC_TEMPLATE.format(
        task_body=user_body,
        cycle=c,
        total_cycles=cycles,
    )

    result: dict[str, Any] = {
        "dry_run": dry_run,
        "harness_dir": str(harness_path),
        "messages_file": str(artifact_path),
        "artifact_dir": str(artifact_dir),
        "system_prompt_generator": SYSTEM_GENERATOR,
        "system_prompt_critic": None if no_critic else SYSTEM_CRITIC,
        "user_prompt": generator_prompt(1),
        "critic_prompt_preview": None if no_critic else critic_prompt(1),
        "cycles": cycles,
        "no_critic": no_critic,
        "round_results": [],
    }

    def _emit(msg: str) -> None:
        if log is not None:
            log(msg)

    total_display = 1 if no_critic else cycles

    if dry_run:
        result["gan_explainer"] = (
            "Single generator pass only (--no-critic)."
            if no_critic
            else (
                f"{cycles} GAN-style cycle(s): each cycle runs a **generator** (can Edit) "
                f"then a **critic** (Read/Glob/Bash only, no Edit). "
                f"The critic's text is injected into the next generator prompt."
            )
        )
        return result

    for c in range(1, cycles + 1):
        _emit(fmt_section_begin("generator", c, total_display))
        _emit(fmt_pending_sdk_role("generator"))
        gen_lines: list[str] = []
        gen_opts = ClaudeAgentOptions(
            system_prompt=SYSTEM_GENERATOR,
            allowed_tools=["Read", "Edit", "Glob", "Bash"],
            permission_mode=permission_mode,
            **base_opts,
        )
        g_text, g_res = await _run_query_session(
            prompt=generator_prompt(c),
            options=gen_opts,
            transcript_lines=gen_lines if transcript_path else None,
        )
        if isinstance(g_res, ResultMessage):
            last_result = g_res

        g_err = getattr(g_res, "is_error", None) if g_res else None
        _emit(
            fmt_phase_done(
                role="generator",
                result_subtype=g_res.subtype if g_res else None,
                is_error=g_err,
                assistant_preview=g_text,
            )
        )

        entry: dict[str, Any] = {
            "cycle": c,
            "generator": {
                "assistant_text": g_text[:50_000],
                "result_subtype": g_res.subtype if g_res else None,
                "result_is_error": g_err,
            },
            "critic": None,
        }
        if transcript_path:
            all_transcript.append(f"=== Cycle {c} — generator ===\n")
            all_transcript.extend(gen_lines)

        if no_critic:
            round_results.append(entry)
            break

        _emit(fmt_section_begin("critic", c, total_display))
        _emit(fmt_pending_sdk_role("critic"))
        crit_lines: list[str] = []
        crit_opts = ClaudeAgentOptions(
            system_prompt=SYSTEM_CRITIC,
            allowed_tools=["Read", "Glob", "Bash"],
            disallowed_tools=["Edit"],
            permission_mode=permission_mode,
            **base_opts,
        )
        c_text, c_res = await _run_query_session(
            prompt=critic_prompt(c),
            options=crit_opts,
            transcript_lines=crit_lines if transcript_path else None,
        )
        if isinstance(c_res, ResultMessage):
            last_result = c_res

        c_err = getattr(c_res, "is_error", None) if c_res else None
        _emit(
            fmt_phase_done(
                role="critic",
                result_subtype=c_res.subtype if c_res else None,
                is_error=c_err,
                assistant_preview=c_text,
            )
        )

        critique_text = c_text
        entry["critic"] = {
            "assistant_text": c_text[:50_000],
            "result_subtype": c_res.subtype if c_res else None,
            "result_is_error": c_err,
        }
        round_results.append(entry)

        if transcript_path:
            all_transcript.append(f"=== Cycle {c} — critic ===\n")
            all_transcript.extend(crit_lines)

    result["round_results"] = round_results
    if last_result is not None:
        result["result_subtype"] = last_result.subtype
        result["result"] = last_result
    if transcript_path and all_transcript:
        Path(transcript_path).write_text("\n".join(all_transcript), encoding="utf-8")
        result["transcript_path"] = str(transcript_path)

    return result


def run_improve_sync(**kwargs: Any) -> dict[str, Any]:
    return asyncio.run(run_improve_session(**kwargs))
