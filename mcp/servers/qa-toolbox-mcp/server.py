#!/usr/bin/env python3
"""Zero-dependency stdio MCP server exposing deterministic QA engineering tools."""

from __future__ import annotations

import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(_REPO_ROOT / "tools"))

from pydantic import ValidationError

from qa_toolbox import (  # noqa: E402
    SCHEMA_REGISTRY,
    VALID_CATEGORIES,
    __version__,
    analyze_git_diff_risk,
    generate_edge_cases,
    inspect_har,
    query_flake_history,
    query_traceability,
    record_test_run,
    record_traceability,
    sanitize_har,
    start_qa_span,
    summarize_report,
    validate_skills_dir,
)

SUPPORTED_PROTOCOL_VERSIONS = ("2025-11-25", "2025-03-26", "2024-11-05")
DEFAULT_PROTOCOL_VERSION = "2025-11-25"

TOOLS: list[dict[str, Any]] = [
    {
        "name": "summarize_test_report",
        "description": (
            "Parse a JUnit XML or Playwright JSON test report file and return totals, "
            "slowest tests, and failures clustered by normalized error signature."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "report_path": {
                    "type": "string",
                    "description": "Path to JUnit XML or Playwright JSON report file.",
                },
                "format": {
                    "type": "string",
                    "enum": ["junit", "playwright"],
                    "description": "Optional format override if file extension is non-standard.",
                },
            },
            "required": ["report_path"],
            "additionalProperties": False,
        },
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
        },
    },
    {
        "name": "sanitize_har_file",
        "description": (
            "Redact Authorization headers, cookies, API keys, sensitive query/body fields, "
            "and JWTs from a .har capture so it can be shared safely in bug reports."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "input_path": {
                    "type": "string",
                    "description": "Path to raw .har file.",
                },
                "output_path": {
                    "type": "string",
                    "description": "Optional destination path; defaults to <input>.sanitized.har.",
                },
                "extra_sensitive_keys": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Additional JSON or query parameter keys to redact.",
                },
            },
            "required": ["input_path"],
            "additionalProperties": False,
        },
        "annotations": {
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": True,
        },
    },
    {
        "name": "inspect_har_errors",
        "description": (
            "Analyze a .har capture for 4xx/5xx responses, slow requests above slow_ms, "
            "mixed-content HTTP calls, and potential unmasked token or secret leaks."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "har_path": {
                    "type": "string",
                    "description": "Path to .har file to inspect.",
                },
                "slow_ms": {
                    "type": "number",
                    "description": "Latency threshold in milliseconds (default: 1000).",
                },
            },
            "required": ["har_path"],
            "additionalProperties": False,
        },
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
        },
    },
    {
        "name": "generate_edge_case_inputs",
        "description": (
            "Return deterministic boundary and negative test vectors for QA testing "
            "by category (strings, unicode, dates, numbers, emails, urls, files, or all)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "category": {
                    "type": "string",
                    "enum": ["all", *VALID_CATEGORIES],
                    "description": "Edge-case category to return (default: all).",
                },
            },
            "additionalProperties": False,
        },
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
        },
    },
    {
        "name": "validate_agent_skills",
        "description": (
            "Validate a skills directory containing */SKILL.md files against the open "
            "Agent Skills (agentskills.io) frontmatter, line-count, and link specification."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "skills_dir": {
                    "type": "string",
                    "description": "Path to skills directory (default: repo skills/ folder).",
                },
            },
            "additionalProperties": False,
        },
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
        },
    },
    {
        "name": "analyze_git_diff_risk",
        "description": (
            "Classify a git diff or raw patch by QA risk domain (auth, payments, migrations, APIs), "
            "detect missing test changes, hardcoded secrets, and test anti-patterns (waitForTimeout, .only)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "diff_text": {
                    "type": "string",
                    "description": "Optional raw unified diff text.",
                },
                "repo_path": {
                    "type": "string",
                    "description": "Path to local git repository when diff_text is omitted.",
                },
                "base_ref": {
                    "type": "string",
                    "description": "Git ref to diff against (default: HEAD).",
                },
            },
            "additionalProperties": False,
        },
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
        },
    },
    {
        "name": "track_flaky_tests",
        "description": (
            "Record JUnit XML or Playwright JSON runs into SQLite history and classify tests as "
            "NEW_REGRESSION, CHRONIC_FLAKE, PERSISTENT_FAILURE, or STABLE."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "report_path": {
                    "type": "string",
                    "description": "Optional report path to ingest before querying history.",
                },
                "db_path": {
                    "type": "string",
                    "description": "Path to SQLite history database (default: .qa-history.db).",
                },
                "branch": {
                    "type": "string",
                    "description": "Optional git branch label for ingested run.",
                },
                "commit_sha": {
                    "type": "string",
                    "description": "Optional commit SHA label for ingested run.",
                },
                "min_runs": {
                    "type": "integer",
                    "description": "Minimum run count to include in classification (default: 2).",
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of test records returned (default: 25).",
                },
            },
            "additionalProperties": False,
        },
        "annotations": {
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
        },
    },
    {
        "name": "validate_qa_output",
        "description": (
            "Validate a structured agent JSON payload against a strict Pydantic v2 QA schema "
            "(BugReport, TestStrategyPlan, ContractAuditReport, DiffRiskReport, HydrationBundle, etc.)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "schema_name": {
                    "type": "string",
                    "enum": sorted(SCHEMA_REGISTRY.keys()),
                    "description": "Pydantic QA schema name.",
                },
                "payload": {
                    "type": "object",
                    "description": "JSON object to validate against the schema.",
                },
            },
            "required": ["schema_name", "payload"],
            "additionalProperties": False,
        },
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
        },
    },
    {
        "name": "record_traceability_link",
        "description": (
            "Record or query requirement-to-test traceability links in SQLite (.agents/traceability.db) "
            "with OpenTelemetry trace_id correlation."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["record", "query"],
                    "description": "Whether to record a new link or query existing links (default: record).",
                },
                "db_path": {"type": "string"},
                "requirement_id": {"type": "string"},
                "risk_domain": {"type": "string"},
                "skill_used": {"type": "string"},
                "agent_cli": {"type": "string"},
                "artifact_path": {"type": "string"},
                "test_ids": {"type": "array", "items": {"type": "string"}},
                "execution_status": {
                    "type": "string",
                    "enum": ["planned", "passed", "failed", "flaky", "blocked"],
                },
                "defect_ids": {"type": "array", "items": {"type": "string"}},
                "trace_id": {"type": "string"},
                "limit": {"type": "integer"},
            },
            "additionalProperties": False,
        },
        "annotations": {
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
        },
    },
]


