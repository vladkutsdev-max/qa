"""Polyglot diff-to-risk analyzer with per-hunk Python AST, JS/TS lexer, repo context, and plugin rules."""

from __future__ import annotations

import ast
import re
import subprocess
import textwrap
from pathlib import Path
from typing import Any

from .plugins import load_custom_qa_rules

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
_HUNK_HEADER_RE = re.compile(r"^@@\s+-\d+(?:,\d+)?\s+\+(\d+)(?:,\d+)?\s+@@")
_JS_TS_SUFFIXES = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".mts", ".cjs", ".cts")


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
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod | ast.Add):
        return True
    return isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "format"


def _analyze_python_ast(
    source: str,
    file_path: str,
    is_test: bool,
    *,
    line_offset: int = 1,
) -> list[dict[str, Any]]:
    """Inspect parsed Python AST nodes for SQL injection, shell=True, auth boundaries, billing float math, and test sleeps."""
    tree, parsed = _parse_python_ast_lenient(source)
    if not parsed or tree is None:
        return []

    findings: list[dict[str, Any]] = []
    has_decimal = "Decimal" in source
    is_billing_ctx = bool(re.search(r"(payment|billing|pricing|checkout|refund|tax|total)", file_path, re.IGNORECASE))
    seen: set[tuple[str, int]] = set()

    for node in ast.walk(tree):
        rel_line = int(getattr(node, "lineno", 1) or 1)
        line = max(1, line_offset + rel_line - 1)
        if isinstance(node, ast.Call):
            cname = _call_name(node)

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

            if (
                not is_test
                and (
                    cname == "Depends"
                    or cname.endswith((".add_api_route", ".add_url_rule", ".include_router"))
                )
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

        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and not is_test:
            for dec in node.decorator_list:
                dec_line = max(1, line_offset + int(getattr(dec, "lineno", rel_line) or rel_line) - 1)
                dec_name = (
                    _call_name(dec)
                    if isinstance(dec, ast.Call)
                    else (dec.id if isinstance(dec, ast.Name) else getattr(dec, "attr", ""))
                )
                if isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute):
                    attr = dec.func.attr.lower()
                    if attr in {"get", "post", "put", "patch", "delete", "route", "websocket"}:
                        owner = dec_name.split(".", 1)[0].lower()
                        first_is_path = bool(
                            dec.args
                            and isinstance(dec.args[0], ast.Constant)
                            and isinstance(dec.args[0].value, str)
                            and dec.args[0].value.startswith("/")
                        )
                        if (
                            owner in {"app", "router", "bp", "blueprint", "api"}
                            or owner.endswith(("_router", "_bp", "_api"))
                            or first_is_path
                        ) and ("api_contract_ast", dec_line) not in seen:
                            seen.add(("api_contract_ast", dec_line))
                            findings.append(
                                {
                                    "source": "ast_analyzer",
                                    "rule": "api_contract_ast",
                                    "file": file_path,
                                    "line": dec_line,
                                    "severity": "HIGH",
                                    "enforcement": "advisory",
                                    "confidence": "ast",
                                    "risk_tags": ["api_contract"],
                                    "message": f"Route decorator @{dec_name}() modified; verify auth & boundary tests.",
                                }
                            )
                if (
                    any(k in dec_name.lower() for k in ("login_required", "permission", "auth", "role", "admin"))
                    and ("auth_boundary_ast", dec_line) not in seen
                ):
                    seen.add(("auth_boundary_ast", dec_line))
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


_REGEX_PREFIX_TOKENS = frozenset({"", "=", "(", "[", ",", ":", "!", "?", "&", "|", "{", "}", ";", "~", "^", "+", "-", "*"})


