"""Setuptools hook registering toolkit asset trees under share/qa-toolbox for wheel/pipx installs."""

from __future__ import annotations

import os
from collections import defaultdict
from pathlib import Path

from setuptools import setup

_ROOT_FILES = ("AGENTS.md", "hooks.json", "mcp_config.json", "plugin.json")
_ASSET_DIRS = ("agents", "evals", "hooks", "mcp", "packs", "schemas", "skills", "templates")
_SKIP_PARTS = frozenset({"__pycache__", "node_modules", ".pytest_cache", "playwright-report", "test-results"})


def _collect_data_files() -> list[tuple[str, list[str]]]:
    grouped: dict[str, list[str]] = defaultdict(list)
    repo_root = Path(__file__).resolve().parent

    for root_name in _ROOT_FILES:
        if (repo_root / root_name).is_file():
            grouped["share/qa-toolbox"].append(root_name)

    for top_dir in _ASSET_DIRS:
        base = repo_root / top_dir
        if not base.is_dir():
            continue
        for cur_root, dirnames, filenames in os.walk(base):
            dirnames[:] = sorted(d for d in dirnames if d not in _SKIP_PARTS)
            cur_path = Path(cur_root)
            rel_dir = cur_path.relative_to(repo_root).as_posix()
            for fname in sorted(filenames):
                if fname.endswith((".pyc", ".pyo")):
                    continue
                grouped[f"share/qa-toolbox/{rel_dir}"].append((cur_path / fname).relative_to(repo_root).as_posix())

    return sorted(grouped.items())


setup(data_files=_collect_data_files())
