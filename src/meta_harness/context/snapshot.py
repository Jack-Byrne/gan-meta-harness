"""Structured harness-repo snapshot (depth-limited tree + file heads)."""

from __future__ import annotations

from pathlib import Path

_DEFAULT_SKIP_DIRS = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    "node_modules",
    ".pytest_cache",
    ".mypy_cache",
    "dist",
    "build",
    ".eggs",
}


def _iter_tree(root: Path, max_depth: int, _depth: int = 0) -> list[str]:
    lines: list[str] = []
    if _depth > max_depth:
        return lines
    try:
        entries = sorted(root.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
    except PermissionError:
        return [f"{'  ' * _depth}{root.name}/ [permission denied]"]
    for p in entries:
        if p.name in _DEFAULT_SKIP_DIRS:
            continue
        prefix = "  " * _depth
        if p.is_dir():
            lines.append(f"{prefix}{p.name}/")
            lines.extend(_iter_tree(p, max_depth, _depth + 1))
        else:
            try:
                st = p.stat()
                lines.append(f"{prefix}{p.name} ({st.st_size} bytes)")
            except OSError:
                lines.append(f"{prefix}{p.name}")
    return lines


def _read_head(path: Path, max_lines: int) -> str | None:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    ls = text.splitlines()
    if len(ls) <= max_lines:
        return text
    return "\n".join(ls[:max_lines]) + f"\n... ({len(ls) - max_lines} more lines)"


def gather_harness_snapshot(
    harness_root: str | Path,
    *,
    max_depth: int = 3,
    max_lines_per_file: int = 80,
    max_tree_lines: int = 400,
) -> str:
    """
    Build a compact text snapshot: directory tree + heads of likely harness files.

    This mirrors the Stanford meta-harness idea of front-loading environment context,
    adapted for a harness repository on disk (not a task sandbox).
    """
    root = Path(harness_root).resolve()
    if not root.is_dir():
        return f"[Harness snapshot error: not a directory: {root}]"

    tree_lines = _iter_tree(root, max_depth=max_depth)
    tree_block = "\n".join(tree_lines[:max_tree_lines])
    if len(tree_lines) > max_tree_lines:
        tree_block += f"\n... ({len(tree_lines) - max_tree_lines} more tree lines)"

    priority_names = (
        "pyproject.toml",
        "README.md",
        "agent.py",
        "harness.py",
        "CLAUDE.md",
        "AGENTS.md",
    )
    prompt_globs = ("**/prompt-templates/**/*.txt", "**/prompts/**/*.md", "**/*.txt")
    parts: list[str] = [f"Root: `{root}`", "", "### Directory tree (depth-limited)", "```", tree_block, "```"]

    seen: set[Path] = set()
    file_sections: list[str] = []

    for name in priority_names:
        p = root / name
        if p.is_file() and p not in seen:
            seen.add(p)
            head = _read_head(p, max_lines_per_file)
            if head is not None:
                rel = p.relative_to(root)
                file_sections.append(f"### `{rel}` (first lines)\n```\n{head}\n```")

    for pattern in prompt_globs:
        for p in root.glob(pattern):
            if not p.is_file() or p in seen:
                continue
            if "node_modules" in p.parts or ".venv" in p.parts:
                continue
            seen.add(p)
            head = _read_head(p, min(40, max_lines_per_file))
            if head is not None:
                rel = p.relative_to(root)
                file_sections.append(f"### `{rel}` (first lines)\n```\n{head}\n```")
            if len(file_sections) >= 12:
                break
        if len(file_sections) >= 12:
            break

    parts.extend(file_sections)

    # Optional: note CI / scripts if present
    for candidate in ("Makefile", "justfile", "package.json"):
        p = root / candidate
        if p.is_file() and p not in seen:
            head = _read_head(p, 40)
            if head:
                rel = p.relative_to(root)
                parts.append(f"### `{rel}` (first lines)\n```\n{head}\n```")
            break

    return "\n\n".join(parts)
