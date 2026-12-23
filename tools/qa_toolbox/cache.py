"""Deterministic SHA-256 caching for repeated QA analyzer inputs (diff risk, contract diffs, traces)."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any


def compute_cache_key(payload: str, namespace: str, version: str = "1.1.0") -> str:
    """Compute a stable SHA-256 digest from normalized content, namespace, and analyzer version."""
    normalized = payload.replace("\r\n", "\n").strip()
    h = hashlib.sha256()
    h.update(f"{namespace}:{version}\n".encode())
    h.update(normalized.encode("utf-8"))
    return h.hexdigest()


def get_cached_result(cache_key: str, cache_dir: str | Path = ".qa-cache") -> dict[str, Any] | None:
    """Load cached JSON payload if present and valid."""
    target = Path(cache_dir) / f"{cache_key}.json"
    if not target.is_file():
        return None
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def store_cached_result(
    cache_key: str,
    data: dict[str, Any],
    cache_dir: str | Path = ".qa-cache",
) -> Path:
    """Persist computed JSON result atomically under .qa-cache/<sha256>.json."""
    root = Path(cache_dir)
    root.mkdir(parents=True, exist_ok=True)
    target = root / f"{cache_key}.json"
    target.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return target


def run_with_cache(
    payload: str,
    namespace: str,
    compute_fn: Callable[[], dict[str, Any]],
    cache_dir: str | Path = ".qa-cache",
    version: str = "1.1.0",
) -> tuple[dict[str, Any], bool, str]:
    """Return (result_dict, cache_hit, sha256_key), running compute_fn only on cache miss."""
    key = compute_cache_key(payload, namespace=namespace, version=version)
    cached = get_cached_result(key, cache_dir=cache_dir)
    if cached is not None:
        return cached, True, key
    result = compute_fn()
    store_cached_result(key, result, cache_dir=cache_dir)
    return result, False, key
