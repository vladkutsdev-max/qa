"""Diff-to-risk analyzer with Python AST inspection, blocking/advisory separation, and test anti-pattern scanning."""

from __future__ import annotations

import ast
import re
import subprocess
import textwrap
from pathlib import Path
from typing import Any

_TEST_FILE_RE = re.compile(
    r"(^|/)(tests?|__tests__|e2e|specs)/|\.(spec|test)\.[cm]?[jt]sx?$|(?:^|/)test_[^/]+\.py$|_test\.(py|go)$",
    re.IGNORECASE,
)

_AUTHOR_FP_RE = re.compile(r"(?:^|[/._-])(?:AUTHORS?(?:$|[/._-])|author(?:s?(?:$|[/._-]|[A-Z0-9])))")

_RISK_RULES: list[tuple[str, str, re.Pattern[str]]] = [
    (
        "auth_rbac",
        "CRITICAL",
        re.compile(
            r"(?:^|[/._-])(auth|authn|authz|authorize|authentication|login|logout|session|jwt|oauth|token|rbac|permission|acl|policy|role)s?(?=[A-Z0-9/_.-]|$)",
            re.IGNORECASE,
        ),
    ),
    (
        "payments_billing",
        "CRITICAL",
        re.compile(
            r"(?:^|[/._-])(?i:payment|billing|stripe|checkout|invoice|refund|subscription|wallet|ledger)s?(?=[A-Z0-9/_.-]|$)"
        ),
    ),
    (
        "db_migration",
        "HIGH",
        re.compile(r"(migration|alembic|prisma/migrations|flyway|liquibase|schema\.sql)", re.IGNORECASE),
    ),
    (
        "api_contract",
        "HIGH",
        re.compile(r"(openapi|swagger|graphql|schema\.json|/api/|routes?|routing|routers?|controllers?|endpoints?)", re.IGNORECASE),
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
_BLOCKING_ANTIPATTERNS = frozenset({"fixed_sleep", "fixed_sleep_ast", "focused_test", "untracked_skip"})


def is_test_file(path: str) -> bool:
    """Return True if path looks like an automated test or spec file."""
    return bool(_TEST_FILE_RE.search(path))


def _parse_python_ast_lenient(source: str) -> tuple[ast.Module | None, bool]:
    """Parse Python source or dedented diff hunk without mistaking strings/comments for calls."""
    if not source.strip():
        return None, False
    candidates = [source, textwrap.dedent(source)]
    indented = textwrap.indent(textwrap.dedent(source), "    ")
    candidates.append(f"def _qa_hunk_wrapper():\n{indented}\n")
    for candidate in candidates:
        try:
            return ast.parse(candidate), True
        except SyntaxError:
            continue
    return None, False


def _call_name(node: ast.Call) -> str:
    func = node.func
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        owner = func.value.id if isinstance(func.value, ast.Name) else ""
        return f"{owner}.{func.attr}" if owner else func.attr
    return ""


def _is_dynamic_sql_arg(node: ast.AST) -> bool:
    if isinstance(node, ast.JoinedStr):
        return True
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Mod, ast.Add)):
        return True
    return isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "format"


