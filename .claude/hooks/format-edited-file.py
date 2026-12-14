"""Claude Code PostToolUse hook: format the file Claude just edited or wrote.

- backend/**/*.py            -> ruff format
- frontend/** (ts, css, ...) -> prettier (respects .prettierignore)
Anything else is left alone. Claude Code sends the tool call as JSON on stdin;
tool_input.file_path is always absolute. A failing formatter never blocks the edit:
it exits 1, which Claude Code treats as a non-blocking error.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

PRETTIER_SUFFIXES = {".ts", ".tsx", ".mts", ".js", ".mjs", ".jsx", ".css", ".json", ".md"}


def formatter_for(path: Path, project: Path) -> tuple[list[str], Path] | None:
    backend, frontend = project / "backend", project / "frontend"
    if path.suffix == ".py" and path.is_relative_to(backend):
        return ["uv", "run", "--quiet", "ruff", "format", str(path)], backend
    if (
        path.suffix in PRETTIER_SUFFIXES
        and path.is_relative_to(frontend)
        and "node_modules" not in path.parts
    ):
        command = ["pnpm", "exec", "prettier", "--write", "--log-level", "warn", str(path)]
        return command, frontend
    return None


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    file_path = payload.get("tool_input", {}).get("file_path")
    if not file_path:
        return 0
    project = Path(os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or ".").resolve()
    target = formatter_for(Path(file_path).resolve(), project)
    if target is None:
        return 0
    command, cwd = target
    result = subprocess.run(command, cwd=cwd, capture_output=True, text=True, timeout=60)
    if result.returncode != 0:
        print(f"format hook: {' '.join(command[:4])} failed: {result.stderr.strip()[:500]}",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
