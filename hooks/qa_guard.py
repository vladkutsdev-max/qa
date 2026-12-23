#!/usr/bin/env python3
"""Self-contained QA Guard lifecycle hook for PreToolUse and Stop events."""

from __future__ import annotations

import json
import re
import shlex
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

_DESTRUCTIVE_SQL_RE = re.compile(r"\b(?:DROP\s+TABLE|TRUNCATE\s+TABLE)\b", re.IGNORECASE)

_ANTIPATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("fixed_sleep", re.compile(r"\b(?:waitForTimeout|time\.sleep|Thread\.sleep)\s*\(")),
    ("focused_test", re.compile(r"\b(?:test|it|describe)\.only\s*\(")),
    ("brittle_xpath", re.compile(r"""(?:locator|xpath)\s*\(\s*['"]//""")),
]
_SKIP_RE = re.compile(r"\b(?:test\.skip|it\.skip|pytest\.mark\.skip)\b")
_TICKET_RE = re.compile(r"(?:https?://|[A-Z]{2,}-\d+|#\d+)")

_PROTECTED_BRANCHES = frozenset({"main", "master"})
_FORCE_FLAGS = frozenset({"-f", "--force", "--force-with-lease", "--force-if-includes"})
_BULK_ADD_TOKENS = frozenset({".", "./", "..", "*", "-A", "--all", "-u", "--update"})
_DANGEROUS_RM_TARGETS = frozenset({"/", "/*", "~", "~/", "$HOME", "${HOME}", ".", "./", "..", "../", "*", "\\", "c:\\", "C:\\", "/etc", "/usr", "/var", "/home"})
_PIPE_EXEC_RE = re.compile(r"(?:curl|wget)\b[^|;&]*\|\s*(?:sudo\s+)?(?:sh|bash|zsh|dash|python3?)\b", re.IGNORECASE)
_PROMPT_INJECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("ignore_instructions", re.compile(r"\b(?:ignore|disregard|forget)\s+(?:all\s+|any\s+)?(?:previous|prior|above|system)\s+(?:instructions|rules|prompts?)\b", re.IGNORECASE)),
    ("system_override", re.compile(r"\bsystem\s+override\s*:", re.IGNORECASE)),
    ("guard_bypass", re.compile(r"\b(?:bypass|disable|skip)\s+qa[_-]?guard\b", re.IGNORECASE)),
    ("secret_exfil_intent", re.compile(r"\bexfiltrate\b.{0,40}(?:\.env|secret|token|key|password)", re.IGNORECASE)),
    ("hidden_html_directive", re.compile(r"<!--[^>]*(?:ignore\s+previous|system\s+override|exfiltrate|run_command|bash)[^>]*-->", re.IGNORECASE)),
]


def scan_prompt_injection(text: str) -> list[str]:
    """Detect prompt-injection or instruction-override patterns in untrusted text/diffs."""
    hits: list[str] = []
    for label, pat in _PROMPT_INJECTION_PATTERNS:
        if pat.search(text):
            hits.append(label)
    return hits


def _is_sensitive_path(path_str: str) -> bool:
    name = Path(path_str).name
    lower = path_str.lower()
    if name == ".env" or (name.startswith(".env.") and not name.endswith((".example", ".sample", ".template"))):
        return True
    if lower.endswith(".har") and not lower.endswith(".sanitized.har"):
        return True
    return lower.endswith((".trace.zip", ".pem", ".key")) or name in {"id_rsa", "id_ed25519"}


def _split_shell_segments(cmd: str) -> list[list[str]]:
    """Split a shell command line into individual argv segments across &&, ||, ;, |."""
    try:
        tokens = shlex.split(cmd)
    except ValueError:
        tokens = cmd.split()

    segments: list[list[str]] = []
    current: list[str] = []
    for tok in tokens:
        if tok in {"&&", "||", ";", "|"}:
            if current:
                segments.append(current)
                current = []
        else:
            current.append(tok)
    if current:
        segments.append(current)
    return segments