def _analyze_python_ast(source: str, file_path: str, is_test: bool) -> list[dict[str, Any]]:
    """Inspect parsed Python AST nodes for SQL injection, shell=True, auth boundaries, billing float math, and test sleeps."""
    tree, parsed = _parse_python_ast_lenient(source)
    if not parsed or tree is None:
        return []

    findings: list[dict[str, Any]] = []
    has_decimal = "Decimal" in source
    is_billing_ctx = bool(re.search(r"(payment|billing|pricing|checkout|refund|tax|total)", file_path, re.IGNORECASE))
    seen: set[tuple[str, int]] = set()

    for node in ast.walk(tree):
        line = int(getattr(node, "lineno", 1) or 1)
        if isinstance(node, ast.Call):
            cname = _call_name(node)

            # 1. Dynamic SQL execution (SQLi risk)
            if (
                cname.endswith(("execute", "executemany"))
                and node.args
                and _is_dynamic_sql_arg(node.args[0])
                and ("sql_injection_ast", line) not in seen
            ):
                seen.add(("sql_injection_ast", line))
                findings.append(
                    {
                        "source": "ast_analyzer",
                        "rule": "sql_injection_ast",
                        "file": file_path,
                        "line": line,
                        "severity": "CRITICAL",
                        "enforcement": "blocking",
                        "confidence": "ast",
                        "risk_tags": ["db_security"],
                        "message": f"Dynamic SQL expression passed to {cname}() without parameterization.",
                    }
                )

            # 2. Shell command execution with shell=True or os.system
            if cname in {"subprocess.run", "subprocess.Popen", "subprocess.call", "subprocess.check_output"}:
                shell_true = any(
                    kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True
                    for kw in node.keywords
                )
                if shell_true and ("shell_injection_ast", line) not in seen:
                    seen.add(("shell_injection_ast", line))
                    findings.append(
                        {
                            "source": "ast_analyzer",
                            "rule": "shell_injection_ast",
                            "file": file_path,
                            "line": line,
                            "severity": "CRITICAL",
                            "enforcement": "blocking",
                            "confidence": "ast",
                            "risk_tags": ["command_execution"],
                            "message": f"{cname}(..., shell=True) detected via AST; pass argument list with shell=False.",
                        }
                    )
            elif cname == "os.system" and ("shell_injection_ast", line) not in seen:
                seen.add(("shell_injection_ast", line))
                findings.append(
                    {
                        "source": "ast_analyzer",
                        "rule": "shell_injection_ast",
                        "file": file_path,
                        "line": line,
                        "severity": "CRITICAL",
                        "enforcement": "blocking",
                        "confidence": "ast",
                        "risk_tags": ["command_execution"],
                        "message": "os.system() detected via AST; avoid shell interpolation.",
                    }
                )

            # 3. Real time.sleep() call in Python test code (ignoring comments/docstrings)
            if is_test and cname in {"time.sleep", "sleep"} and ("fixed_sleep_ast", line) not in seen:
                seen.add(("fixed_sleep_ast", line))
                findings.append(
                    {
                        "source": "ast_analyzer",
                        "rule": "fixed_sleep_ast",
                        "file": file_path,
                        "line": line,
                        "severity": "HIGH",
                        "enforcement": "blocking",
                        "confidence": "ast",
                        "risk_tags": ["flake_risk"],
                        "message": "Actual time.sleep() AST call in test code; wait on explicit readiness instead.",
                    }
                )

            # 4. Route / Auth dependency markers
            if (
                not is_test
                and (cname == "Depends" or cname.endswith((".get", ".post", ".put", ".patch", ".delete", ".route")))
                and ("api_contract_ast", line) not in seen
            ):
                seen.add(("api_contract_ast", line))
                findings.append(
                    {
                        "source": "ast_analyzer",
                        "rule": "api_contract_ast",
                        "file": file_path,
                        "line": line,
                        "severity": "HIGH",
                        "enforcement": "advisory",
                        "confidence": "ast",
                        "risk_tags": ["api_contract"],
                        "message": f"Endpoint/dependency signature {cname}() modified; verify auth & boundary tests.",
                    }
                )

            # 5. Binary float currency rounding without Decimal
            if (
                not is_test
                and is_billing_ctx
                and not has_decimal
                and cname == "round"
                and node.args
                and isinstance(node.args[0], ast.BinOp)
                and ("billing_float_ast", line) not in seen
            ):
                seen.add(("billing_float_ast", line))
                findings.append(
                    {
                        "source": "ast_analyzer",
                        "rule": "billing_float_ast",
                        "file": file_path,
                        "line": line,
                        "severity": "HIGH",
                        "enforcement": "advisory",
                        "confidence": "ast",
                        "risk_tags": ["payments_billing"],
                        "message": "Binary float round() arithmetic in billing context without Decimal rounding.",
                    }
                )

        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and not is_test:
            for dec in node.decorator_list:
                dec_name = _call_name(dec) if isinstance(dec, ast.Call) else (
                    dec.id if isinstance(dec, ast.Name) else getattr(dec, "attr", "")
                )
                if (
                    any(k in dec_name.lower() for k in ("login_required", "permission", "auth", "role", "admin"))
                    and ("auth_boundary_ast", line) not in seen
                ):
                    seen.add(("auth_boundary_ast", line))
                    findings.append(
                        {
                            "source": "ast_analyzer",
                            "rule": "auth_boundary_ast",
                            "file": file_path,
                            "line": line,
                            "severity": "CRITICAL",
                            "enforcement": "advisory",
                            "confidence": "ast",
                            "risk_tags": ["auth_rbac"],
                            "message": f"Auth decorator '@{dec_name}' changed on {node.name}(); verify 401/403 coverage.",
                        }
                    )

    return findings


