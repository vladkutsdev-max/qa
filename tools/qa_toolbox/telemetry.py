"""OpenTelemetry trace-context propagation, span capture, and failure-to-trace correlation."""

from __future__ import annotations

import json
import re
import secrets
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

try:
    from opentelemetry import trace as _otel_trace

    HAS_OTEL = True
except ImportError:  # pragma: no cover - stdlib fallback tested in CI
    _otel_trace = None  # type: ignore[assignment]
    HAS_OTEL = False

_TRACEPARENT_RE = re.compile(r"\b00-([0-9a-fA-F]{32})-([0-9a-fA-F]{16})-([0-9a-fA-F]{2})\b")
_TRACE_ID_TEXT_RE = re.compile(
    r"(?:traceparent[=:\s]+00-([0-9a-fA-F]{32})-[0-9a-fA-F]{16}-[0-9a-fA-F]{2}"
    r"|trace_id[=:\s\"']+([0-9a-fA-F]{16,32}))",
    re.IGNORECASE,
)


def get_telemetry_backend() -> str:
    """Return active trace backend ('opentelemetry-api' or 'w3c-tracecontext-stdlib')."""
    return "opentelemetry-api" if HAS_OTEL else "w3c-tracecontext-stdlib"


def new_trace_context() -> dict[str, str]:
    """Generate a valid W3C TraceContext traceparent tuple (trace_id, span_id, traceparent)."""
    trace_id = secrets.token_hex(16)
    span_id = secrets.token_hex(8)
    return {
        "trace_id": trace_id,
        "span_id": span_id,
        "traceparent": f"00-{trace_id}-{span_id}-01",
    }


def parse_traceparent(header_value: str) -> dict[str, str] | None:
    """Parse a W3C traceparent header ('00-<32hex>-<16hex>-<2hex>')."""
    if not header_value:
        return None
    m = _TRACEPARENT_RE.search(header_value.strip())
    if not m:
        return None
    trace_id, span_id, flags = m.group(1).lower(), m.group(2).lower(), m.group(3).lower()
    if trace_id == "0" * 32 or span_id == "0" * 16:
        return None
    return {
        "trace_id": trace_id,
        "span_id": span_id,
        "flags": flags,
        "traceparent": f"00-{trace_id}-{span_id}-{flags}",
    }


def extract_trace_ids_from_text(text: str) -> list[str]:
    """Extract unique W3C trace_ids / explicit trace_id tokens from logs or test error text."""
    if not text:
        return []
    found: list[str] = []
    for m in _TRACE_ID_TEXT_RE.finditer(text):
        tid = (m.group(1) or m.group(2) or "").lower()
        if tid and tid not in found:
            found.append(tid)
    return found


def extract_har_traces(har_data: dict[str, Any]) -> list[dict[str, Any]]:
    """Extract correlated request metadata and W3C trace IDs from HAR entries (sanitized-safe)."""
    entries = (har_data.get("log") or {}).get("entries") or []
    traces: list[dict[str, Any]] = []
    for entry in entries:
        req = entry.get("request") or {}
        resp = entry.get("response") or {}
        url = str(req.get("url", "")).split("?", 1)[0]
        method = str(req.get("method", ""))
        status = int(resp.get("status", 0) or 0)
        duration_ms = float(entry.get("time", 0.0) or 0.0)

        trace_id = ""
        span_id = ""
        request_id = ""
        for container in (req.get("headers") or [], resp.get("headers") or []):
            for hdr in container:
                if not isinstance(hdr, dict):
                    continue
                hname = str(hdr.get("name", "")).lower()
                hval = str(hdr.get("value", ""))
                if hname == "traceparent":
                    parsed = parse_traceparent(hval)
                    if parsed:
                        trace_id = parsed["trace_id"]
                        span_id = parsed["span_id"]
                elif hname in {"x-trace-id", "x-b3-traceid"} and not trace_id:
                    trace_id = hval.strip().lower()[:32]
                elif hname == "x-request-id" and not request_id:
                    request_id = hval.strip()[:64]

        if trace_id or request_id:
            traces.append(
                {
                    "trace_id": trace_id,
                    "span_id": span_id,
                    "request_id": request_id,
                    "method": method,
                    "url": url[:200],
                    "status": status,
                    "duration_ms": round(duration_ms, 2),
                }
            )
    return traces


