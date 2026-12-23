"""HAR capture sanitization and diagnostic inspection utilities."""

from __future__ import annotations

import copy
import json
import re
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

REDACTED = "[REDACTED]"
REDACTED_JWT = "[REDACTED_JWT]"

SENSITIVE_HEADERS = frozenset(
    {
        "authorization",
        "proxy-authorization",
        "cookie",
        "set-cookie",
        "x-api-key",
        "x-auth-token",
        "x-csrf-token",
        "x-xsrf-token",
        "x-access-token",
        "x-refresh-token",
    }
)

SENSITIVE_KEYS = frozenset(
    {
        "password",
        "passwd",
        "pwd",
        "secret",
        "client_secret",
        "token",
        "access_token",
        "refresh_token",
        "id_token",
        "api_key",
        "apikey",
        "auth",
        "authorization",
        "private_key",
        "session_id",
        "sessionid",
        "ssn",
        "cvv",
        "cvc",
        "card_number",
        "credit_card",
        "pin",
    }
)

_BEARER_RE = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9\-._~+/]+=*")
_JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]{6,}\b")


def _redact_inline_tokens(value: str, stats: dict[str, int]) -> str:
    updated = value
    updated, bearer_count = _BEARER_RE.subn(f"Bearer {REDACTED}", updated)
    updated, jwt_count = _JWT_RE.subn(REDACTED_JWT, updated)
    stats["tokens_redacted"] += bearer_count + jwt_count
    return updated


def _redact_json_value(
    node: Any,
    sensitive_keys: frozenset[str],
    stats: dict[str, int],
) -> Any:
    if isinstance(node, dict):
        result: dict[str, Any] = {}
        for key, val in node.items():
            if str(key).lower() in sensitive_keys:
                if val not in (None, "", REDACTED):
                    stats["body_fields_redacted"] += 1
                result[key] = REDACTED if val is not None else None
            else:
                result[key] = _redact_json_value(val, sensitive_keys, stats)
        return result
    if isinstance(node, list):
        return [_redact_json_value(item, sensitive_keys, stats) for item in node]
    if isinstance(node, str):
        return _redact_inline_tokens(node, stats)
    return node


def _sanitize_url(url: str, sensitive_keys: frozenset[str], stats: dict[str, int]) -> str:
    if not url:
        return url
    parts = urlsplit(url)
    if parts.query:
        pairs = parse_qsl(parts.query, keep_blank_values=True)
        new_pairs: list[tuple[str, str]] = []
        for k, v in pairs:
            if k.lower() in sensitive_keys:
                new_pairs.append((k, REDACTED))
            else:
                new_pairs.append((k, _redact_inline_tokens(v, stats)))
        new_query = urlencode(new_pairs)
    else:
        new_query = ""
    sanitized = urlunsplit((parts.scheme, parts.netloc, parts.path, new_query, parts.fragment))
    return _redact_inline_tokens(sanitized, stats)


