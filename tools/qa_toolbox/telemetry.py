"""OpenTelemetry-compatible tracing and SQLite requirement-to-test traceability."""

from __future__ import annotations

import json
import os
import secrets
import sqlite3
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from .schemas import TraceabilityRecord

try:
    from opentelemetry import trace as otel_trace
except ImportError:  # pragma: no cover - optional fallback if opentelemetry-api isn't installed
    otel_trace = None  # type: ignore[assignment]

_TRACEABILITY_SCHEMA = """
CREATE TABLE IF NOT EXISTS traceability_links (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trace_id TEXT NOT NULL,
    requirement_id TEXT NOT NULL,
    risk_domain TEXT NOT NULL DEFAULT 'general',
    skill_used TEXT NOT NULL DEFAULT '',
    agent_cli TEXT NOT NULL DEFAULT '',
    artifact_path TEXT NOT NULL DEFAULT '',
    test_ids_json TEXT NOT NULL DEFAULT '[]',
    execution_status TEXT NOT NULL DEFAULT 'planned',
    defect_ids_json TEXT NOT NULL DEFAULT '[]',
    timestamp_utc TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_trace_req ON traceability_links(requirement_id);
CREATE INDEX IF NOT EXISTS idx_trace_id ON traceability_links(trace_id);
"""


def _new_trace_id() -> str:
    return secrets.token_hex(16)


def _new_span_id() -> str:
    return secrets.token_hex(8)


def _export_otlp_http(span_payload: dict[str, Any]) -> None:
    endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "").strip()
    if not endpoint:
        return
    url = endpoint.rstrip("/")
    if not url.endswith("/v1/traces"):
        url = f"{url}/v1/traces"

    otlp_body = {
        "resourceSpans": [
            {
                "resource": {
                    "attributes": [
                        {"key": "service.name", "value": {"stringValue": "qa-toolkit"}},
                    ]
                },
                "scopeSpans": [
                    {
                        "scope": {"name": "qa_toolbox.telemetry", "version": "0.2.0"},
                        "spans": [
                            {
                                "traceId": span_payload["trace_id"],
                                "spanId": span_payload["span_id"],
                                "parentSpanId": span_payload.get("parent_span_id") or "",
                                "name": span_payload["name"],
                                "kind": 1,
                                "startTimeUnixNano": str(span_payload["start_time_unix_nano"]),
                                "endTimeUnixNano": str(span_payload["end_time_unix_nano"]),
                                "attributes": [
                                    {"key": k, "value": {"stringValue": str(v)}}
                                    for k, v in (span_payload.get("attributes") or {}).items()
                                ],
                                "status": {
                                    "code": 2 if span_payload.get("status") == "ERROR" else 1,
                                },
                            }
                        ],
                    }
                ],
            }
        ]
    }

    req = urllib.request.Request(
        url,
        data=json.dumps(otlp_body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=2.0):
            pass
    except (urllib.error.URLError, TimeoutError, ValueError):
        # Telemetry must never crash QA workflows if collector is unreachable
        pass


@contextmanager
def start_qa_span(
    span_name: str,
    *,
    attributes: dict[str, Any] | None = None,
    telemetry_dir: str | Path | None = None,
    trace_id: str | None = None,
    parent_span_id: str | None = None,
) -> Iterator[dict[str, Any]]:
    """Record an OpenTelemetry-formatted span to local JSONL and optional OTLP endpoint."""
    tid = trace_id or os.getenv("QA_TRACE_ID", "").strip() or _new_trace_id()
    sid = _new_span_id()
    start_ns = time.time_ns()
    attrs = dict(attributes or {})
    span_info: dict[str, Any] = {
        "trace_id": tid,
        "span_id": sid,
        "parent_span_id": parent_span_id or "",
        "name": span_name,
        "attributes": attrs,
        "status": "OK",
        "error": "",
    }

    otel_cm = None
    if otel_trace is not None:
        tracer = otel_trace.get_tracer("qa_toolbox.telemetry", "0.2.0")
        otel_cm = tracer.start_as_current_span(span_name)

    try:
        if otel_cm is not None:
            with otel_cm as active_span:
                for k, v in attrs.items():
                    active_span.set_attribute(k, str(v))
                yield span_info
        else:
            yield span_info
    except Exception as exc:
        span_info["status"] = "ERROR"
        span_info["error"] = str(exc)
        raise
    finally:
        end_ns = time.time_ns()
        span_info["start_time_unix_nano"] = start_ns
        span_info["end_time_unix_nano"] = end_ns
        span_info["duration_ms"] = round((end_ns - start_ns) / 1_000_000.0, 3)

        target_dir = (
            Path(telemetry_dir)
            if telemetry_dir is not None
            else Path(os.getenv("QA_TELEMETRY_DIR", ".agents/telemetry"))
        )
        try:
            target_dir.mkdir(parents=True, exist_ok=True)
            log_file = target_dir / "traces.jsonl"
            with log_file.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(span_info, separators=(",", ":")) + "\n")
        except OSError:
            pass

        _export_otlp_http(span_info)


