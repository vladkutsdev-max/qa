"""Cross-platform path and packaged resource resolver for source checkouts and installed wheels."""

from __future__ import annotations

import importlib.resources
import os
import sys
import sysconfig
from pathlib import Path

_EXPECTED_ASSET_DIRS = ("skills", "hooks", "schemas", "packs")


def _looks_like_qa_root(candidate: Path) -> bool:
    return candidate.is_dir() and all((candidate / name).exists() for name in _EXPECTED_ASSET_DIRS)


def resolve_qa_root(explicit: str | Path | None = None) -> Path:
    """Locate the toolkit asset root (source checkout, QA_TOOLBOX_ROOT, or installed wheel share data)."""
    if explicit is not None:
        exp_path = Path(explicit).resolve()
        if str(explicit) != "." or _looks_like_qa_root(exp_path):
            return exp_path

    env_root = os.environ.get("QA_TOOLBOX_ROOT", "").strip()
    if env_root:
        env_path = Path(env_root).resolve()
        if _looks_like_qa_root(env_path):
            return env_path

    repo_root = Path(__file__).resolve().parents[2]
    if _looks_like_qa_root(repo_root):
        return repo_root

    try:
        pkg_bundled = Path(str(importlib.resources.files("qa_toolbox") / "_bundled"))
        if _looks_like_qa_root(pkg_bundled):
            return pkg_bundled
    except (ModuleNotFoundError, TypeError, OSError):
        pass

    for base in (Path(sys.prefix), Path(sysconfig.get_path("data") or sys.prefix)):
        share_root = base / "share" / "qa-toolbox"
        if _looks_like_qa_root(share_root):
            return share_root

    return repo_root


def resolve_asset(relative: str | Path, explicit_root: str | Path | None = None) -> Path:
    """Resolve an asset file or directory relative to the resolved QA toolkit root."""
    return resolve_qa_root(explicit_root) / Path(relative)
