#!/usr/bin/env python3
"""Scan a target repository and emit a Pydantic-validated JSON QA onboarding profile."""

from __future__ import annotations

import json
import sys
from pathlib import Path

_SCRIPT_PATH = Path(__file__).resolve()
_QA_ROOT: Path | None = None
for parent in _SCRIPT_PATH.parents:
    candidate = parent / "tools" / "qa_toolbox"
    if candidate.is_dir():
        _QA_ROOT = parent
        sys.path.insert(0, str(parent / "tools"))
        break

from qa_toolbox.scanner import discover_project  # noqa: E402


def discover_details(target_dir: str) -> dict[str, object]:
    report = discover_project(target_dir, qa_root=_QA_ROOT)
    root = Path(target_dir).resolve()
    seed_files = [str(p.relative_to(root)) for p in root.glob("**/seed*.spec.*")][:10]
    workflow_files = (
        [str(p.relative_to(root)) for p in (root / ".github" / "workflows").glob("*.y*ml")]
        if (root / ".github" / "workflows").is_dir()
        else []
    )
    return {
        **report.model_dump(),
        "seed_specs": seed_files,
        "github_workflows": sorted(workflow_files),
    }


def main(argv: list[str] | None = None) -> int:
    target = argv[0] if argv else "."
    print(json.dumps(discover_details(target), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