def correlate_failures_with_traces(
    failure_records: list[dict[str, Any]],
    har_traces: list[dict[str, Any]] | None = None,
    otel_spans: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Match failing tests against HAR traceparent headers and recorded OTLP/JSONL spans."""
    har_by_trace: dict[str, list[dict[str, Any]]] = {}
    for item in har_traces or []:
        tid = item.get("trace_id") or ""
        if tid:
            har_by_trace.setdefault(tid, []).append(item)

    span_by_trace: dict[str, list[dict[str, Any]]] = {}
    for sp in otel_spans or []:
        tid = str(sp.get("trace_id") or "").lower()
        if tid:
            span_by_trace.setdefault(tid, []).append(sp)

    correlated: list[dict[str, Any]] = []
    all_trace_ids: list[str] = []
    for rec in failure_records:
        if rec.get("status") != "failed":
            continue
        tids = list(rec.get("trace_ids") or [])
        if not tids and rec.get("error"):
            tids = extract_trace_ids_from_text(str(rec["error"]))
        if not tids:
            continue
        for tid in tids:
            if tid not in all_trace_ids:
                all_trace_ids.append(tid)
            correlated.append(
                {
                    "test_name": rec.get("name", ""),
                    "trace_id": tid,
                    "http_requests": har_by_trace.get(tid, []),
                    "backend_spans": span_by_trace.get(tid, []),
                }
            )

    return {
        "backend": get_telemetry_backend(),
        "trace_ids": all_trace_ids,
        "correlated_failures": correlated,
    }


@contextmanager
def qa_span(
    name: str,
    *,
    attributes: dict[str, Any] | None = None,
    trace_log_path: str | Path | None = None,
    trace_id: str | None = None,
) -> Iterator[dict[str, Any]]:
    """Context manager creating a W3C/OTel span and optionally persisting OTLP-style JSONL telemetry."""
    ctx = new_trace_context()
    if trace_id and re.fullmatch(r"[0-9a-fA-F]{32}", trace_id):
        ctx["trace_id"] = trace_id.lower()
        ctx["traceparent"] = f"00-{ctx['trace_id']}-{ctx['span_id']}-01"

    safe_attrs = {
        k: v
        for k, v in (attributes or {}).items()
        if not any(s in k.lower() for s in ("token", "secret", "password", "cookie", "auth"))
    }
    span_record: dict[str, Any] = {
        "name": name,
        "trace_id": ctx["trace_id"],
        "span_id": ctx["span_id"],
        "traceparent": ctx["traceparent"],
        "backend": get_telemetry_backend(),
        "attributes": safe_attrs,
        "status": "OK",
        "start_time_ns": time.time_ns(),
    }

    otel_cm = None
    if HAS_OTEL and _otel_trace is not None:
        tracer = _otel_trace.get_tracer("qa_toolbox")
        otel_cm = tracer.start_as_current_span(name)
        otel_span = otel_cm.__enter__()
        for ak, av in safe_attrs.items():
            if isinstance(av, str | bool | int | float):
                otel_span.set_attribute(ak, av)

    t0 = time.perf_counter()
    try:
        yield span_record
    except Exception as exc:
        span_record["status"] = "ERROR"
        span_record["error_type"] = type(exc).__name__
        raise
    finally:
        span_record["end_time_ns"] = time.time_ns()
        span_record["duration_ms"] = round((time.perf_counter() - t0) * 1000.0, 3)
        if otel_cm is not None:
            otel_cm.__exit__(None, None, None)
        if trace_log_path is not None:
            out = Path(trace_log_path)
            out.parent.mkdir(parents=True, exist_ok=True)
            with out.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(span_record) + "\n")