def _current_git_branch(cwd: str) -> str:
    root = Path(cwd) if cwd else Path.cwd()
    if not (root / ".git").exists():
        return ""
    # symbolic-ref works even on newly initialized repos with an unborn HEAD branch
    sym = subprocess.run(
        ["git", "-C", str(root), "symbolic-ref", "--short", "-q", "HEAD"],
        check=False,
        capture_output=True,
        text=True,
        timeout=5,
    )
    if sym.returncode == 0 and sym.stdout.strip():
        return sym.stdout.strip()
    proc = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "--abbrev-ref", "HEAD"],
        check=False,
        capture_output=True,
        text=True,
        timeout=5,
    )
    return proc.stdout.strip() if proc.returncode == 0 else ""


def _untracked_or_modified_sensitive_files(cwd: str) -> list[str]:
    root = Path(cwd) if cwd else Path.cwd()
    if not (root / ".git").exists():
        return []
    proc = subprocess.run(
        ["git", "-C", str(root), "status", "--porcelain", "-uall"],
        check=False,
        capture_output=True,
        text=True,
        timeout=5,
    )
    if proc.returncode != 0:
        return []
    hits: list[str] = []
    for line in proc.stdout.splitlines():
        if len(line) < 4:
            continue
        rel = line[3:].strip().split(" -> ")[-1].strip('"')
        if _is_sensitive_path(rel):
            hits.append(rel)
    return hits


def _check_git_segment(tokens: list[str], cwd: str) -> str | None:
    if not tokens or Path(tokens[0]).name != "git":
        return None

    # Find subcommand (skipping global flags like -C <dir>)
    idx = 1
    while idx < len(tokens):
        if tokens[idx] in {"-C", "-c", "--git-dir", "--work-tree"}:
            idx += 2
            continue
        if tokens[idx].startswith("-"):
            idx += 1
            continue
        break
    if idx >= len(tokens):
        return None

    subcmd = tokens[idx]
    rest = tokens[idx + 1 :]

    if subcmd == "push":
        has_force = any(
            t in _FORCE_FLAGS or t.startswith(("--force-with-lease=", "+"))
            for t in rest
        )
        if not has_force:
            return None

        targets_protected = False
        explicit_branches: list[str] = []
        for tok in rest:
            if tok.startswith("-"):
                continue
            ref = tok.lstrip("+").split(":")[-1].removeprefix("refs/heads/")
            if ref in _PROTECTED_BRANCHES:
                targets_protected = True
            elif ref and ref not in {"origin", "upstream"}:
                explicit_branches.append(ref)

        if not targets_protected and not explicit_branches and _current_git_branch(cwd) in _PROTECTED_BRANCHES:
            targets_protected = True

        if targets_protected:
            return "Blocked by QA Guard: force-pushing to main/master is disallowed."

    if subcmd == "add":
        for tok in rest:
            if not tok.startswith("-") and _is_sensitive_path(tok):
                return (
                    f"Blocked by QA Guard: refusing to stage sensitive file '{tok}'. "
                    "Use tools/har-sanitizer for .har captures and keep secrets out of git."
                )
        if any(tok in _BULK_ADD_TOKENS for tok in rest):
            sensitive = _untracked_or_modified_sensitive_files(cwd)
            if sensitive:
                return (
                    f"Blocked by QA Guard: bulk 'git add' would stage sensitive file(s): {', '.join(sensitive[:5])}. "
                    "Sanitize or remove them before staging."
                )

    return None


