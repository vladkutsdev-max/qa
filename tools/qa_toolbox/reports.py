"""JUnit XML and Playwright JSON test report summarizer with failure clustering."""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from .telemetry import correlate_failures_with_traces, extract_har_traces, extract_trace_ids_from_text

_UUID_RE = re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")
_HEX_RE = re.compile(r"\b0x[0-9a-fA-F]+\b")
_ISO_TS_RE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z?")
_NUM_RE = re.compile(r"\b\d+\b")


def normalize_error_signature(message: str) -> str:
    """Normalize an error string into a stable signature for clustering similar failures."""
    if not message:
        return "Unknown failure"
    lines = [line.strip() for line in message.splitlines() if line.strip()]
    first_line = lines[0] if lines else "Unknown failure"
    sig = _UUID_RE.sub("<UUID>", first_line)
    sig = _ISO_TS_RE.sub("<TIMESTAMP>", sig)
    sig = _HEX_RE.sub("<HEX>", sig)
    sig = _NUM_RE.sub("<N>", sig)
    return sig[:180]


def _build_summary(
    fmt: str,
    records: list[dict[str, Any]],
    total_duration_ms: float | None = None,
) -> dict[str, Any]:
    passed = sum(1 for r in records if r["status"] == "passed")
    failed = sum(1 for r in records if r["status"] == "failed")
    flaky = sum(1 for r in records if r["status"] == "flaky")
    skipped = sum(1 for r in records if r["status"] == "skipped")
    computed_duration = sum(float(r.get("duration_ms", 0.0)) for r in records)
    duration_ms = round(total_duration_ms if total_duration_ms is not None else computed_duration, 2)

    slowest = sorted(
        [
            {"name": r["name"], "status": r["status"], "duration_ms": round(float(r["duration_ms"]), 2)}
            for r in records
        ],
        key=lambda x: x["duration_ms"],
        reverse=True,
    )[:10]

    clusters: dict[str, dict[str, Any]] = {}
    all_trace_ids: list[str] = []
    for rec in records:
        if rec["status"] != "failed":
            continue
        msg = rec.get("error") or "Unknown failure"
        tids = extract_trace_ids_from_text(msg)
        for tid in tids:
            if tid not in all_trace_ids:
                all_trace_ids.append(tid)
        sig = normalize_error_signature(msg)
        if sig not in clusters:
            clusters[sig] = {
                "signature": sig,
                "count": 0,
                "sample_error": msg[:500],
                "tests": [],
                "trace_ids": [],
            }
        clusters[sig]["count"] += 1
        clusters[sig]["tests"].append(rec["name"])
        for tid in tids:
            if tid not in clusters[sig]["trace_ids"]:
                clusters[sig]["trace_ids"].append(tid)

    sorted_clusters = sorted(clusters.values(), key=lambda c: c["count"], reverse=True)

    return {
        "format": fmt,
        "total": len(records),
        "passed": passed,
        "failed": failed,
        "flaky": flaky,
        "skipped": skipped,
        "duration_ms": duration_ms,
        "trace_ids": all_trace_ids,
        "slowest_tests": slowest,
        "failure_clusters": sorted_clusters,
    }