def _connect_trace_db(db_path: str | Path) -> sqlite3.Connection:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.executescript(_TRACEABILITY_SCHEMA)
    return conn


def record_traceability(
    record: TraceabilityRecord | dict[str, Any],
    *,
    db_path: str | Path = ".agents/traceability.db",
    telemetry_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Validate a TraceabilityRecord with Pydantic, store it in SQLite, and emit an OTel span."""
    payload = dict(record) if isinstance(record, dict) else record.model_dump()
    if not payload.get("timestamp_utc"):
        payload["timestamp_utc"] = datetime.now(timezone.utc).isoformat()
    if not payload.get("trace_id"):
        payload["trace_id"] = _new_trace_id()

    validated = TraceabilityRecord.model_validate(payload)

    with start_qa_span(
        "qa.traceability.record",
        trace_id=validated.trace_id,
        telemetry_dir=telemetry_dir,
        attributes={
            "qa.requirement_id": validated.requirement_id,
            "qa.risk_domain": validated.risk_domain,
            "qa.skill": validated.skill_used,
            "qa.status": validated.execution_status,
        },
    ):
        with _connect_trace_db(db_path) as conn:
            cur = conn.execute(
                """
                INSERT INTO traceability_links (
                    trace_id, requirement_id, risk_domain, skill_used, agent_cli,
                    artifact_path, test_ids_json, execution_status, defect_ids_json, timestamp_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    validated.trace_id,
                    validated.requirement_id,
                    validated.risk_domain,
                    validated.skill_used,
                    validated.agent_cli,
                    validated.artifact_path,
                    json.dumps(validated.test_ids),
                    validated.execution_status,
                    json.dumps(validated.defect_ids),
                    validated.timestamp_utc,
                ),
            )
            link_id = cur.lastrowid
            conn.commit()

    return {"id": link_id, "db_path": str(db_path), "record": validated.model_dump()}


def query_traceability(
    *,
    db_path: str | Path = ".agents/traceability.db",
    requirement_id: str | None = None,
    limit: int = 50,
) -> dict[str, Any]:
    """Query requirement-to-test traceability entries from SQLite."""
    path = Path(db_path)
    if not path.is_file():
        return {"db_path": str(path), "total": 0, "records": []}

    with _connect_trace_db(path) as conn:
        if requirement_id:
            rows = conn.execute(
                """
                SELECT trace_id, requirement_id, risk_domain, skill_used, agent_cli,
                       artifact_path, test_ids_json, execution_status, defect_ids_json, timestamp_utc
                FROM traceability_links
                WHERE requirement_id = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (requirement_id, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT trace_id, requirement_id, risk_domain, skill_used, agent_cli,
                       artifact_path, test_ids_json, execution_status, defect_ids_json, timestamp_utc
                FROM traceability_links
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()

    records = [
        TraceabilityRecord(
            trace_id=r[0],
            requirement_id=r[1],
            risk_domain=r[2],
            skill_used=r[3],
            agent_cli=r[4],
            artifact_path=r[5],
            test_ids=json.loads(r[6]),
            execution_status=r[7],
            defect_ids=json.loads(r[8]),
            timestamp_utc=r[9],
        ).model_dump()
        for r in rows
    ]
    return {"db_path": str(path), "total": len(records), "records": records}
