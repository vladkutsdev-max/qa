"""Deterministic boundary and negative test input vectors for QA automation."""

from __future__ import annotations

import re
from typing import Any

_VECTORS: dict[str, list[dict[str, Any]]] = {
    "strings": [
        {"label": "empty", "value": "", "why": "Missing/blank required input handling"},
        {"label": "whitespace-only", "value": "   \t\n  ", "why": "Trim vs required validation"},
        {"label": "leading-trailing-space", "value": "  alice  ", "why": "Canonicalization and duplicate checks"},
        {"label": "long-256", "value": "a" * 256, "why": "Common VARCHAR(255) off-by-one"},
        {"label": "very-long-4096", "value": "x" * 4096, "why": "Payload truncation and UI overflow"},
        {"label": "null-byte", "value": "hello\x00world", "why": "C-string / Postgres UTF-8 null-byte rejection"},
        {"label": "html-special-chars", "value": "<script>alert(1)</script>", "why": "Output escaping / XSS sanitization"},
        {"label": "sql-quote-chars", "value": "O'Reilly; -- % _ \"", "why": "Parameterized query & LIKE wildcard escaping"},
    ],
    "unicode": [
        {"label": "accented-latin", "value": "José García-López", "why": "Diacritic normalization (NFC vs NFD)"},
        {"label": "cjk", "value": "テストユーザー東京", "why": "Multi-byte storage & search indexing"},
        {"label": "rtl-arabic", "value": "اختبار المستخدم", "why": "RTL layout and bidi alignment"},
        {"label": "emoji-zwj", "value": "QA 👨‍👩‍👧‍👦 🚀", "why": "UTF-16 surrogate pairs & grapheme length"},
        {"label": "zero-width-space", "value": "admin\u200buser", "why": "Invisible homoglyph / duplicate bypass"},
    ],
    "dates": [
        {"label": "leap-day", "value": "2024-02-29T23:59:59Z", "why": "Leap year calculation"},
        {"label": "non-leap-feb-29", "value": "2026-02-29", "why": "Invalid calendar date rejection"},
        {"label": "utc-midnight", "value": "2026-03-08T00:00:00Z", "why": "Date-only off-by-one across timezones"},
        {"label": "dst-spring-gap", "value": "2026-03-08T02:30:00-08:00", "why": "Non-existent local DST hour"},
        {"label": "year-boundary", "value": "2026-12-31T23:59:59Z", "why": "ISO week-year vs calendar-year rollover"},
        {"label": "epoch-zero", "value": "1970-01-01T00:00:00Z", "why": "Falsy timestamp 0 bug"},
    ],
    "numbers": [
        {"label": "zero", "value": 0, "why": "Falsy check or divide-by-zero"},
        {"label": "negative-one", "value": -1, "why": "Negative quantity / page / amount"},
        {"label": "float-precision", "value": 0.1 + 0.2, "why": "IEEE-754 rounding vs fixed-point currency"},
        {"label": "currency-tiny", "value": 0.001, "why": "Sub-cent precision rejection/rounding"},
        {"label": "int32-max", "value": 2147483647, "why": "32-bit integer overflow boundary"},
        {"label": "int32-overflow", "value": 2147483648, "why": "32-bit signed integer overflow"},
        {"label": "js-max-safe-int", "value": 9007199254740991, "why": "JSON precision loss in JS clients"},
    ],
    "emails": [
        {"label": "plus-addressing", "value": "qa.user+tag1@example.test", "why": "Valid RFC subaddressing support"},
        {"label": "subdomain", "value": "qa@mail.sub.example.test", "why": "Multi-label domain support"},
        {"label": "missing-tld", "value": "qa@localhost", "why": "Invalid public email rejection"},
        {"label": "missing-at", "value": "qa.example.test", "why": "Basic format validation"},
        {"label": "uppercase", "value": "QA.User@Example.TEST", "why": "Case-insensitive login & uniqueness"},
        {"label": "leading-space", "value": " qa@example.test", "why": "Input trimming before validation"},
    ],
    "urls": [
        {"label": "valid-https-query", "value": "https://example.test/path?a=1&b=two", "why": "Standard HTTPS URL"},
        {"label": "javascript-scheme", "value": "javascript:alert(1)", "why": "Unsafe URI scheme rejection"},
        {"label": "ssrf-loopback", "value": "http://127.0.0.1:8080/admin", "why": "SSRF loopback blocking on webhook inputs"},
        {"label": "ssrf-metadata", "value": "http://169.254.169.254/latest/meta-data/", "why": "Cloud metadata SSRF guard"},
        {"label": "missing-scheme", "value": "example.test/path", "why": "Strict scheme validation"},
    ],
    "files": [
        {"label": "path-traversal", "value": "../../etc/passwd", "why": "Filename sanitization on upload"},
        {"label": "windows-backslash", "value": "..\\..\\boot.ini", "why": "Cross-platform path traversal"},
        {"label": "double-extension", "value": "invoice.pdf.exe", "why": "Extension spoofing check"},
        {"label": "unicode-spaces", "value": "résumé (final) 2026.pdf", "why": "Content-Disposition header quoting"},
        {"label": "dotfile", "value": ".htaccess", "why": "Hidden server config upload rejection"},
    ],
}

