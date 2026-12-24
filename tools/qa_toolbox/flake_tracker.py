"""SQLite-backed test run history tracker for separating new regressions from chronic flakes."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .reports import normalize_error_signature, parse_report_records
from .telemetry import extract_trace_ids_from_text

_SCHEMA = """
CREATE TABLE IF NOT EXISTS test_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_at TEXT NOT NULL,
    branch TEXT NOT NULL DEFAULT '',
    commit_sha TEXT NOT NULL DEFAULT '',
    report_format TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS test_outcomes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL REFERENCES test_runs(id) ON DELETE CASCADE,
    test_name TEXT NOT NULL,
    status TEXT NOT NULL,
    duration_ms REAL NOT NULL DEFAULT 0,
    error_signature TEXT NOT NULL DEFAULT '',
    trace_id TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_outcomes_name ON test_outcomes(test_name);
"""


@contextmanager
def _connect(db_path: str | Path) -> Iterator[sqlite3.Connection]:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    try:
        conn.executescript(_SCHEMA)
        cols = {row[1] for row in conn.execute("PRAGMA table_info(test_outcomes)").fetchall()}
        if "trace_id" not in cols:
            conn.execute("ALTER TABLE test_outcomes ADD COLUMN trace_id TEXT NOT NULL DEFAULT ''")
        with conn:
            yield conn
    finally:
        conn.close()


def record_test_run(
    report_path: str | Path,
    db_path: str | Path = ".qa-history.db",
    branch: str = "",
    commit_sha: str = "",
    format_hint: str | None = None,
) -> dict[str, Any]:
    """Ingest a JUnit XML or Playwright JSON report into SQLite history."""
    fmt, records, _ = parse_report_records(report_path, format_hint=format_hint)
    run_at = datetime.now(UTC).isoformat()

    with _connect(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO test_runs (run_at, branch, commit_sha, report_format) VALUES (?, ?, ?, ?)",
            (run_at, branch, commit_sha, fmt),
        )
        run_id = cur.lastrowid
        rows = []
        for rec in records:
            err = rec.get("error", "")
            tids = extract_trace_ids_from_text(err) if rec["status"] == "failed" else []
            rows.append(
                (
                    run_id,
                    rec["name"],
                    rec["status"],
                    float(rec.get("duration_ms", 0.0)),
                    normalize_error_signature(err) if rec["status"] == "failed" else "",
                    tids[0] if tids else "",
                )
            )
        conn.executemany(
            "INSERT INTO test_outcomes (run_id, test_name, status, duration_ms, error_signature, trace_id) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            rows,
        )
        conn.commit()

    return {
        "run_id": run_id,
        "run_at": run_at,
        "db_path": str(db_path),
        "report_format": fmt,
        "records_ingested": len(records),
    }


def query_flake_history(
    db_path: str | Path = ".qa-history.db",
    min_runs: int = 2,
    limit: int = 25,
) -> dict[str, Any]:
    """Classify test stability across historical runs."""
    path = Path(db_path)
    if not path.is_file():
        return {"db_path": str(path), "total_runs": 0, "tests": []}

    with _connect(path) as conn:
        total_runs = conn.execute("SELECT COUNT(*) FROM test_runs").fetchone()[0]
        rows = conn.execute(
            """
            SELECT test_name, status, error_signature, trace_id, run_id
            FROM test_outcomes
            ORDER BY run_id ASC, id ASC
            """
        ).fetchall()

    by_test: dict[str, list[tuple[str, str, str]]] = {}
    for test_name, status, sig, tid, _ in rows:
        by_test.setdefault(test_name, []).append((status, sig, tid))

    classified: list[dict[str, Any]] = []
    for test_name, history in by_test.items():
        if len(history) < min_runs:
            continue
        statuses = [s for s, _, _ in history]
        passed = statuses.count("passed")
        failed = statuses.count("failed")
        flaky = statuses.count("flaky")
        skipped = statuses.count("skipped")
        latest = statuses[-1]
        prior = statuses[:-1]
        non_skip_runs = passed + failed + flaky
        instability_rate = round((failed + flaky) / non_skip_runs, 3) if non_skip_runs else 0.0

        if latest == "failed" and all(s == "passed" for s in prior):
            classification = "NEW_REGRESSION"
        elif failed == len(statuses) and failed > 0:
            classification = "PERSISTENT_FAILURE"
        elif flaky > 0 or (failed > 0 and passed > 0):
            classification = "CHRONIC_FLAKE"
        else:
            classification = "STABLE"

        latest_sig = next((sig for s, sig, _ in reversed(history) if s == "failed" and sig), "")
        latest_tid = next((tid for s, _, tid in reversed(history) if s == "failed" and tid), "")
        classified.append(
            {
                "test_name": test_name,
                "runs": len(history),
                "passed": passed,
                "failed": failed,
                "flaky": flaky,
                "skipped": skipped,
                "instability_rate": instability_rate,
                "latest_status": latest,
                "classification": classification,
                "latest_error_signature": latest_sig,
                "latest_trace_id": latest_tid,
            }
        )

    priority = {"NEW_REGRESSION": 0, "CHRONIC_FLAKE": 1, "PERSISTENT_FAILURE": 2, "STABLE": 3}
    classified.sort(key=lambda item: (priority[item["classification"]], -item["instability_rate"], item["test_name"]))

    return {
        "db_path": str(path),
        "total_runs": total_runs,
        "tests": classified[:limit],
    }


def suggest_quarantine_actions(
    db_path: str | Path = ".qa-history.db",
    min_flaky_failures: int = 2,
    consecutive_green_promote: int = 10,
) -> dict[str, Any]:
    """Identify tests to @quarantine vs. tests green long enough to promote back to gating CI."""
    path = Path(db_path)
    if not path.is_file():
        return {"db_path": str(path), "quarantine_candidates": [], "promote_candidates": []}

    with _connect(path) as conn:
        rows = conn.execute(
            "SELECT test_name, status, error_signature FROM test_outcomes ORDER BY run_id ASC, id ASC"
        ).fetchall()

    by_test: dict[str, list[tuple[str, str]]] = {}
    for test_name, status, sig in rows:
        by_test.setdefault(test_name, []).append((status, sig))

    quarantine: list[dict[str, Any]] = []
    promote: list[dict[str, Any]] = []

    for name, history in sorted(by_test.items()):
        statuses = [s for s, _ in history]
        failures = statuses.count("failed") + statuses.count("flaky")
        passes = statuses.count("passed")

        trailing_green = 0
        for st in reversed(statuses):
            if st == "passed":
                trailing_green += 1
            else:
                break

        if failures > 0 and trailing_green >= consecutive_green_promote:
            promote.append(
                {
                    "test_name": name,
                    "action": "PROMOTE",
                    "consecutive_passes": trailing_green,
                    "rationale": f"Passed {trailing_green} consecutive runs after prior instability; safe to remove @quarantine.",
                }
            )
        elif failures >= min_flaky_failures and passes > 0:
            latest_sig = next((sig for st, sig in reversed(history) if st == "failed" and sig), "")
            quarantine.append(
                {
                    "test_name": name,
                    "action": "QUARANTINE",
                    "failures": failures,
                    "passes": passes,
                    "latest_error_signature": latest_sig,
                    "patch_annotation": f"Tag '{name}' with '@quarantine' and link triage ticket.",
                    "issue_payload": {
                        "title": f"Quarantine flaky test: {name}",
                        "body": f"Detected {failures} intermittent failure(s) vs {passes} pass(es). Latest signature: `{latest_sig or 'n/a'}`.",
                    },
                }
            )

    return {
        "db_path": str(path),
        "quarantine_candidates": quarantine,
        "promote_candidates": promote,
    }