def _strip_js_ts_comments_and_strings(source: str) -> tuple[str, list[tuple[int, str]]]:
    """Strip JS/TS comments, regex literals, and plain strings while preserving newlines & template bodies."""
    out_chars: list[str] = []
    templates: list[tuple[int, str]] = []
    i = 0
    n = len(source)
    line = 1
    prev_sig = ""
    last_word = ""

    def _consume_template(start_idx: int, start_line: int) -> tuple[int, int]:
        cur = start_idx + 1
        cur_line = start_line
        buf: list[str] = []
        while cur < n:
            c = source[cur]
            nxt_c = source[cur + 1] if cur + 1 < n else ""
            if c == "\\":
                if cur + 1 < n and source[cur + 1] == "\n":
                    out_chars.append("\n")
                    cur_line += 1
                cur += 2
                continue
            if c == "`":
                templates.append((start_line, "".join(buf)))
                out_chars.append("`TMPL`")
                return cur + 1, cur_line
            if c == "$" and nxt_c == "{":
                buf.append("${")
                cur += 2
                depth = 1
                while cur < n and depth > 0:
                    ic = source[cur]
                    if ic == "\n":
                        out_chars.append("\n")
                        cur_line += 1
                    elif ic == "{":
                        depth += 1
                    elif ic == "}":
                        depth -= 1
                    elif ic == "`":
                        cur, cur_line = _consume_template(cur, cur_line)
                        buf.append("TMPL")
                        continue
                    buf.append(ic)
                    cur += 1
                continue
            if c == "\n":
                out_chars.append("\n")
                cur_line += 1
            buf.append(c)
            cur += 1
        templates.append((start_line, "".join(buf)))
        out_chars.append("`TMPL`")
        return cur, cur_line

    while i < n:
        ch = source[i]
        nxt = source[i + 1] if i + 1 < n else ""

        if ch == "\n":
            out_chars.append("\n")
            line += 1
            i += 1
            continue

        # Line comment //
        if ch == "/" and nxt == "/":
            i += 2
            while i < n and source[i] != "\n":
                i += 1
            continue

        # Block comment /* ... */
        if ch == "/" and nxt == "*":
            i += 2
            while i < n:
                if source[i] == "\n":
                    out_chars.append("\n")
                    line += 1
                elif source[i] == "*" and i + 1 < n and source[i + 1] == "/":
                    i += 2
                    break
                i += 1
            continue

        # Regex literal /pattern/flags (avoid confusion with division '/' or comment '//')
        if ch == "/" and nxt not in {"/", "*", "="} and (
            prev_sig in _REGEX_PREFIX_TOKENS or last_word in {"return", "throw", "case", "in", "of", "typeof"}
        ):
            in_class = False
            i += 1
            while i < n and source[i] != "\n":
                rc = source[i]
                if rc == "\\":
                    i += 2
                    continue
                if rc == "[":
                    in_class = True
                elif rc == "]":
                    in_class = False
                elif rc == "/" and not in_class:
                    i += 1
                    while i < n and source[i].isalpha():
                        i += 1
                    break
                i += 1
            out_chars.append("/REGEX/")
            prev_sig = ")"
            last_word = ""
            continue

        # Quoted strings '...' or "..."
        if ch in {"'", '"'}:
            quote = ch
            buf_chars: list[str] = []
            i += 1
            while i < n:
                c = source[i]
                if c == "\\":
                    i += 2
                    continue
                if c == quote:
                    i += 1
                    break
                if c == "\n":
                    out_chars.append("\n")
                    line += 1
                buf_chars.append(c)
                i += 1
            literal_txt = "".join(buf_chars)
            if literal_txt.startswith("//"):
                out_chars.append(f"{quote}//XPATH_LITERAL{quote}")
            else:
                out_chars.append(f"{quote}STR{quote}")
            prev_sig = quote
            last_word = ""
            continue

        # Template literal `...` (supports nested `${...}`)
        if ch == "`":
            i, line = _consume_template(i, line)
            prev_sig = "`"
            last_word = ""
            continue

        out_chars.append(ch)
        if ch.isalnum() or ch == "_" or ch == "$":
            last_word += ch
            prev_sig = ch
        elif not ch.isspace():
            prev_sig = ch
            last_word = ""
        i += 1

    return "".join(out_chars), templates


def _line_for_pos(text: str, pos: int, line_offset: int = 1) -> int:
    return line_offset + text.count("\n", 0, pos)


