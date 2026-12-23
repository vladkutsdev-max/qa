#!/usr/bin/env python3
"""Self-contained QA Guard lifecycle hook for PreToolUse and Stop events."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

_TEST_FILE_RE = re.compile(
    r"(^|/)(tests?|__tests__|e2e|specs)/|\.(spec|test)\.[cm]?[jt]sx?$|(?:^|/)test_[^/]+\.py$|_test\.(py|go)$",
    re.IGNORECASE,
)

_SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("private_key", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")),
    ("github_token", re.compile(r"\b(?:ghp|gho|ghu|ghs)_[A-Za-z0-9]{20,}\b")),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("stripe_live_key", re.compile(r"\bsk_live_[A-Za-z0-9]{16,}\b")),
]

_STAGE_SENSITIVE_RE = re.compile(
    r"\bgit\s+add\b.*(?:\.env\b(?![\w.-]*example)|(?<!\.sanitized)\.har\b|\.trace\.zip\b|\bid_rsa\b|\.pem\b)",
    re.IGNORECASE,
)
_FORCE_PUSH_MAIN_RE = re.compile(r"\bgit\s+push\b.*(?:--force|-f\b).*\b(?:main|master)\b", re.IGNORECASE)
_DESTRUCTIVE_SQL_RE = re.compile(r"\b(?:DROP\s+TABLE|TRUNCATE\s+TABLE)\b", re.IGNORECASE)

_ANTIPATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("fixed_sleep", re.compile(r"\b(?:waitForTimeout|time\.sleep|Thread\.sleep)\s*\(")),
    ("focused_test", re.compile(r"\b(?:test|it|describe)\.only\s*\(")),
    ("brittle_xpath", re.compile(r"""(?:locator|xpath)\s*\(\s*['"]//""")),
]
_SKIP_RE = re.compile(r"\b(?:test\.skip|it\.skip|pytest\.mark\.skip)\b")
_TICKET_RE = re.compile(r"(?:https?://|[A-Z]{2,}-\d+|#\d+)")


def _check_command(cmd: str) -> str | None:
    if _STAGE_SENSITIVE_RE.search(cmd):
        return (
            "Blocked by QA Guard: avoid staging raw .har, .env, .trace.zip, or private key files. "
            "Use tools/har-sanitizer for .har captures and keep secrets out of git."
        )
    if _FORCE_PUSH_MAIN_RE.search(cmd):
        return "Blocked by QA Guard: force-pushing to main/master is disallowed."
    if _DESTRUCTIVE_SQL_RE.search(cmd):
        return "Blocked by QA Guard: destructive SQL (DROP TABLE / TRUNCATE TABLE) requires explicit human execution."
    return None


def _check_write_content(target_path: str, content: str) -> str | None:
    if target_path:
        name = Path(target_path).name
        if name == ".env" or (name.endswith(".har") and not name.endswith(".sanitized.har")):
            return f"Blocked by QA Guard: refusing to write sensitive file '{name}' directly."
    for kind, pattern in _SECRET_PATTERNS:
        if pattern.search(content):
            return f"Blocked by QA Guard: detected potential hardcoded secret ({kind}) in file edit."
    return None


def _scan_modified_tests(cwd: str) -> list[str]:
    root = Path(cwd) if cwd else Path.cwd()
    if not (root / ".git").exists():
        return []
    proc = subprocess.run(
        ["git", "-C", str(root), "status", "--porcelain", "-uall"],
        capture_output=True,
        text=True,
        timeout=5,
    )
    if proc.returncode != 0:
        return []

    issues: list[str] = []
    for raw_line in proc.stdout.splitlines():
        if len(raw_line) < 4:
            continue
        rel_path = raw_line[3:].strip().split(" -> ")[-1]
        if not _TEST_FILE_RE.search(rel_path):
            continue
        candidate = root / rel_path
        if not candidate.is_file():
            continue
        try:
            text = candidate.read_text(encoding="utf-8")
        except OSError:
            continue
        for idx, line in enumerate(text.splitlines(), start=1):
            stripped = line.strip()
            if not stripped or stripped.startswith(("//", "#", "*")):
                continue
            for rule, pat in _ANTIPATTERNS:
                if pat.search(line):
                    issues.append(f"{rel_path}:{idx} [{rule}]")
            if _SKIP_RE.search(line) and not _TICKET_RE.search(line):
                issues.append(f"{rel_path}:{idx} [untracked_skip]")
    return issues


def process_hook_event(payload: dict[str, Any]) -> dict[str, Any]:
    """Evaluate a PreToolUse or Stop hook JSON payload and return strict protocol JSON."""
    event = str(payload.get("hookEventName", ""))

    if event == "PreToolUse":
        tool_call = payload.get("toolCall") or {}
        tool_name = str(tool_call.get("name") or payload.get("tool_name") or "")
        args = tool_call.get("args") or payload.get("tool_input") or {}
        if not isinstance(args, dict):
            args = {}

        if tool_name in {"run_command", "Bash", "bash"}:
            cmd = str(args.get("CommandLine") or args.get("command") or "")
            deny_reason = _check_command(cmd)
            if deny_reason:
                return {"decision": "deny", "reason": deny_reason}
            return {"decision": "allow"}

        if tool_name in {"write_to_file", "replace_file_content", "Write", "Edit"}:
            target = str(args.get("TargetFile") or args.get("file_path") or "")
            text = "\n".join(
                str(args.get(k) or "")
                for k in ("CodeContent", "ReplacementContent", "content", "new_string")
            )
            deny_reason = _check_write_content(target, text)
            if deny_reason:
                return {"decision": "deny", "reason": deny_reason}
            return {"decision": "allow"}

        return {"decision": "allow"}

    if event == "Stop":
        if payload.get("continuationActive"):
            return {}
        cwd = str(payload.get("cwd") or "")
        issues = _scan_modified_tests(cwd)
        if issues:
            preview = ", ".join(issues[:6])
            return {
                "decision": "continue",
                "reason": (
                    f"QA Guard detected test anti-patterns in modified test files ({preview}). "
                    "Replace fixed sleeps with explicit waits, remove .only(), and link ticket IDs on skipped tests."
                ),
            }
        return {}

    return {}


def main() -> int:
    raw = sys.stdin.read().strip()
    if not raw:
        sys.stdout.write("{}\n")
        return 0
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        sys.stdout.write("{}\n")
        return 0

    result = process_hook_event(payload if isinstance(payload, dict) else {})
    sys.stdout.write(json.dumps(result) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