VALID_CATEGORIES = tuple(sorted(_VECTORS.keys()))

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,})\b")
_SAFE_DOMAINS = frozenset({"example.com", "example.org", "example.net", "example.test", "invalid", "localhost", "test"})
_PHONE_RE = re.compile(r"\b(?:\+1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}\b")
_SSN_RE = re.compile(r"\b(\d{3})-(\d{2})-(\d{4})\b")
_CARD_RE = re.compile(r"\b(?:\d[ -]*?){13,16}\b")
_SAFE_CARD_PREFIXES = ("424242", "400000", "411111", "555555", "378282", "371449")


def _luhn_valid(digits: str) -> bool:
    total = 0
    for idx, ch in enumerate(reversed(digits)):
        n = int(ch)
        if idx % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return len(digits) >= 13 and total % 10 == 0


def _walk_strings(node: Any, path: str = "$") -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    if isinstance(node, str):
        found.append((path, node))
    elif isinstance(node, dict):
        for k, v in node.items():
            found.extend(_walk_strings(v, f"{path}.{k}"))
    elif isinstance(node, list):
        for idx, item in enumerate(node):
            found.extend(_walk_strings(item, f"{path}[{idx}]"))
    return found


def audit_synthetic_payload(payload: Any) -> dict[str, Any]:
    """Verify fixture payloads contain zero real-looking emails, phones, SSNs, or live PANs."""
    violations: list[dict[str, str]] = []
    for loc, text in _walk_strings(payload):
        for m in _EMAIL_RE.finditer(text):
            domain = m.group(1).lower()
            if domain not in _SAFE_DOMAINS and not any(domain.endswith(f".{d}") for d in _SAFE_DOMAINS):
                violations.append({"path": loc, "rule": "non_synthetic_email", "detail": f"Domain '{domain}' is not RFC-reserved"})
        for m in _PHONE_RE.finditer(text):
            digits = re.sub(r"\D", "", m.group(0))[-10:]
            if (digits[3:7] < "5550" or digits[3:7] > "5559") and not digits.startswith(("000", "555")):
                violations.append({"path": loc, "rule": "non_reserved_phone", "detail": "Use 555-0100..555-0199 reserved range"})
        for m in _SSN_RE.finditer(text):
            area = m.group(1)
            if area not in {"000", "666"} and not area.startswith("9"):
                violations.append({"path": loc, "rule": "real_looking_ssn", "detail": "Use 000/666/9xx reserved SSN prefixes"})
        for m in _CARD_RE.finditer(text):
            digits = re.sub(r"\D", "", m.group(0))
            if 13 <= len(digits) <= 16 and not digits.startswith(_SAFE_CARD_PREFIXES) and _luhn_valid(digits):
                violations.append({"path": loc, "rule": "luhn_valid_non_test_card", "detail": "Use known test card prefix (e.g., 424242)"})

    return {"clean": len(violations) == 0, "violations_count": len(violations), "violations": violations}


def generate_edge_cases(category: str = "all") -> dict[str, Any]:
    """Return deterministic edge-case test vectors for a category or all categories."""
    cat = (category or "all").strip().lower()
    if cat == "all":
        return {"category": "all", "vectors": _VECTORS}
    if cat not in _VECTORS:
        raise ValueError(f"Unknown category '{category}'. Valid options: all, {', '.join(VALID_CATEGORIES)}.")
    return {"category": cat, "vectors": {cat: _VECTORS[cat]}}