def _analyze_js_ts_source(
    source: str,
    file_path: str,
    is_test: bool,
    *,
    line_offset: int = 1,
) -> list[dict[str, Any]]:
    """Lexical JS/TS/Playwright analyzer handling comments, multi-line calls, XSS, eval, SQL templates, and routes."""
    code_only, templates = _strip_js_ts_comments_and_strings(source)
    findings: list[dict[str, Any]] = []
    seen: set[tuple[str, int]] = set()

    if is_test:
        for pat, rule, sev, msg in (
            (
                re.compile(r"\bwaitForTimeout\s*\(", re.DOTALL),
                "fixed_sleep",
                "HIGH",
                "Avoid fixed waitForTimeout/sleep calls; wait on explicit UI state or network responses.",
            ),
            (
                re.compile(r"\b(?:test|it|describe)\s*\.\s*only\s*\(", re.DOTALL),
                "focused_test",
                "HIGH",
                "Remove .only() before committing so CI runs the full suite.",
            ),
        ):
            for m in pat.finditer(code_only):
                ln = _line_for_pos(code_only, m.start(), line_offset)
                if (rule, ln) not in seen:
                    seen.add((rule, ln))
                    findings.append(
                        {
                            "source": "ts_lexer",
                            "rule": rule,
                            "file": file_path,
                            "line": ln,
                            "severity": sev,
                            "enforcement": "blocking",
                            "confidence": "ast",
                            "risk_tags": ["flake_risk"],
                            "message": msg,
                        }
                    )

        # Preserve ticket checks for .skip calls on original lines excluding comments
        for idx, raw_line in enumerate(source.splitlines()):
            ln = line_offset + idx
            stripped = raw_line.strip()
            if stripped.startswith(("//", "/*", "*")):
                continue
            if _SKIP_RE.search(raw_line) and not _TICKET_REF_RE.search(raw_line) and ("untracked_skip", ln) not in seen:
                seen.add(("untracked_skip", ln))
                findings.append(
                    {
                        "source": "ts_lexer",
                        "rule": "untracked_skip",
                        "file": file_path,
                        "line": ln,
                        "severity": "HIGH",
                        "enforcement": "blocking",
                        "confidence": "ast",
                        "risk_tags": ["flake_risk"],
                        "message": "Skipped test lacks a linked ticket/issue reference (e.g., JIRA-123 or #42).",
                    }
                )
            if re.search(r"""(?:locator|xpath)\s*\(\s*['"]//""", raw_line) and ("brittle_xpath", ln) not in seen:
                seen.add(("brittle_xpath", ln))
                findings.append(
                    {
                        "source": "ts_lexer",
                        "rule": "brittle_xpath",
                        "file": file_path,
                        "line": ln,
                        "severity": "MEDIUM",
                        "enforcement": "advisory",
                        "confidence": "ast",
                        "risk_tags": ["flake_risk"],
                        "message": "Prefer semantic locators (getByRole/getByLabel) over deep XPath selectors.",
                    }
                )
        return findings

    # Application JS/TS code analysis
    for pat, rule, sev, enf, rtag, msg in (
        (
            re.compile(r"\b(?:eval|new\s+Function)\s*\("),
            "code_injection_ts",
            "CRITICAL",
            "blocking",
            "command_execution",
            "Dynamic eval()/Function() detected in JS/TS code.",
        ),
        (
            re.compile(r"(?:dangerouslySetInnerHTML|\.innerHTML\s*=)"),
            "dom_xss_risk_ts",
            "HIGH",
            "blocking",
            "web_security",
            "Unescaped HTML sink (dangerouslySetInnerHTML/innerHTML) detected; verify XSS sanitization tests.",
        ),
        (
            re.compile(r"(?:\b(?:router|app)\s*\.\s*(?:get|post|put|patch|delete)|@(?:Get|Post|Put|Patch|Delete))\s*\("),
            "api_contract_ts",
            "HIGH",
            "advisory",
            "api_contract",
            "JS/TS route handler signature changed; verify auth & negative boundary tests.",
        ),
    ):
        for m in pat.finditer(code_only):
            ln = _line_for_pos(code_only, m.start(), line_offset)
            if (rule, ln) not in seen:
                seen.add((rule, ln))
                findings.append(
                    {
                        "source": "ts_lexer",
                        "rule": rule,
                        "file": file_path,
                        "line": ln,
                        "severity": sev,
                        "enforcement": enf,
                        "confidence": "ast",
                        "risk_tags": [rtag],
                        "message": msg,
                    }
                )

    for t_line_rel, t_body in templates:
        if re.search(r"\b(?:SELECT|INSERT|UPDATE|DELETE)\b", t_body, re.IGNORECASE) and "${" in t_body:
            ln = line_offset + t_line_rel - 1
            if ("sql_injection_ts", ln) not in seen:
                seen.add(("sql_injection_ts", ln))
                findings.append(
                    {
                        "source": "ts_lexer",
                        "rule": "sql_injection_ts",
                        "file": file_path,
                        "line": ln,
                        "severity": "CRITICAL",
                        "enforcement": "blocking",
                        "confidence": "ast",
                        "risk_tags": ["db_security"],
                        "message": "Dynamic SQL template literal interpolation (${...}) in JS/TS code; use parameterized queries.",
                    }
                )

    return findings


