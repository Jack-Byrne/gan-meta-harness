import asyncio
import sys
from pathlib import Path

from dotenv import load_dotenv

# Load repo-root `.env` regardless of cwd (e.g. `python tutorial/claude-test.py` vs `cd tutorial && ...`).
_REPO_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(_REPO_ROOT / ".env")

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    query,
    ResultMessage,
)

from meta_harness import save_messages_json
from meta_harness.prereq import live_run_stderr_lines

TUTORIAL_ROOT = Path(__file__).resolve().parent
SESSION_JSON = TUTORIAL_ROOT / "runs" / "session.json"


async def main() -> None:
    for line in live_run_stderr_lines(prog="tutorial/claude-test.py"):
        print(line, file=sys.stderr, flush=True)
    print(
        "Starting Claude Agent SDK session (stream output follows on stdout)…",
        flush=True,
    )

    SESSION_JSON.parent.mkdir(parents=True, exist_ok=True)
    messages: list = []

    target_file = TUTORIAL_ROOT / "buggy.py"
    prompt = (
        f"You are a Python code reviewer.\n"
        f"Working directory: {TUTORIAL_ROOT}\n"
        f"Target file (absolute path): {target_file}\n\n"
        f"Read the file at the path above, identify all bugs, then fix them in-place using Edit. "
        f"Do NOT guess alternate paths — the file is exactly at the path shown above. "
        f"After fixing, summarise each bug and its fix in a table."
    )

    async for message in query(
        prompt=prompt,
        options=ClaudeAgentOptions(
            cwd=str(TUTORIAL_ROOT),
            # Bash is included so the agent can run `pwd`/`ls` to self-orient if needed;
            # find / is blocked by the SDK's security policy regardless.
            allowed_tools=["Read", "Edit", "Glob", "Bash"],
            permission_mode="acceptEdits",
        ),
    ):
        messages.append(message)
        if isinstance(message, AssistantMessage):
            for block in message.content:
                if hasattr(block, "text"):
                    print(block.text)
                elif hasattr(block, "name"):
                    print(f"Tool: {block.name}")
        elif isinstance(message, ResultMessage):
            print(f"Done: {message.subtype}")

    save_messages_json(messages, SESSION_JSON)
    print(f"\nSaved {len(messages)} SDK messages to {SESSION_JSON}")


if __name__ == "__main__":
    asyncio.run(main())
