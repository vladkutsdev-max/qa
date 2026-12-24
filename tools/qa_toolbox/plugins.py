"""Community plugin and custom QA rule pack loader (drop-in JSON rules + Python entry points)."""

from __future__ import annotations

import importlib.metadata
import json
import re
from pathlib import Path
from typing import Any

from ._paths import resolve_qa_root

_VALID_SEVERITIES = frozenset({"LOW", "MEDIUM", "HIGH", "CRITICAL"})


def _normalize_rule(raw: dict[str, Any], source: str) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    rule_id = str(raw.get("id") or raw.get("rule") or "").strip()
    pattern_str = raw.get("pattern")
    if not rule_id or not isinstance(pattern_str, str) or not pattern_str:
        return None
    try:
        compiled = re.compile(pattern_str, re.IGNORECASE)
    except re.error:
        return None
    severity = str(raw.get("severity") or "MEDIUM").upper()
    if severity not in _VALID_SEVERITIES:
        severity = "MEDIUM"
    enforcement = "blocking" if str(raw.get("enforcement", "advisory")).lower() == "blocking" else "advisory"
    scope = str(raw.get("scope") or "path").lower()  # "path" or "added_line"
    return {
        "id": rule_id,
        "tag": str(raw.get("tag") or rule_id),
        "severity": severity,
        "enforcement": enforcement,
        "scope": scope if scope in {"path", "added_line"} else "path",
        "message": str(raw.get("message") or f"Matched custom plugin rule '{rule_id}'."),
        "pattern": compiled,
        "source": source,
    }


def load_custom_qa_rules(
    *,
    repo_path: str | Path | None = None,
    qa_root: str | Path | None = None,
) -> list[dict[str, Any]]:
    """Discover custom QA rules from target `.agents/qa-rules/*.json`, toolkit packs, and Python entry_points."""
    rules: list[dict[str, Any]] = []
    candidate_dirs: list[Path] = []

    if repo_path is not None:
        candidate_dirs.append(Path(repo_path) / ".agents" / "qa-rules")

    root = resolve_qa_root(qa_root)
    candidate_dirs.append(root / "packs" / "rules")

    for rdir in candidate_dirs:
        if not rdir.is_dir():
            continue
        for jf in sorted(rdir.glob("*.json")):
            try:
                data = json.loads(jf.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            raw_list = data.get("rules") if isinstance(data, dict) else (data if isinstance(data, list) else [])
            for item in raw_list or []:
                norm = _normalize_rule(item, source=f"plugin_json:{jf.name}")
                if norm:
                    rules.append(norm)

    # Optional Python ecosystem SPI: entry_points(group="qa_toolbox.plugins")
    try:
        eps = importlib.metadata.entry_points(group="qa_toolbox.plugins")
        for ep in eps:
            provider = ep.load()
            provided = provider() if callable(provider) else []
            if isinstance(provided, dict):
                provided = provided.get("rules") or []
            for item in provided or []:
                norm = _normalize_rule(item, source=f"entry_point:{ep.name}")
                if norm:
                    rules.append(norm)
    except Exception:
        pass

    return rules