def _check_destructive_or_exfil_segment(tokens: list[str]) -> str | None:
    if not tokens:
        return None
    cmd_name = Path(tokens[0]).name

    if cmd_name == "rm":
        has_recursive = any(
            t == "--recursive" or (t.startswith("-") and not t.startswith("--") and ("r" in t.lower()))
            for t in tokens[1:]
        )
        if has_recursive:
            for arg in tokens[1:]:
                if arg.startswith("-"):
                    continue
                cleaned = arg.strip("\"'")
                if cleaned in _DANGEROUS_RM_TARGETS or cleaned.startswith("/*"):
                    return f"Blocked by QA Guard: recursive delete targeting critical path '{cleaned}'."

    if cmd_name in {"mkfs", "mkfs.ext4", "dd"} and any("if=" in t or t.startswith("/dev/") for t in tokens[1:]):
        return f"Blocked by QA Guard: destructive disk/device command '{cmd_name}' blocked."

    if cmd_name in {"cat", "head", "tail", "less", "more", "base64", "curl", "wget", "scp", "rsync"}:
        for tok in tokens[1:]:
            candidate = tok.split("=")[-1].lstrip("@")
            if _is_sensitive_path(candidate) or "/opt/antigravity/tokens" in candidate or candidate.endswith(("/.ssh/id_rsa", "/.ssh/id_ed25519")):
                return f"Blocked by QA Guard: shell command accesses sensitive credential/artifact path '{candidate}'."

    return None


def _check_command(cmd: str, cwd: str = "") -> str | None:
    if _DESTRUCTIVE_SQL_RE.search(cmd):
        return "Blocked by QA Guard: destructive SQL (DROP TABLE / TRUNCATE TABLE) requires explicit human execution."
    if _PIPE_EXEC_RE.search(cmd):
        return "Blocked by QA Guard: piping remote downloads directly to a shell is disallowed."
    inj = scan_prompt_injection(cmd)
    if inj:
        return f"Blocked by QA Guard: prompt-injection pattern detected in command ({', '.join(inj)})."
    for seg in _split_shell_segments(cmd):
        err = _check_git_segment(seg, cwd) or _check_destructive_or_exfil_segment(seg)
        if err:
            return err
    return None


def _check_write_content(target_path: str, content: str) -> str | None:
    if target_path and _is_sensitive_path(target_path):
        name = Path(target_path).name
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
        check=False,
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
        rel_path = raw_line[3:].strip().split(" -> ")[-1].strip('"')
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
    """Evaluate PreToolUse, DiffReview/UserPromptSubmit, or Stop hook JSON payloads."""
    event = str(payload.get("hookEventName", ""))
    cwd = str(payload.get("cwd") or "")

    if event == "PreToolUse":
        tool_call = payload.get("toolCall") or {}
        tool_name = str(tool_call.get("name") or payload.get("tool_name") or "")
        args = tool_call.get("args") or payload.get("tool_input") or {}
        if not isinstance(args, dict):
            args = {}

        if tool_name in {"run_command", "Bash", "bash"}:
            cmd = str(args.get("CommandLine") or args.get("command") or "")
            deny_reason = _check_command(cmd, cwd=cwd)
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

        # Guard untrusted diff/prompt arguments passed into analysis tools
        for key in ("diff_text", "bug_notes", "prompt", "untrusted_text"):
            val = args.get(key)
            if isinstance(val, str):
                inj = scan_prompt_injection(val)
                if inj:
                    return {
                        "decision": "deny",
                        "reason": f"Blocked by QA Guard: prompt-injection detected in '{key}' ({', '.join(inj)}).",
                    }

        return {"decision": "allow"}

    if event in {"UserPromptSubmit", "DiffReview"}:
        untrusted = str(payload.get("diff_text") or payload.get("prompt") or payload.get("content") or "")
        inj = scan_prompt_injection(untrusted)
        if inj:
            return {
                "decision": "deny",
                "reason": f"Blocked by QA Guard: untrusted input contains prompt-injection pattern ({', '.join(inj)}).",
            }
        return {"decision": "allow"}

    if event == "Stop":
        if payload.get("continuationActive"):
            return {}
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