def _python_changed_lines_only_docstrings(full_source: str, changed_line_numbers: set[int]) -> bool:
    """Return True if a valid Python file changed ONLY within string/docstring AST nodes on those lines."""
    if not changed_line_numbers:
        return False
    try:
        tree = ast.parse(full_source)
    except SyntaxError:
        return False

    doc_lines: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            start = int(getattr(node, "lineno", 0) or 0)
            end = int(getattr(node, "end_lineno", start) or start)
            doc_lines.update(range(start, end + 1))

    raw_lines = full_source.splitlines()
    for ln in changed_line_numbers:
        if ln in doc_lines:
            continue
        if 1 <= ln <= len(raw_lines):
            stripped = raw_lines[ln - 1].strip()
            if not stripped or stripped.startswith("#"):
                continue
        return False
    return True


def scan_test_antipatterns(content: str, file_path: str = "<input>") -> list[dict[str, Any]]:
    """Scan test source text for deterministic QA anti-patterns (AST/lexer-verified for Python and JS/TS)."""
    findings: list[dict[str, Any]] = []
    if file_path.endswith(".py"):
        ast_tree, ast_ok = _parse_python_ast_lenient(content)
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
            if ast_tree is not None:
                raw_lines = content.splitlines()
                for node in ast.walk(ast_tree):
                    if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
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

    if file_path.endswith(_JS_TS_SUFFIXES):
        lex_items = _analyze_js_ts_source(content, file_path, is_test=True)
        for item in lex_items:
            findings.append(
                {
                    "file": file_path,
                    "line": item["line"],
                    "rule": item["rule"],
                    "message": item["message"],
                    "snippet": f"LEXER:{item['rule']} (line {item['line']})",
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
    extra_rules: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Analyze a unified diff with per-hunk AST + JS/TS lexer + heuristics + community plugin rules."""
    if diff_text is None:
        if not repo_path:
            raise ValueError("Provide either 'diff_text' or 'repo_path'.")
        diff_text = _load_git_diff(Path(repo_path), base_ref)

    plugin_rules = list(extra_rules) if extra_rules is not None else load_custom_qa_rules(repo_path=repo_path)

    files: dict[str, dict[str, Any]] = {}
    current_file: str | None = None
    active_hunk: dict[str, Any] | None = None
    next_line_no = 1

    def _ensure_file(path_key: str) -> None:
        if path_key not in files:
            files[path_key] = {"added_lines": [], "added_line_numbers": [], "hunks": [], "risk_tags": []}

    for line in diff_text.splitlines():
        if line.startswith("diff --git "):
            parts = line.split(" b/", 1)
            current_file = parts[1].strip() if len(parts) == 2 else None
            active_hunk = None
            if current_file:
                _ensure_file(current_file)
            continue
        if line.startswith("+++ b/"):
            current_file = line[6:].strip()
            active_hunk = None
            if current_file:
                _ensure_file(current_file)
            continue
        hm = _HUNK_HEADER_RE.match(line)
        if hm and current_file:
            next_line_no = int(hm.group(1))
            active_hunk = {
                "start_line": next_line_no,
                "lines": [],
                "added_line_numbers": [],
                "ctx_lines": [],
                "ctx_line_numbers": [],
            }
            files[current_file]["hunks"].append(active_hunk)
            continue
        if line.startswith("+") and not line.startswith("+++") and current_file:
            content_line = line[1:]
            files[current_file]["added_lines"].append(content_line)
            files[current_file]["added_line_numbers"].append(next_line_no)
            if active_hunk is None:
                active_hunk = {
                    "start_line": next_line_no,
                    "lines": [],
                    "added_line_numbers": [],
                    "ctx_lines": [],
                    "ctx_line_numbers": [],
                }
                files[current_file]["hunks"].append(active_hunk)
            active_hunk["lines"].append(content_line)
            active_hunk["added_line_numbers"].append(next_line_no)
            active_hunk["ctx_lines"].append(content_line)
            active_hunk["ctx_line_numbers"].append(next_line_no)
            next_line_no += 1
        elif line.startswith(" ") and current_file:
            if active_hunk is not None:
                active_hunk["ctx_lines"].append(line[1:])
                active_hunk["ctx_line_numbers"].append(next_line_no)
            next_line_no += 1

    def _remap_hunk_items(
        raw_items: list[dict[str, Any]],
        line_map: list[int],
        added_set: set[int],
    ) -> list[dict[str, Any]]:
        remapped: list[dict[str, Any]] = []
        for item in raw_items:
            rel = int(item.get("line", 1) or 1)
            idx = max(0, min(rel - 1, len(line_map) - 1)) if line_map else 0
            real_ln = line_map[idx] if line_map else rel
            if added_set and real_ln not in added_set:
                continue
            remapped.append({**item, "line": real_ln})
        return remapped

    high_risk_areas: list[dict[str, Any]] = []
    test_files_changed: list[str] = []
    app_files_changed: list[str] = []
    antipatterns: list[dict[str, Any]] = []
    secret_alerts: list[dict[str, Any]] = []
    blocking_findings: list[dict[str, Any]] = []
    advisory_findings: list[dict[str, Any]] = []

    severity_rank = {"LOW": 1, "MEDIUM": 2, "HIGH": 3, "CRITICAL": 4}
    overall_severity = "LOW"
    repo_dir = Path(repo_path).resolve() if repo_path else None

    for fpath, info in sorted(files.items()):
        is_test = is_test_file(fpath)
        is_doc_ext = fpath.lower().endswith((".md", ".rst", ".txt"))

        is_doc_only_change = is_doc_ext
        if not is_test and not is_doc_ext and fpath.endswith(".py") and repo_dir is not None:
            candidate = repo_dir / fpath
            if candidate.is_file():
                try:
                    full_src = candidate.read_text(encoding="utf-8")
                    if _python_changed_lines_only_docstrings(full_src, set(info["added_line_numbers"])):
                        is_doc_only_change = True
                except OSError:
                    pass

        if is_test:
            test_files_changed.append(fpath)
        elif not is_doc_only_change:
            app_files_changed.append(fpath)

        matched_tags: list[str] = []
        file_severity = "LOW"
        file_confidence = "heuristic"

        hunks = info["hunks"] or [
            {
                "start_line": 1,
                "lines": info["added_lines"],
                "added_line_numbers": info["added_line_numbers"] or list(range(1, len(info["added_lines"]) + 1)),
                "ctx_lines": info["added_lines"],
                "ctx_line_numbers": info["added_line_numbers"] or list(range(1, len(info["added_lines"]) + 1)),
            }
        ]
        added_block = "\n".join(info["added_lines"])
        all_added_line_set = set(info["added_line_numbers"])

        ast_findings: list[dict[str, Any]] = []
        if fpath.endswith(".py") and not is_doc_only_change:
            for hk in hunks:
                hk_added_set = set(hk["added_line_numbers"])
                ctx_text = "\n".join(hk["ctx_lines"])
                ctx_items = _remap_hunk_items(
                    _analyze_python_ast(ctx_text, fpath, is_test=is_test, line_offset=1),
                    hk["ctx_line_numbers"],
                    hk_added_set,
                )
                if ctx_items:
                    ast_findings.extend(ctx_items)
                elif hk["lines"]:
                    add_items = _remap_hunk_items(
                        _analyze_python_ast("\n".join(hk["lines"]), fpath, is_test=is_test, line_offset=1),
                        hk["added_line_numbers"],
                        hk_added_set,
                    )
                    ast_findings.extend(add_items)
            if not ast_findings and added_block and len(hunks) > 1:
                ast_findings.extend(
                    _remap_hunk_items(
                        _analyze_python_ast(added_block, fpath, is_test=is_test, line_offset=1),
                        info["added_line_numbers"],
                        all_added_line_set,
                    )
                )
        elif fpath.endswith(_JS_TS_SUFFIXES):
            for hk in hunks:
                hk_added_set = set(hk["added_line_numbers"])
                ctx_text = "\n".join(hk["ctx_lines"] or hk["lines"])
                line_map = hk["ctx_line_numbers"] if hk["ctx_lines"] else hk["added_line_numbers"]
                ast_findings.extend(
                    _remap_hunk_items(
                        _analyze_js_ts_source(ctx_text, fpath, is_test=is_test, line_offset=1),
                        line_map,
                        hk_added_set,
                    )
                )

        if not is_test and not is_doc_only_change:
            for tag, sev, regex in _RISK_RULES:
                match_target = _AUTHOR_FP_RE.sub("/", fpath) if tag == "auth_rbac" else fpath
                if regex.search(match_target):
                    matched_tags.append(tag)
                    if severity_rank[sev] > severity_rank[file_severity]:
                        file_severity = sev

            for item in ast_findings:
                finding_obj = {
                    "source": item["source"],
                    "rule": item["rule"],
                    "file": fpath,
                    "line": item.get("line", 1),
                    "severity": item["severity"],
                    "enforcement": item["enforcement"],
                    "confidence": "ast",
                    "message": item["message"],
                }
                if item["enforcement"] == "blocking":
                    blocking_findings.append(finding_obj)
                    if severity_rank[item["severity"]] > severity_rank[overall_severity]:
                        overall_severity = item["severity"]
                else:
                    advisory_findings.append(finding_obj)
                file_confidence = "ast"
                for rtag in item.get("risk_tags", []):
                    if rtag not in matched_tags:
                        matched_tags.append(rtag)
                if severity_rank[item["severity"]] > severity_rank[file_severity]:
                    file_severity = item["severity"]

            for prule in plugin_rules:
                matched_line: int | None = None
                if prule["scope"] == "path" and prule["pattern"].search(fpath):
                    matched_line = 1
                elif prule["scope"] == "added_line":
                    for lidx, added_ln in enumerate(info["added_lines"]):
                        if prule["pattern"].search(added_ln):
                            ln_nums = info["added_line_numbers"]
                            matched_line = ln_nums[lidx] if lidx < len(ln_nums) else 1
                            break
                if matched_line is not None:
                    tag = prule["tag"]
                    if tag not in matched_tags:
                        matched_tags.append(tag)
                    if severity_rank[prule["severity"]] > severity_rank[file_severity]:
                        file_severity = prule["severity"]
                    bucket = blocking_findings if prule["enforcement"] == "blocking" else advisory_findings
                    bucket.append(
                        {
                            "source": prule["source"],
                            "rule": prule["id"],
                            "file": fpath,
                            "line": matched_line,
                            "severity": prule["severity"],
                            "enforcement": prule["enforcement"],
                            "confidence": "heuristic",
                            "message": prule["message"],
                        }
                    )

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
                            "line": 1,
                            "severity": file_severity,
                            "enforcement": "advisory",
                            "confidence": "heuristic",
                            "message": f"File path matched risk domain(s): {', '.join(matched_tags)}",
                        }
                    )
                if severity_rank[file_severity] > severity_rank[overall_severity]:
                    overall_severity = file_severity

        if is_test and added_block:
            found_aps: list[dict[str, Any]] = []
            for hk in hunks:
                hk_added_set = set(hk["added_line_numbers"])
                ctx_src = "\n".join(hk["ctx_lines"] or hk["lines"])
                ctx_map = hk["ctx_line_numbers"] if hk["ctx_lines"] else hk["added_line_numbers"]
                aps = _remap_hunk_items(scan_test_antipatterns(ctx_src, file_path=fpath), ctx_map, hk_added_set)
                if not aps and hk["lines"] and hk["ctx_lines"] != hk["lines"]:
                    aps = _remap_hunk_items(
                        scan_test_antipatterns("\n".join(hk["lines"]), file_path=fpath),
                        hk["added_line_numbers"],
                        hk_added_set,
                    )
                found_aps.extend(aps)
            antipatterns.extend(found_aps)
            for ap in found_aps:
                is_blk = ap["rule"] in _BLOCKING_ANTIPATTERNS
                is_structured = str(ap["snippet"]).startswith(("AST:", "LEXER:"))
                target_bucket = blocking_findings if is_blk else advisory_findings
                target_bucket.append(
                    {
                        "source": "ts_lexer" if str(ap["snippet"]).startswith("LEXER:") else ("ast_analyzer" if is_structured else "test_antipattern"),
                        "rule": ap["rule"],
                        "file": fpath,
                        "line": ap["line"],
                        "severity": "HIGH" if is_blk else "MEDIUM",
                        "enforcement": "blocking" if is_blk else "advisory",
                        "confidence": "ast" if is_structured else "heuristic",
                        "message": ap["message"],
                    }
                )

        for idx, line in enumerate(info["added_lines"]):
            ln_nums = info["added_line_numbers"]
            ln_num = ln_nums[idx] if idx < len(ln_nums) else 1
            for secret_kind, pat in _SECRET_PATTERNS:
                if pat.search(line):
                    secret_alerts.append({"file": fpath, "type": secret_kind})
                    blocking_findings.append(
                        {
                            "source": "secret_scan",
                            "rule": f"secret_{secret_kind}",
                            "file": fpath,
                            "line": ln_num,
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
                "line": 1,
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
    extra_rules: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Clean public library alias for analyze_git_diff_risk()."""
    return analyze_git_diff_risk(diff_text=diff_text, repo_path=repo_path, base_ref=base_ref, extra_rules=extra_rules)