def sanitize_har(
    har_data: dict[str, Any],
    extra_sensitive_keys: list[str] | None = None,
) -> tuple[dict[str, Any], dict[str, int]]:
    """Return a deep-copied sanitized HAR dictionary and redaction statistics."""
    if not isinstance(har_data, dict) or "log" not in har_data:
        raise ValueError("Invalid HAR structure: missing top-level 'log' object.")

    sensitive_keys = set(SENSITIVE_KEYS)
    if extra_sensitive_keys:
        sensitive_keys.update(k.strip().lower() for k in extra_sensitive_keys if k.strip())
    frozen_keys = frozenset(sensitive_keys)

    stats = {
        "entries_processed": 0,
        "headers_redacted": 0,
        "cookies_redacted": 0,
        "query_params_redacted": 0,
        "body_fields_redacted": 0,
        "tokens_redacted": 0,
    }

    cleaned = copy.deepcopy(har_data)
    entries = cleaned.get("log", {}).get("entries", [])
    if not isinstance(entries, list):
        raise ValueError("Invalid HAR structure: 'log.entries' must be a list.")

    for entry in entries:
        if not isinstance(entry, dict):
            continue
        stats["entries_processed"] += 1

        request = entry.get("request")
        if isinstance(request, dict):
            if isinstance(request.get("url"), str):
                request["url"] = _sanitize_url(request["url"], frozen_keys, stats)

            for header in request.get("headers") or []:
                if isinstance(header, dict):
                    name = str(header.get("name", "")).lower()
                    if name in SENSITIVE_HEADERS:
                        header["value"] = REDACTED
                        stats["headers_redacted"] += 1
                    elif isinstance(header.get("value"), str):
                        header["value"] = _redact_inline_tokens(header["value"], stats)

            for cookie in request.get("cookies") or []:
                if isinstance(cookie, dict) and "value" in cookie:
                    cookie["value"] = REDACTED
                    stats["cookies_redacted"] += 1

            for qp in request.get("queryString") or []:
                if isinstance(qp, dict):
                    name = str(qp.get("name", "")).lower()
                    if name in frozen_keys:
                        qp["value"] = REDACTED
                        stats["query_params_redacted"] += 1
                    elif isinstance(qp.get("value"), str):
                        qp["value"] = _redact_inline_tokens(qp["value"], stats)

            post_data = request.get("postData")
            if isinstance(post_data, dict):
                for param in post_data.get("params") or []:
                    if isinstance(param, dict):
                        name = str(param.get("name", "")).lower()
                        if name in frozen_keys:
                            param["value"] = REDACTED
                            stats["body_fields_redacted"] += 1
                        elif isinstance(param.get("value"), str):
                            param["value"] = _redact_inline_tokens(param["value"], stats)

                text = post_data.get("text")
                if isinstance(text, str) and text.strip():
                    try:
                        parsed = json.loads(text)
                        redacted_json = _redact_json_value(parsed, frozen_keys, stats)
                        post_data["text"] = json.dumps(redacted_json)
                    except json.JSONDecodeError:
                        post_data["text"] = _redact_inline_tokens(text, stats)

        response = entry.get("response")
        if isinstance(response, dict):
            for header in response.get("headers") or []:
                if isinstance(header, dict):
                    name = str(header.get("name", "")).lower()
                    if name in SENSITIVE_HEADERS:
                        header["value"] = REDACTED
                        stats["headers_redacted"] += 1
                    elif isinstance(header.get("value"), str):
                        header["value"] = _redact_inline_tokens(header["value"], stats)

            for cookie in response.get("cookies") or []:
                if isinstance(cookie, dict) and "value" in cookie:
                    cookie["value"] = REDACTED
                    stats["cookies_redacted"] += 1

            content = response.get("content")
            if isinstance(content, dict) and isinstance(content.get("text"), str) and content["text"].strip():
                text = content["text"]
                try:
                    parsed = json.loads(text)
                    redacted_json = _redact_json_value(parsed, frozen_keys, stats)
                    content["text"] = json.dumps(redacted_json)
                except json.JSONDecodeError:
                    content["text"] = _redact_inline_tokens(text, stats)

    return cleaned, stats


def _find_sensitive_json_keys(node: Any, path: str = "") -> list[str]:
    hits: list[str] = []
    if isinstance(node, dict):
        for k, v in node.items():
            key_lower = str(k).lower()
            next_path = f"{path}.{k}" if path else str(k)
            if key_lower in {"password", "passwd", "secret", "client_secret", "private_key", "ssn", "cvv"}:
                if v not in (None, "", REDACTED, REDACTED_JWT):
                    hits.append(next_path)
            else:
                hits.extend(_find_sensitive_json_keys(v, next_path))
    elif isinstance(node, list):
        for idx, item in enumerate(node):
            hits.extend(_find_sensitive_json_keys(item, f"{path}[{idx}]"))
    return hits


