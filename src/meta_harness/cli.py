"""CLI entry point: ``meta-harness improve``."""

from __future__ import annotations

import argparse
import asyncio
import subprocess
import sys
from pathlib import Path

from meta_harness.agent.improve import run_improve_session
from meta_harness.prereq import live_run_stderr_lines
from meta_harness.console import (
    fmt_block_title,
    fmt_dry_run_intro,
    fmt_final_summary,
    fmt_startup_banner,
)


def _create_git_branch(harness: Path, branch: str) -> None:
    r = subprocess.run(
        ["git", "rev-parse", "--is-inside-work-tree"],
        cwd=harness,
        capture_output=True,
        text=True,
    )
    if r.returncode != 0:
        raise RuntimeError(
            f"--create-branch requires a git checkout at {harness} (git rev-parse failed)."
        )
    r2 = subprocess.run(
        ["git", "checkout", "-b", branch],
        cwd=harness,
        capture_output=True,
        text=True,
    )
    if r2.returncode != 0:
        raise RuntimeError(
            f"git checkout -b {branch!r} failed: {r2.stderr or r2.stdout}"
        )


def _cmd_improve(args: argparse.Namespace) -> int:
    harness = Path(args.harness).resolve()
    messages = Path(args.messages).resolve()

    if args.create_branch:
        _create_git_branch(harness, args.create_branch)

    extra: dict[str, str | None] = {}
    if args.cli_extra:
        for pair in args.cli_extra:
            if "=" in pair:
                k, _, v = pair.partition("=")
                extra[k.strip()] = v.strip() if v else None
            else:
                extra[pair] = None

    show_banner = args.dry_run or not args.quiet
    if show_banner:
        print(
            fmt_startup_banner(
                messages_file=messages,
                harness_dir=harness,
                cycles=args.cycles,
                no_critic=args.no_critic,
                permission_mode=args.permission_mode,
                dry_run=args.dry_run,
            ),
            flush=True,
        )

    if not args.dry_run:
        for line in live_run_stderr_lines(prog="meta-harness"):
            print(line, file=sys.stderr, flush=True)
        if args.quiet:
            print(
                "meta-harness: --quiet is on: phase logs on stdout are hidden; "
                "errors still go to stderr.",
                file=sys.stderr,
                flush=True,
            )

    def _stdout_log(msg: str) -> None:
        print(msg, flush=True)

    log_fn = None if (args.dry_run or args.quiet) else _stdout_log

    try:
        result = asyncio.run(
            run_improve_session(
                messages_file=messages,
                harness_dir=harness,
                dry_run=args.dry_run,
                transcript_path=args.transcript,
                permission_mode=args.permission_mode,
                model=args.model,
                enable_file_checkpointing=args.file_checkpointing,
                cli_path=args.cli_path,
                extra_args=extra or None,
                snapshot_max_depth=args.snapshot_depth,
                cycles=args.cycles,
                no_critic=args.no_critic,
                log=log_fn,
            )
        )
    except Exception as e:
        print(f"meta-harness: {e}", file=sys.stderr)
        return 1

    if args.dry_run:
        print(fmt_dry_run_intro())
        print(fmt_block_title("GAN loop"))
        print(result.get("gan_explainer", ""))
        print(fmt_block_title("Generator — system prompt"))
        print(result.get("system_prompt_generator", ""))
        if not result.get("no_critic"):
            print(fmt_block_title("Critic — system prompt"))
            print(result.get("system_prompt_critic", ""))
        print(fmt_block_title("Cycle 1 — generator user prompt (full)"))
        print(result.get("user_prompt", ""))
        if not result.get("no_critic") and result.get("critic_prompt_preview"):
            print(fmt_block_title("Cycle 1 — critic user prompt (full)"))
            print(result["critic_prompt_preview"])
        return 0

    if not args.quiet:
        tp = Path(result["transcript_path"]) if result.get("transcript_path") else None
        print(
            fmt_final_summary(
                harness_dir=harness,
                result_subtype=result.get("result_subtype"),
                transcript_path=tp,
            )
        )
    return 0


def _load_dotenv_optional() -> None:
    """Load `.env` from cwd when `python-dotenv` is installed (e.g. dev extra)."""
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    load_dotenv()


def main(argv: list[str] | None = None) -> None:
    _load_dotenv_optional()
    parser = argparse.ArgumentParser(
        prog="meta-harness",
        description=(
            "Improve agent harnesses using saved Claude Agent SDK session messages. "
            "By default runs a GAN-style loop: a generator (can edit) and a critic "
            "(read-only) alternate for several cycles."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    imp = sub.add_parser(
        "improve",
        help=(
            "Run generator/critic cycles on a harness using a saved SDK message export."
        ),
    )
    imp.add_argument(
        "--messages",
        required=True,
        type=Path,
        help=(
            "Path to a JSON file of Claude Agent SDK messages "
            "(see meta_harness.serialization.save_messages_json)."
        ),
    )
    imp.add_argument(
        "--harness",
        required=True,
        type=Path,
        help="Path to the harness git repository to improve (SDK cwd).",
    )
    imp.add_argument(
        "--cycles",
        type=int,
        default=1,
        metavar="N",
        help=(
            "Number of GAN cycles (default: 1). Each cycle: generator then critic. "
            "Ignored when --no-critic is set."
        ),
    )
    imp.add_argument(
        "--no-critic",
        action="store_true",
        help="Single generator pass only (no critic). Ignores --cycles.",
    )
    imp.add_argument(
        "--dry-run",
        action="store_true",
        help="Load messages and print assembled prompts; do not call the model.",
    )
    imp.add_argument(
        "--quiet",
        action="store_true",
        help=(
            "Suppress phase banners and final summary during a live run "
            "(startup banner is also hidden). Ignored for --dry-run."
        ),
    )
    imp.add_argument(
        "--transcript",
        type=Path,
        default=None,
        help="Append repr() of each SDK message from the improvement session to this file.",
    )
    imp.add_argument(
        "--create-branch",
        metavar="NAME",
        default=None,
        help="Run `git checkout -b NAME` in --harness before the agent (optional).",
    )
    imp.add_argument(
        "--permission-mode",
        default="acceptEdits",
        help="ClaudeAgentOptions.permission_mode (default: acceptEdits).",
    )
    imp.add_argument(
        "--model",
        default=None,
        help="Override model id passed to ClaudeAgentOptions.",
    )
    imp.add_argument(
        "--file-checkpointing",
        action="store_true",
        help="Enable SDK file checkpointing on the harness tree.",
    )
    imp.add_argument(
        "--cli-path",
        type=Path,
        default=None,
        help="Explicit path to the Claude Code CLI binary.",
    )
    imp.add_argument(
        "--cli-extra",
        action="append",
        metavar="KEY=VAL",
        default=[],
        help="Extra CLI flags (repeatable). Pass key=value or key for boolean flags.",
    )
    imp.add_argument(
        "--snapshot-depth",
        type=int,
        default=3,
        help="Max directory depth for harness tree snapshot (default: 3).",
    )
    imp.set_defaults(func=_cmd_improve)

    ns = parser.parse_args(argv)
    code = ns.func(ns)
    sys.exit(code)


if __name__ == "__main__":
    main()
