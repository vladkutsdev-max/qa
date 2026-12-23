"""Deterministic boundary and negative test input vectors for QA automation."""

from __future__ import annotations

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


def generate_edge_cases(category: str = "all") -> dict[str, Any]:
    """Return deterministic edge-case test vectors for a category or all categories."""
    cat = (category or "all").strip().lower()
    if cat == "all":
        return {"category": "all", "vectors": _VECTORS}
    if cat not in _VECTORS:
        raise ValueError(f"Unknown category '{category}'. Valid options: all, {', '.join(VALID_CATEGORIES)}.")
    return {"category": cat, "vectors": {cat: _VECTORS[cat]}}