def inspect_har(har_data: dict[str, Any], slow_ms: float = 1000.0) -> dict[str, Any]:
    """Analyze a HAR capture for 4xx/5xx errors, slow calls, mixed content, and secret leaks."""
    if not isinstance(har_data, dict) or "log" not in har_data:
        raise ValueError("Invalid HAR structure: missing top-level 'log' object.")

    entries = har_data.get("log", {}).get("entries", [])
    if not isinstance(entries, list):
        raise ValueError("Invalid HAR structure: 'log.entries' must be a list.")

    has_https_page = False
    for entry in entries:
        if isinstance(entry, dict):
            url = str((entry.get("request") or {}).get("url", ""))
            if url.startswith("https://"):
                has_https_page = True
                break

    http_errors: list[dict[str, Any]] = []
    slow_requests: list[dict[str, Any]] = []
    mixed_content: list[dict[str, Any]] = []
    potential_leaks: list[dict[str, Any]] = []

    dummy_stats = {"tokens_redacted": 0, "body_fields_redacted": 0}

    for idx, entry in enumerate(entries):
        if not isinstance(entry, dict):
            continue
        req = entry.get("request") or {}
        resp = entry.get("response") or {}
        method = str(req.get("method", "GET"))
        raw_url = str(req.get("url", ""))
        safe_url = _sanitize_url(raw_url, SENSITIVE_KEYS, dummy_stats)
        status = int(resp.get("status", 0) or 0)
        status_text = str(resp.get("statusText", ""))
        time_ms = float(entry.get("time", 0.0) or 0.0)

        if status >= 400:
            http_errors.append(
                {
                    "index": idx,
                    "method": method,
                    "url": safe_url,
                    "status": status,
                    "status_text": status_text,
                    "time_ms": round(time_ms, 2),
                }
            )

        if time_ms >= slow_ms:
            slow_requests.append(
                {
                    "index": idx,
                    "method": method,
                    "url": safe_url,
                    "status": status,
                    "time_ms": round(time_ms, 2),
                }
            )

        if has_https_page and raw_url.startswith("http://"):
            host = urlsplit(raw_url).hostname or ""
            if host not in {"localhost", "127.0.0.1", "::1"}:
                mixed_content.append({"index": idx, "method": method, "url": safe_url})

        # Check URL query params for sensitive tokens or JWTs
        parsed = urlsplit(raw_url)
        for qk, qv in parse_qsl(parsed.query):
            if (qk.lower() in SENSITIVE_KEYS and qv != REDACTED) or _JWT_RE.search(qv):
                potential_leaks.append(
                    {
                        "index": idx,
                        "location": f"request.query.{qk}",
                        "url": safe_url,
                        "reason": "Sensitive parameter or JWT transmitted in URL query string",
                    }
                )

        # Check response content for unmasked JWTs or sensitive fields
        content_text = str((resp.get("content") or {}).get("text", "") or "")
        if content_text:
            if _JWT_RE.search(content_text) or _BEARER_RE.search(content_text):
                potential_leaks.append(
                    {
                        "index": idx,
                        "location": "response.body",
                        "url": safe_url,
                        "reason": "Unmasked JWT or Bearer token found in response body",
                    }
                )
            try:
                body_json = json.loads(content_text)
                for hit in _find_sensitive_json_keys(body_json):
                    potential_leaks.append(
                        {
                            "index": idx,
                            "location": f"response.body.{hit}",
                            "url": safe_url,
                            "reason": f"Sensitive key '{hit}' present in response JSON",
                        }
                    )
            except json.JSONDecodeError:
                pass

    slow_requests.sort(key=lambda item: item["time_ms"], reverse=True)

    return {
        "total_entries": len(entries),
        "slow_threshold_ms": slow_ms,
        "http_errors": http_errors,
        "slow_requests": slow_requests,
        "mixed_content": mixed_content,
        "potential_leaks": potential_leaks,
    }