def _write_message(payload: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(payload, separators=(",", ":")) + "\n")
    sys.stdout.flush()


def _error_response(req_id: Any, code: int, message: str) -> dict[str, Any]:
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": code, "message": message},
    }


def _tool_result(data: Any, is_error: bool = False) -> dict[str, Any]:
    text = data if isinstance(data, str) else json.dumps(data, indent=2)
    result: dict[str, Any] = {
        "content": [{"type": "text", "text": text}],
        "isError": is_error,
    }
    if not is_error and isinstance(data, dict):
        result["structuredContent"] = data
    return result


def _execute_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    if name == "summarize_test_report":
        report_path = arguments.get("report_path")
        if not isinstance(report_path, str) or not report_path.strip():
            raise ValueError("'report_path' must be a non-empty string.")
        fmt = arguments.get("format")
        return summarize_report(report_path, format_hint=fmt)

    if name == "sanitize_har_file":
        input_path = arguments.get("input_path")
        if not isinstance(input_path, str) or not input_path.strip():
            raise ValueError("'input_path' must be a non-empty string.")
        src = Path(input_path)
        if not src.is_file():
            raise FileNotFoundError(f"HAR file not found: {src}")
        raw = json.loads(src.read_text(encoding="utf-8"))
        extra = arguments.get("extra_sensitive_keys")
        sanitized, stats = sanitize_har(raw, extra_sensitive_keys=extra)
        out_arg = arguments.get("output_path")
        dest = Path(out_arg) if isinstance(out_arg, str) and out_arg.strip() else src.with_suffix(".sanitized.har")
        dest.write_text(json.dumps(sanitized, indent=2) + "\n", encoding="utf-8")
        return {"output_path": str(dest), "stats": stats}

    if name == "inspect_har_errors":
        har_path = arguments.get("har_path")
        if not isinstance(har_path, str) or not har_path.strip():
            raise ValueError("'har_path' must be a non-empty string.")
        src = Path(har_path)
        if not src.is_file():
            raise FileNotFoundError(f"HAR file not found: {src}")
        raw = json.loads(src.read_text(encoding="utf-8"))
        slow_ms = float(arguments.get("slow_ms", 1000.0))
        return inspect_har(raw, slow_ms=slow_ms)

    if name == "generate_edge_case_inputs":
        category = str(arguments.get("category", "all"))
        return generate_edge_cases(category)

    if name == "validate_agent_skills":
        skills_dir = arguments.get("skills_dir") or str(_REPO_ROOT / "skills")
        return validate_skills_dir(skills_dir)

    if name == "analyze_git_diff_risk":
        return analyze_git_diff_risk(
            diff_text=arguments.get("diff_text"),
            repo_path=arguments.get("repo_path"),
            base_ref=str(arguments.get("base_ref", "HEAD")),
        )

    if name == "track_flaky_tests":
        db_path = str(arguments.get("db_path") or ".qa-history.db")
        ingested = None
        report_path = arguments.get("report_path")
        if isinstance(report_path, str) and report_path.strip():
            ingested = record_test_run(
                report_path=report_path,
                db_path=db_path,
                branch=str(arguments.get("branch", "")),
                commit_sha=str(arguments.get("commit_sha", "")),
            )
        history = query_flake_history(
            db_path=db_path,
            min_runs=int(arguments.get("min_runs", 2)),
            limit=int(arguments.get("limit", 25)),
        )
        return {"ingested": ingested, "history": history}

    if name == "validate_qa_output":
        schema_name = str(arguments.get("schema_name") or "")
        model = SCHEMA_REGISTRY.get(schema_name)
        if model is None:
            raise ValueError(f"Unknown schema '{schema_name}'.")
        payload = arguments.get("payload")
        if not isinstance(payload, dict):
            raise ValueError("'payload' must be a JSON object.")
        validated = model.model_validate(payload)
        return {"valid": True, "schema_name": schema_name, "data": validated.model_dump()}

    if name == "record_traceability_link":
        action = str(arguments.get("action") or "record").lower()
        db_path = str(arguments.get("db_path") or ".agents/traceability.db")
        if action == "query":
            return query_traceability(
                db_path=db_path,
                requirement_id=arguments.get("requirement_id") or None,
                limit=int(arguments.get("limit", 50)),
            )
        req_id = arguments.get("requirement_id")
        if not isinstance(req_id, str) or not req_id.strip():
            raise ValueError("'requirement_id' is required when recording a traceability link.")
        return record_traceability(
            {
                "trace_id": str(arguments.get("trace_id") or ""),
                "requirement_id": req_id,
                "risk_domain": str(arguments.get("risk_domain") or "general"),
                "skill_used": str(arguments.get("skill_used") or ""),
                "agent_cli": str(arguments.get("agent_cli") or ""),
                "artifact_path": str(arguments.get("artifact_path") or ""),
                "test_ids": list(arguments.get("test_ids") or []),
                "execution_status": str(arguments.get("execution_status") or "planned"),
                "defect_ids": list(arguments.get("defect_ids") or []),
            },
            db_path=db_path,
        )

    raise KeyError(f"Unknown tool: {name}")


