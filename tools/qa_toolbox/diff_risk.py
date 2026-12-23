"""Diff-to-risk analyzer and test anti-pattern scanner."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any

_TEST_FILE_RE = re.compile(
    r"(^|/)(tests?|__tests__|e2e|specs)/|\.(spec|test)\.[cm]?[jt]sx?$|(?:^|/)test_[^/]+\.py$|_test\.(py|go)$",
    re.IGNORECASE,
)

_RISK_RULES: list[tuple[str, str, re.Pattern[str]]] = [
    (
        "auth_rbac",
        "CRITICAL",
        re.compile(r"(auth|login|logout|session|jwt|oauth|token|rbac|permission|acl|policy|role)", re.IGNORECASE),
    ),
    (
        "payments_billing",
        "CRITICAL",
        re.compile(r"(payment|billing|stripe|checkout|invoice|refund|subscription|wallet|ledger)", re.IGNORECASE),
    ),
    (
        "db_migration",
        "HIGH",
        re.compile(r"(migration|alembic|prisma/migrations|flyway|liquibase|schema\.sql)", re.IGNORECASE),
    ),
    (
        "api_contract",
        "HIGH",
        re.compile(r"(openapi|swagger|graphql|schema\.json|/api/|routes?|controllers?|endpoints?)", re.IGNORECASE),
    ),
    (
        "ci_infra",
        "MEDIUM",
        re.compile(r"(\.github/workflows/|dockerfile|docker-compose|terraform|helm|k8s)", re.IGNORECASE),
    ),
]

_SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("private_key", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")),
    ("github_token", re.compile(r"\b(?:ghp|gho|ghu|ghs)_[A-Za-z0-9]{20,}\b")),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("stripe_live_key", re.compile(r"\bsk_live_[A-Za-z0-9]{16,}\b")),
]

_ANTIPATTERN_RULES: list[tuple[str, str, re.Pattern[str]]] = [
    (
        "fixed_sleep",
        "Avoid fixed waitForTimeout/sleep calls; wait on explicit UI state or network responses.",
        re.compile(r"\b(?:waitForTimeout|time\.sleep|Thread\.sleep)\s*\("),
    ),
    (
        "focused_test",
        "Remove .only() before committing so CI runs the full suite.",
        re.compile(r"\b(?:test|it|describe)\.only\s*\("),
    ),
    (
        "brittle_xpath",
        "Prefer semantic locators (getByRole/getByLabel) over deep XPath selectors.",
        re.compile(r"""(?:locator|xpath)\s*\(\s*['"]//"""),
    ),
]

_SKIP_RE = re.compile(r"\b(?:test\.skip|it\.skip|pytest\.mark\.skip)\b")
_TICKET_REF_RE = re.compile(r"(?:https?://|[A-Z]{2,}-\d+|#\d+)")


def is_test_file(path: str) -> bool:
    """Return True if path looks like an automated test or spec file."""
    return bool(_TEST_FILE_RE.search(path))


def scan_test_antipatterns(content: str, file_path: str = "<input>") -> list[dict[str, Any]]:
    """Scan test source text for deterministic QA anti-patterns."""
    findings: list[dict[str, Any]] = []
    for line_no, line in enumerate(content.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith(("//", "#", "*")):
            continue
        for rule_id, message, pattern in _ANTIPATTERN_RULES:
            if pattern.search(line):
                findings.append(
                    {
                        "file": file_path,
                        "line": line_no,
                        "rule": rule_id,
                        "message": message,
                        "snippet": stripped[:140],
                    }
                )
        if _SKIP_RE.search(line) and not _TICKET_REF_RE.search(line):
            findings.append(
                {
                    "file": file_path,
                    "line": line_no,
                    "rule": "untracked_skip",
                    "message": "Skipped test lacks a linked ticket/issue reference (e.g., JIRA-123 or #42).",
                    "snippet": stripped[:140],
                }
            )
    return findings


def _load_git_diff(repo_path: Path, base_ref: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo_path), "diff", "--no-color", base_ref],
        check=False,
        capture_output=True,
        text=True,
        timeout=15,
    )
    if proc.returncode != 0:
        raise ValueError(f"git diff failed: {proc.stderr.strip() or proc.stdout.strip()}")
    return proc.stdout


