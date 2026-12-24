#!/usr/bin/env python3
"""Cross-platform (Linux, macOS, Windows) installer wrapper delegating to qa_toolbox.installer."""

from __future__ import annotations

import sys
from pathlib import Path

QA_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QA_ROOT / "tools"))

from qa_toolbox.installer import (
    AGENT_SKILL_DIRS,
    install,
    installer_main,
    list_available,
)

__all__ = ["AGENT_SKILL_DIRS", "QA_ROOT", "install", "installer_main", "list_available", "main"]


def main(argv: list[str] | None = None) -> int:
    return installer_main(argv)


if __name__ == "__main__":
    raise SystemExit(main())
