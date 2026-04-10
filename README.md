# gan-meta-harness

Improve an **agent harness** repository by learning from **saved [Claude Agent SDK](https://docs.anthropic.com/en/docs/agent-sdk/python)** session messages. The tool runs a **generator vs. critic loop** (GAN-style meta-training): one agent edits the harness; a second agent **cannot** use the Edit tool—it challenges the changes using read-only file tools plus **Bash** (see [Security](#security-and-privacy)). You control how many cycles to run.

Inputs are **Anthropic/Claude only**: export messages from `async for message in query(...)`.

**Package name** `gan-meta-harness` may differ from your **Git repository name** until the project is published to PyPI; install from a path or git URL as shown below.

## How it works

```mermaid
flowchart TB
  subgraph input [Input]
    M[Saved SDK messages JSON]
    H[Harness git repo]
  end
  subgraph loop [GAN-style loop — repeat for each cycle]
    G[Generator agent — Read Edit Glob Bash]
    C[Critic agent — Read Glob Bash only]
    G --> C
    C -->|critique text| G
  end
  M --> G
  H --> G
  H --> C
```

1. **Load context** — Your session export is summarized (plus a shallow snapshot of the harness tree: `pyproject.toml`, prompts, etc.).
2. **Generator** — Uses the SDK with `cwd` = harness; may **Edit** files to improve prompts, tooling, logging, etc.
3. **Critic** — Separate session with **no Edit** (`disallowed_tools=["Edit"]`). It still has **Bash** (full shell) and can read the repo; it does not get a mathematical “safety” guarantee beyond tool lists—run on trusted trees. It writes a critique (risks, overfitting to one log, missing checks).
4. **Next cycle** — The critique is injected into the generator’s user prompt; the generator may revise. Repeat for **`--cycles N`**.

This is **not** a mathematical GAN; it is a **two-role adversarial *review* loop** implemented with two different system prompts and tool policies.

**`--no-critic`** — Skip the critic and run a **single generator pass** (simplest “one-shot” improve).

## Requirements

- Python 3.10+
- `ANTHROPIC_API_KEY` (or your SDK-supported auth)
- **A JSON file on disk** produced by *your* harness (or any script) that records the full **`async for message in query(...)`** stream and saves it with **`meta_harness.save_messages_json`**. Meta-harness does not run your benchmark for you—it only reads that file plus your harness repo.

## Install

```bash
pip install -e ".[dev]"
```

Dependency: `claude-agent-sdk>=0.1.58` (adjust as needed).

## Security and privacy

See **[SECURITY.md](SECURITY.md)** for API keys, `.env`, and reporting.

**Trust model.** Meta-harness assumes a **trusted** harness checkout (use a branch or worktree). Both generator and critic run through the Claude Agent SDK; **Bash is normal shell access** unless you constrain it via SDK/CLI options you control. This is not a sandboxed benchmark runner.

**Session exports.** JSON from `save_messages_json` can contain prompts, paths, tool output, and occasionally sensitive echoes. **Do not commit raw exports** to public repos without redaction. The directory containing `--messages` is visible to the meta-agent via `add_dirs`.

**Defaults.** The CLI defaults to `permission_mode=acceptEdits`, which auto-approves edits—convenient for automation, **aggressive** for interactive use. Prefer **`--dry-run`** first, then stricter permission modes if your SDK version supports them.

**`--transcript`.** Writes `repr()` of each SDK message from the **meta** run—useful for **debugging**, not a structured audit log.

## What your harness must do (message export)

Meta-harness has **no magic access** to past Claude runs. Whoever owns the harness is responsible for **persisting every SDK message** from a representative session (success or failure) to a JSON file. Then you point `meta-harness improve --messages` at that file.

**Contract:**

1. Use the [Claude Agent SDK](https://docs.anthropic.com/en/docs/agent-sdk/python) `query()` (or equivalent) as you already do.
2. Append each yielded message to a list: `messages.append(message)`.
3. When the stream finishes, call **`save_messages_json(messages, path)`** from this package (or build the same structure with `messages_to_export_dict` and write JSON yourself).

Below is a **minimal standalone script** you can drop next to a harness or in `scripts/export_session_for_meta_harness.py`. Install this package in the same environment as `claude-agent-sdk`, for example:

`pip install -e /path/to/gan-meta-harness`

(or add `gan-meta-harness` as a dependency from your git URL once you publish it).

```python
"""
Run one Claude Agent SDK session and save the full message stream for meta-harness.

Usage:
  pip install claude-agent-sdk gan-meta-harness   # or: pip install -e ../gan-meta-harness
  python export_session_for_meta_harness.py
  meta-harness improve --messages ./runs/latest_session.json --harness . --dry-run
"""

from __future__ import annotations

import asyncio
from pathlib import Path

from claude_agent_sdk import ClaudeAgentOptions, query

# From gan-meta-harness (this repo): serializes SDK dataclasses to meta-harness-sdk-messages-v1
from meta_harness import save_messages_json


async def main() -> None:
    out = Path("runs/latest_session.json")
    out.parent.mkdir(parents=True, exist_ok=True)

    messages: list = []
    async for message in query(
        prompt=(
            "Your real harness task prompt goes here — e.g. run evaluation, "
            "fix failing case, etc."
        ),
        options=ClaudeAgentOptions(
            cwd=".",  # set to your harness root if the agent should see that tree
            allowed_tools=["Read", "Edit", "Glob", "Bash"],
            permission_mode="acceptEdits",
        ),
    ):
        messages.append(message)

    save_messages_json(messages, out)
    print(f"Wrote {len(messages)} messages to {out.resolve()}")


if __name__ == "__main__":
    asyncio.run(main())
```

**Same pattern inside your own code:** wherever you already `async for message in query(...)`, keep a list and call `save_messages_json` at the end (or on failure—include partial streams if useful for debugging).

**Format:** the file is **`meta-harness-sdk-messages-v1`**: a JSON object with `schema_version` and `messages`, each entry a `dataclasses.asdict` snapshot plus `message_type` (`UserMessage`, `AssistantMessage`, `ResultMessage`, …). See [`meta_harness.serialization`](src/meta_harness/serialization.py).

## CLI

```bash
# Inspect prompts (no API calls): default = 1 cycle = generator + critic
meta-harness improve \
  --messages /path/to/session_messages.json \
  --harness /path/to/harness/repo \
  --dry-run

# Run 3 full cycles (generator → critic, repeated 3 times)
meta-harness improve \
  --messages /path/to/session_messages.json \
  --harness /path/to/harness/repo \
  --cycles 3 \
  --permission-mode acceptEdits

# Single generator only (no critic)
meta-harness improve \
  --messages /path/to/session_messages.json \
  --harness /path/to/harness/repo \
  --no-critic \
  --permission-mode acceptEdits
```

The directory containing `--messages` is on `add_dirs` so sidecar JSON next to the file is readable.

### Useful flags

| Flag | Meaning |
|------|--------|
| `--cycles N` | Run **N** (generator → critic) iterations (default **1**). Ignored with `--no-critic`. |
| `--no-critic` | One generator pass only. |
| `--create-branch NAME` | `git checkout -b` in the harness first. |
| `--transcript PATH` | Debug: log `repr()` of SDK messages from **this** meta run (not a formal audit format). |
| `--dry-run` | Print prompts; no model calls. |

### Environment

- **`ANTHROPIC_API_KEY`** — typical API auth for Claude Code / Agent SDK. Keep keys in the environment or a local `.env` that is **gitignored**—never commit them.

### Safety

- Use a **branch or git worktree** for `--harness`.
- Use **`--dry-run`** before spending tokens.
- Default **`acceptEdits`** is strong automation; treat first runs accordingly.

## Development

```bash
pytest
```

Contributing notes: [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT — see [LICENSE](LICENSE).

## References

- Claude Agent SDK: [Python docs](https://docs.anthropic.com/en/docs/agent-sdk/python)
- Stanford Meta-Harness (historical concept): [meta-harness-tbench2-artifact](https://github.com/stanford-iris-lab/meta-harness-tbench2-artifact)