def analyze_git_diff_risk(
    diff_text: str | None = None,
    repo_path: str | Path | None = None,
    base_ref: str = "HEAD",
) -> dict[str, Any]:
    """Analyze a unified diff for QA risk domains, missing test updates, secrets, and test anti-patterns."""
    if diff_text is None:
        if not repo_path:
            raise ValueError("Provide either 'diff_text' or 'repo_path'.")
        diff_text = _load_git_diff(Path(repo_path), base_ref)

    files: dict[str, dict[str, Any]] = {}
    current_file: str | None = None

    for line in diff_text.splitlines():
        if line.startswith("diff --git "):
            parts = line.split(" b/", 1)
            current_file = parts[1].strip() if len(parts) == 2 else None
            if current_file and current_file not in files:
                files[current_file] = {"added_lines": [], "risk_tags": []}
            continue
        if line.startswith("+++ b/"):
            current_file = line[6:].strip()
            if current_file and current_file not in files:
                files[current_file] = {"added_lines": [], "risk_tags": []}
            continue
        if line.startswith("+") and not line.startswith("+++") and current_file:
            files[current_file]["added_lines"].append(line[1:])

    high_risk_areas: list[dict[str, Any]] = []
    test_files_changed: list[str] = []
    app_files_changed: list[str] = []
    antipatterns: list[dict[str, Any]] = []
    secret_alerts: list[dict[str, Any]] = []

    severity_rank = {"LOW": 1, "MEDIUM": 2, "HIGH": 3, "CRITICAL": 4}
    overall_severity = "LOW"

    for fpath, info in sorted(files.items()):
        is_test = is_test_file(fpath)
        if is_test:
            test_files_changed.append(fpath)
        elif not fpath.lower().endswith((".md", ".rst", ".txt")):
            app_files_changed.append(fpath)

        matched_tags: list[str] = []
        file_severity = "LOW"
        if not is_test:
            for tag, sev, regex in _RISK_RULES:
                if regex.search(fpath):
                    matched_tags.append(tag)
                    if severity_rank[sev] > severity_rank[file_severity]:
                        file_severity = sev
            if matched_tags:
                high_risk_areas.append({"file": fpath, "severity": file_severity, "tags": matched_tags})
                if severity_rank[file_severity] > severity_rank[overall_severity]:
                    overall_severity = file_severity

        added_block = "\n".join(info["added_lines"])
        if is_test and added_block:
            antipatterns.extend(scan_test_antipatterns(added_block, file_path=fpath))

        for line in info["added_lines"]:
            for secret_kind, pat in _SECRET_PATTERNS:
                if pat.search(line):
                    secret_alerts.append({"file": fpath, "type": secret_kind})
                    overall_severity = "CRITICAL"

    missing_test_changes = bool(app_files_changed and not test_files_changed)
    if missing_test_changes and severity_rank[overall_severity] < severity_rank["MEDIUM"]:
        overall_severity = "MEDIUM"

    recommended_skills = ["pr-test-review"]
    all_tags = {tag for area in high_risk_areas for tag in area["tags"]}
    if "api_contract" in all_tags:
        recommended_skills.append("api-contract-audit")
    if any(f.endswith((".ts", ".tsx", ".js", ".jsx")) for f in files):
        recommended_skills.append("playwright-e2e")

    return {
        "files_changed": len(files),
        "overall_risk": overall_severity,
        "app_files_changed": app_files_changed,
        "test_files_changed": test_files_changed,
        "missing_test_changes": missing_test_changes,
        "high_risk_areas": high_risk_areas,
        "test_antipatterns": antipatterns,
        "secret_alerts": secret_alerts,
        "recommended_skills": recommended_skills,
    }