def handle_request(msg: dict[str, Any]) -> dict[str, Any] | None:
    """Process one parsed JSON-RPC message; return response dict or None for notifications."""
    req_id = msg.get("id")
    method = msg.get("method")

    # Notifications do not expect responses
    if "id" not in msg or (isinstance(method, str) and method.startswith("notifications/")):
        return None

    if not isinstance(method, str):
        return _error_response(req_id, -32600, "Invalid Request: missing method")

    params = msg.get("params")
    if params is None:
        params = {}
    elif not isinstance(params, dict):
        return _error_response(req_id, -32602, "Invalid params: expected object")

    if method == "initialize":
        requested = params.get("protocolVersion")
        negotiated = requested if requested in SUPPORTED_PROTOCOL_VERSIONS else DEFAULT_PROTOCOL_VERSION
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": negotiated,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "qa-toolbox-mcp", "version": __version__},
            },
        }

    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}

    if method == "tools/call":
        tool_name = params.get("name")
        if not isinstance(tool_name, str):
            return _error_response(req_id, -32602, "Invalid params: 'name' must be a string")
        arguments = params.get("arguments") or {}
        if not isinstance(arguments, dict):
            return _error_response(req_id, -32602, "Invalid params: 'arguments' must be an object")

        if not any(t["name"] == tool_name for t in TOOLS):
            return _error_response(req_id, -32602, f"Unknown tool: {tool_name}")

        try:
            with start_qa_span("mcp.qa_toolbox.tool_call", attributes={"mcp.tool": tool_name}):
                payload = _execute_tool(tool_name, arguments)
            return {"jsonrpc": "2.0", "id": req_id, "result": _tool_result(payload, is_error=False)}
        except (FileNotFoundError, ValueError, ValidationError, json.JSONDecodeError, ET.ParseError, OSError) as exc:
            return {"jsonrpc": "2.0", "id": req_id, "result": _tool_result(f"Error: {exc}", is_error=True)}

    return _error_response(req_id, -32601, f"Method not found: {method}")


def main() -> int:
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError as exc:
            _write_message(_error_response(None, -32700, f"Parse error: {exc}"))
            continue

        if not isinstance(msg, dict):
            _write_message(_error_response(None, -32600, "Invalid Request: expected JSON object"))
            continue

        response = handle_request(msg)
        if response is not None:
            _write_message(response)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