def scan_test_antipatterns(content: str, file_path: str = "<input>") -> list[dict[str, Any]]:
    """Scan test source text for deterministic QA anti-patterns (AST-verified for Python files)."""
    findings: list[dict[str, Any]] = []
    is_py = file_path.endswith(".py")
    ast_tree, ast_ok = _parse_python_ast_lenient(content) if is_py else (None, False)

    if ast_ok:
        ast_items = _analyze_python_ast(content, file_path, is_test=True)
        for item in ast_items:
            if item["rule"] == "fixed_sleep_ast":
                findings.append(
                    {
                        "file": file_path,
                        "line": item["line"],
                        "rule": "fixed_sleep",
                        "message": item["message"],
                        "snippet": f"AST:{item['rule']} (line {item['line']})",
                    }
                )
        # Still inspect decorators / pytest.mark.skip cleanly via AST FunctionDefs
        if ast_tree is not None:
            raw_lines = content.splitlines()
            for node in ast.walk(ast_tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    for dec in node.decorator_list:
                        dec_line = int(getattr(dec, "lineno", 1) or 1)
                        line_txt = raw_lines[dec_line - 1].strip() if 1 <= dec_line <= len(raw_lines) else ""
                        if "pytest.mark.skip" in line_txt and not _TICKET_REF_RE.search(line_txt):
                            findings.append(
                                {
                                    "file": file_path,
                                    "line": dec_line,
                                    "rule": "untracked_skip",
                                    "message": "Skipped test lacks a linked ticket/issue reference (e.g., JIRA-123 or #42).",
                                    "snippet": line_txt[:140],
                                }
                            )
        return findings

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
    """Analyze a unified diff with AST + heuristic inspection, returning blocking vs advisory findings."""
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
    blocking_findings: list[dict[str, Any]] = []
    advisory_findings: list[dict[str, Any]] = []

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
        file_confidence = "heuristic"

        added_block = "\n".join(info["added_lines"])
        ast_findings = _analyze_python_ast(added_block, fpath, is_test=is_test) if fpath.endswith(".py") else []

        if not is_test:
            for tag, sev, regex in _RISK_RULES:
                match_target = _AUTHOR_FP_RE.sub("/", fpath) if tag == "auth_rbac" else fpath
                if regex.search(match_target):
                    matched_tags.append(tag)
                    if severity_rank[sev] > severity_rank[file_severity]:
                        file_severity = sev

            for item in ast_findings:
                if item["enforcement"] == "blocking":
                    blocking_findings.append(
                        {
                            "source": item["source"],
                            "rule": item["rule"],
                            "file": fpath,
                            "severity": item["severity"],
                            "enforcement": "blocking",
                            "confidence": "ast",
                            "message": item["message"],
                        }
                    )
                    if severity_rank[item["severity"]] > severity_rank[overall_severity]:
                        overall_severity = item["severity"]
                else:
                    advisory_findings.append(
                        {
                            "source": item["source"],
                            "rule": item["rule"],
                            "file": fpath,
                            "severity": item["severity"],
                            "enforcement": "advisory",
                            "confidence": "ast",
                            "message": item["message"],
                        }
                    )
                file_confidence = "ast"
                for rtag in item.get("risk_tags", []):
                    if rtag not in matched_tags:
                        matched_tags.append(rtag)
                if severity_rank[item["severity"]] > severity_rank[file_severity]:
                    file_severity = item["severity"]

            if matched_tags:
                high_risk_areas.append(
                    {
                        "file": fpath,
                        "severity": file_severity,
                        "tags": matched_tags,
                        "confidence": file_confidence,
                        "enforcement": "advisory",
                    }
                )
                if file_confidence == "heuristic":
                    advisory_findings.append(
                        {
                            "source": "path_heuristic",
                            "rule": f"path_{matched_tags[0]}",
                            "file": fpath,
                            "severity": file_severity,
                            "enforcement": "advisory",
                            "confidence": "heuristic",
                            "message": f"File path matched risk domain(s): {', '.join(matched_tags)}",
                        }
                    )
                if severity_rank[file_severity] > severity_rank[overall_severity]:
                    overall_severity = file_severity

        if is_test and added_block:
            found_aps = scan_test_antipatterns(added_block, file_path=fpath)
            antipatterns.extend(found_aps)
            for ap in found_aps:
                is_blk = ap["rule"] in _BLOCKING_ANTIPATTERNS
                target_bucket = blocking_findings if is_blk else advisory_findings
                target_bucket.append(
                    {
                        "source": "ast_analyzer" if str(ap["snippet"]).startswith("AST:") else "test_antipattern",
                        "rule": ap["rule"],
                        "file": fpath,
                        "severity": "HIGH" if is_blk else "MEDIUM",
                        "enforcement": "blocking" if is_blk else "advisory",
                        "confidence": "ast" if str(ap["snippet"]).startswith("AST:") else "heuristic",
                        "message": ap["message"],
                    }
                )

        for line in info["added_lines"]:
            for secret_kind, pat in _SECRET_PATTERNS:
                if pat.search(line):
                    secret_alerts.append({"file": fpath, "type": secret_kind})
                    blocking_findings.append(
                        {
                            "source": "secret_scan",
                            "rule": f"secret_{secret_kind}",
                            "file": fpath,
                            "severity": "CRITICAL",
                            "enforcement": "blocking",
                            "confidence": "heuristic",
                            "message": f"Potential {secret_kind} secret literal detected in added diff line.",
                        }
                    )
                    overall_severity = "CRITICAL"

    missing_test_changes = bool(app_files_changed and not test_files_changed)
    if missing_test_changes:
        if severity_rank[overall_severity] < severity_rank["MEDIUM"]:
            overall_severity = "MEDIUM"
        advisory_findings.append(
            {
                "source": "coverage_heuristic",
                "rule": "missing_test_changes",
                "file": app_files_changed[0],
                "severity": "MEDIUM",
                "enforcement": "advisory",
                "confidence": "heuristic",
                "message": "Application files changed without accompanying test file modifications.",
            }
        )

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
        "blocking_findings": blocking_findings,
        "advisory_findings": advisory_findings,
        "recommended_skills": recommended_skills,
    }


def analyze_diff_risk(
    diff_text: str | None = None,
    repo_path: str | Path | None = None,
    base_ref: str = "HEAD",
) -> dict[str, Any]:
    """Clean public library alias for analyze_git_diff_risk()."""
    return analyze_git_diff_risk(diff_text=diff_text, repo_path=repo_path, base_ref=base_ref)