def _parse_junit_records(path: Path) -> tuple[str, list[dict[str, Any]], float | None]:
    tree = ET.parse(path)
    root = tree.getroot()

    suites: list[ET.Element] = []
    if root.tag == "testsuites":
        suites = list(root.findall("testsuite"))
    elif root.tag == "testsuite":
        suites = [root]
    else:
        raise ValueError(f"Unsupported XML root tag '{root.tag}'; expected 'testsuite' or 'testsuites'.")

    records: list[dict[str, Any]] = []
    suite_duration_ms = 0.0
    has_suite_time = False

    for suite in suites:
        if "time" in suite.attrib:
            try:
                suite_duration_ms += float(suite.attrib["time"]) * 1000.0
                has_suite_time = True
            except ValueError:
                pass

        for tc in suite.findall(".//testcase"):
            classname = tc.attrib.get("classname", "")
            name = tc.attrib.get("name", "unnamed")
            full_name = f"{classname} > {name}" if classname else name
            try:
                duration_ms = float(tc.attrib.get("time", "0") or 0) * 1000.0
            except ValueError:
                duration_ms = 0.0

            failure_el = tc.find("failure")
            error_el = tc.find("error")
            skipped_el = tc.find("skipped")

            if failure_el is not None or error_el is not None:
                el = failure_el if failure_el is not None else error_el
                msg = (el.attrib.get("message") or "") + "\n" + (el.text or "")
                records.append(
                    {"name": full_name, "status": "failed", "duration_ms": duration_ms, "error": msg.strip()}
                )
            elif skipped_el is not None:
                records.append({"name": full_name, "status": "skipped", "duration_ms": duration_ms, "error": ""})
            else:
                records.append({"name": full_name, "status": "passed", "duration_ms": duration_ms, "error": ""})

    return "junit-xml", records, (suite_duration_ms if has_suite_time else None)


def _walk_pw_suite(suite: dict[str, Any], prefix: list[str], records: list[dict[str, Any]]) -> None:
    title = suite.get("title") or ""
    next_prefix = [*prefix, title] if title else list(prefix)

    for spec in suite.get("specs") or []:
        spec_title = spec.get("title") or "unnamed"
        for test in spec.get("tests") or []:
            project = test.get("projectName")
            name_parts = [*next_prefix, spec_title]
            if project:
                name_parts.append(f"[{project}]")
            full_name = " > ".join(part for part in name_parts if part)

            results = test.get("results") or []
            duration_ms = sum(float(res.get("duration", 0.0) or 0.0) for res in results)
            pw_status = str(test.get("status", "")).lower()

            if pw_status == "expected":
                status = "passed"
                err_msg = ""
            elif pw_status == "flaky":
                status = "flaky"
                err_msg = ""
            elif pw_status == "skipped":
                status = "skipped"
                err_msg = ""
            elif pw_status == "unexpected":
                status = "failed"
                last_err = ""
                for res in reversed(results):
                    err = res.get("error") or {}
                    if err.get("message"):
                        last_err = str(err["message"])
                        break
                    errors = res.get("errors") or []
                    if errors and isinstance(errors[0], dict) and errors[0].get("message"):
                        last_err = str(errors[0]["message"])
                        break
                err_msg = last_err
            else:
                last_status = str((results[-1] if results else {}).get("status", "passed")).lower()
                status = "failed" if last_status in {"failed", "timedOut", "interrupted"} else last_status
                if status not in {"passed", "failed", "skipped", "flaky"}:
                    status = "passed"
                err_msg = str(((results[-1] if results else {}).get("error") or {}).get("message", ""))

            records.append(
                {
                    "name": full_name,
                    "status": status,
                    "duration_ms": duration_ms,
                    "error": err_msg,
                }
            )

    for child in suite.get("suites") or []:
        _walk_pw_suite(child, next_prefix, records)


def _parse_playwright_records(path: Path) -> tuple[str, list[dict[str, Any]], float | None]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "suites" not in data:
        raise ValueError("Unsupported JSON report format: expected Playwright JSON with top-level 'suites'.")

    records: list[dict[str, Any]] = []
    for suite in data.get("suites") or []:
        _walk_pw_suite(suite, [], records)

    stats = data.get("stats") or {}
    total_duration_ms = float(stats["duration"]) if isinstance(stats.get("duration"), int | float) else None
    return "playwright-json", records, total_duration_ms


def parse_report_records(
    file_path: str | Path, format_hint: str | None = None
) -> tuple[str, list[dict[str, Any]], float | None]:
    """Parse raw test outcome records from a JUnit XML or Playwright JSON report."""
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"Report file not found: {path}")

    fmt = (format_hint or "").strip().lower()
    if not fmt:
        suffix = path.suffix.lower()
        if suffix == ".xml":
            fmt = "junit"
        elif suffix == ".json":
            fmt = "playwright"
        else:
            raw_head = path.read_text(encoding="utf-8", errors="ignore").lstrip()[:20]
            fmt = "junit" if raw_head.startswith("<") else "playwright"

    if fmt in {"junit", "junit-xml", "xml"}:
        return _parse_junit_records(path)
    if fmt in {"playwright", "playwright-json", "json"}:
        return _parse_playwright_records(path)
    raise ValueError(f"Unsupported report format hint '{format_hint}'. Use 'junit' or 'playwright'.")


def summarize_report(file_path: str | Path, format_hint: str | None = None) -> dict[str, Any]:
    """Summarize a JUnit XML or Playwright JSON test report and cluster failures."""
    fmt, records, total_duration_ms = parse_report_records(file_path, format_hint=format_hint)
    return _build_summary(fmt, records, total_duration_ms)


def format_markdown_summary(summary: dict[str, Any]) -> str:
    """Format a summarized report dict as concise Markdown suitable for PR comments."""
    status_label = "PASS" if summary["failed"] == 0 else "FAIL"
    duration_s = summary["duration_ms"] / 1000.0
    lines = [
        f"## Test Summary ({status_label})",
        "",
        f"- **Format:** `{summary['format']}`",
        (
            f"- **Total:** {summary['total']} | **Passed:** {summary['passed']} | "
            f"**Failed:** {summary['failed']} | **Flaky:** {summary['flaky']} | **Skipped:** {summary['skipped']}"
        ),
        f"- **Duration:** {duration_s:.2f}s",
        "",
    ]

    clusters = summary.get("failure_clusters") or []
    if clusters:
        lines.append("### Failure Clusters")
        lines.append("")
        lines.append("| Count | Signature | Sample Affected Tests |")
        lines.append("| :--- | :--- | :--- |")
        for cluster in clusters:
            sample_tests = ", ".join(f"`{t}`" for t in cluster["tests"][:3])
            if len(cluster["tests"]) > 3:
                sample_tests += f" (+{len(cluster['tests']) - 3} more)"
            sig = cluster["signature"].replace("|", "\\|")
            lines.append(f"| {cluster['count']} | `{sig}` | {sample_tests} |")
        lines.append("")

    if summary.get("trace_ids"):
        t_preview = ", ".join(f"`{t}`" for t in summary["trace_ids"][:5])
        lines.extend([f"- **Correlated Trace IDs:** {t_preview}", ""])

    slowest = summary.get("slowest_tests") or []
    if slowest:
        lines.append("### Slowest Tests")
        lines.append("")
        lines.append("| Test | Status | Duration |")
        lines.append("| :--- | :--- | :--- |")
        for item in slowest[:5]:
            name = item["name"].replace("|", "\\|")
            lines.append(f"| `{name}` | {item['status']} | {item['duration_ms']:.0f}ms |")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def summarize_report_with_traces(
    file_path: str | Path,
    *,
    har_path: str | Path | None = None,
    spans_path: str | Path | None = None,
    format_hint: str | None = None,
) -> dict[str, Any]:
    """Summarize test report and correlate failing test trace IDs with HAR captures and OTLP spans."""
    fmt, records, total_duration_ms = parse_report_records(file_path, format_hint=format_hint)
    summary = _build_summary(fmt, records, total_duration_ms)

    har_traces: list[dict[str, Any]] = []
    if har_path is not None and Path(har_path).is_file():
        har_data = json.loads(Path(har_path).read_text(encoding="utf-8"))
        har_traces = extract_har_traces(har_data)

    otel_spans: list[dict[str, Any]] = []
    if spans_path is not None and Path(spans_path).is_file():
        for raw_line in Path(spans_path).read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line:
                continue
            try:
                otel_spans.append(json.loads(line))
            except json.JSONDecodeError:
                continue

    summary["trace_correlation"] = correlate_failures_with_traces(
        records,
        har_traces=har_traces,
        otel_spans=otel_spans,
    )
    return summary
