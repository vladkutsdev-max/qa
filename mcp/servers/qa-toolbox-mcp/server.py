#!/usr/bin/env python3
"""Protocol-complete local MCP stdio server exposing deterministic QA tools, resources, and prompts."""

from __future__ import annotations

import json
import os
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

_SCRIPT_PATH = Path(__file__).resolve()
_REPO_ROOT = _SCRIPT_PATH.parents[3]
if (_REPO_ROOT / "tools" / "qa_toolbox").is_dir():
    sys.path.insert(0, str(_REPO_ROOT / "tools"))

from qa_toolbox import __version__
from qa_toolbox._paths import resolve_qa_root
from qa_toolbox.contract_diff import compare_openapi_files, generate_contract_test_vectors, parse_openapi_text
from qa_toolbox.cost_tracker import evaluate_run_budget
from qa_toolbox.diff_risk import analyze_git_diff_risk
from qa_toolbox.flake_tracker import query_flake_history, record_test_run
from qa_toolbox.har import inspect_har, sanitize_har
from qa_toolbox.models import validate_contract
from qa_toolbox.onboard import onboard_repository
from qa_toolbox.reports import summarize_report, summarize_report_with_traces
from qa_toolbox.sarif import contract_diff_to_sarif, diff_risk_to_sarif
from qa_toolbox.skills_lint import validate_skills_dir
from qa_toolbox.telemetry import qa_span
from qa_toolbox.testdata import VALID_CATEGORIES, generate_edge_cases

SUPPORTED_PROTOCOL_VERSIONS = ("2025-11-25", "2025-03-26", "2024-11-05")
DEFAULT_PROTOCOL_VERSION = "2025-11-25"

TOOLS: list[dict[str, Any]] = [
    {
        "name": "summarize_test_report",
        "description": (
            "Parse JUnit XML or Playwright JSON test reports, cluster repeated failure signatures, "
            "surface slowest tests, and optionally correlate W3C OpenTelemetry trace IDs with HAR/span captures."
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
                    "description": "Optional format override; auto-detected when omitted.",
                },
                "har_path": {
                    "type": "string",
                    "description": "Optional sanitized HAR capture path for traceparent correlation.",
                },
                "spans_path": {
                    "type": "string",
                    "description": "Optional OTLP/JSONL spans file path for backend trace correlation.",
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
            "Deterministically strip auth headers, cookies, session tokens, JWTs, API keys, "
            "and sensitive parameters from a HAR file before sharing or passing captures to an LLM."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "input_path": {
                    "type": "string",
                    "description": "Path to raw .har capture file.",
                },
                "output_path": {
                    "type": "string",
                    "description": "Optional output path (defaults to <input>.sanitized.har).",
                },
                "extra_sensitive_keys": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Additional JSON/query key names to redact.",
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
            "Inspect a HAR file (preferably already sanitized) for 4xx/5xx responses, slow requests, "
            "mixed HTTP content, and potential unredacted secrets."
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
                    "description": "Path to skills directory (default: toolkit skills/ folder).",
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
            "detect missing test changes, hardcoded secrets, and polyglot AST/lexer anti-patterns."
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
                    "description": "Path to local git repository when diff_text is omitted (also enables full-file context).",
                },
                "base_ref": {
                    "type": "string",
                    "description": "Git ref to diff against (default: HEAD).",
                },
                "emit_sarif": {
                    "type": "boolean",
                    "description": "When true, include SARIF 2.1.0 report alongside structured findings.",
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
        "name": "compare_openapi_contracts",
        "description": "Compare two OpenAPI YAML/JSON specs, flag breaking contract drift, and optionally emit negative test vectors or SARIF.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "base_path": {"type": "string", "description": "Baseline OpenAPI YAML/JSON file path."},
                "pr_path": {"type": "string", "description": "Candidate PR OpenAPI YAML/JSON file path."},
                "generate_vectors": {
                    "type": "boolean",
                    "description": "Generate negative & boundary contract test vectors from the PR OpenAPI spec.",
                },
                "emit_sarif": {
                    "type": "boolean",
                    "description": "Include SARIF 2.1.0 report for breaking changes.",
                },
            },
            "required": ["base_path", "pr_path"],
            "additionalProperties": False,
        },
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
        },
    },
    {
        "name": "check_ai_budget",
        "description": "Evaluate token count, estimated USD cost, and latency against a workflow budget cap.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "model": {"type": "string", "description": "Model name (e.g., claude-sonnet-4, gemini-2.5-flash)."},
                "input_tokens": {"type": "integer", "description": "Prompt input token count."},
                "output_tokens": {"type": "integer", "description": "Completion output token count."},
                "duration_ms": {"type": "number", "description": "Execution latency in milliseconds."},
                "max_cost_usd": {"type": "number", "description": "Cost cap in USD (default: 0.15)."},
                "max_latency_ms": {"type": "number", "description": "Latency cap in ms (default: 15000)."},
            },
            "required": ["model", "input_tokens", "output_tokens", "duration_ms"],
            "additionalProperties": False,
        },
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
        },
    },
    {
        "name": "onboard_repository",
        "description": (
            "Scan a target repository to extract endpoints, DB/ORM models, OpenAPI specs, test commands, "
            "and vertical compliance risks, optionally writing grounded .agents/qa-context files and missing domain skills."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "target_dir": {"type": "string", "description": "Path to target repository directory."},
                "write_artifacts": {
                    "type": "boolean",
                    "description": "Write .agents/project-context.json and .agents/qa-context.md when true.",
                },
                "generate_missing_skills": {
                    "type": "boolean",
                    "description": "Synthesize domain-specific skills and QA rules when domain signals match.",
                },
            },
            "required": ["target_dir"],
            "additionalProperties": False,
        },
        "annotations": {
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": True,
        },
    },
]

_TOOLS_BY_NAME: dict[str, dict[str, Any]] = {tool["name"]: tool for tool in TOOLS}


def _write_message(payload: dict[str, Any], *, framed: bool = False) -> None:
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    if framed:
        header = f"Content-Length: {len(raw)}\r\n\r\n".encode("ascii")
        sys.stdout.buffer.write(header + raw)
    else:
        sys.stdout.buffer.write(raw + b"\n")
    sys.stdout.buffer.flush()


def _error_response(req_id: Any, code: int, message: str) -> dict[str, Any]:
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": code, "message": message},
    }


def _tool_result(data: Any, is_error: bool = False) -> dict[str, Any]:
    text = data if isinstance(data, str) else json.dumps(data, indent=2)
    return {
        "content": [{"type": "text", "text": text}],
        "isError": is_error,
    }


def _validate_tool_arguments(schema: dict[str, Any], arguments: dict[str, Any]) -> str | None:
    props = schema.get("properties") or {}
    for req in schema.get("required") or []:
        if req not in arguments:
            return f"Missing required argument '{req}'"
    if schema.get("additionalProperties") is False:
        extra = set(arguments.keys()) - set(props.keys())
        if extra:
            return f"Unexpected argument(s): {', '.join(sorted(extra))}"
    for key, val in arguments.items():
        if key not in props or val is None:
            continue
        pschema = props[key]
        ptype = pschema.get("type")
        if ptype == "string" and not isinstance(val, str):
            return f"Argument '{key}' must be string"
        if ptype == "boolean" and not isinstance(val, bool):
            return f"Argument '{key}' must be boolean"
        if ptype == "integer" and (not isinstance(val, int) or isinstance(val, bool)):
            return f"Argument '{key}' must be integer"
        if ptype == "number" and (not isinstance(val, int | float) or isinstance(val, bool)):
            return f"Argument '{key}' must be number"
        if ptype == "array" and not isinstance(val, list):
            return f"Argument '{key}' must be array"
        if "enum" in pschema and val not in pschema["enum"]:
            return f"Argument '{key}' value {val!r} not in allowed enum {pschema['enum']}"
    return None


def _list_resources() -> list[dict[str, Any]]:
    qa_root = resolve_qa_root()
    resources: list[dict[str, Any]] = []
    skills_dir = qa_root / "skills"
    if skills_dir.is_dir():
        for sdir in sorted(p for p in skills_dir.iterdir() if p.is_dir() and not p.name.startswith(".")):
            if (sdir / "SKILL.md").is_file():
                resources.append(
                    {
                        "uri": f"qa://skills/{sdir.name}",
                        "name": f"skill:{sdir.name}",
                        "description": f"QA Agent Skill instructions for {sdir.name}",
                        "mimeType": "text/markdown",
                    }
                )
    schemas_dir = qa_root / "schemas"
    if schemas_dir.is_dir():
        for sf in sorted(schemas_dir.glob("*.schema.json")):
            sname = sf.name.removesuffix(".schema.json")
            resources.append(
                {
                    "uri": f"qa://schemas/{sname}",
                    "name": f"schema:{sname}",
                    "description": f"Draft 2020-12 JSON Schema for {sname}",
                    "mimeType": "application/json",
                }
            )
    return resources


def _read_resource(uri: str) -> tuple[str, str]:
    qa_root = resolve_qa_root()
    if uri.startswith("qa://skills/"):
        slug = uri[len("qa://skills/") :].strip("/")
        if "/" in slug or ".." in slug or not slug:
            raise ValueError(f"Invalid skill URI: {uri}")
        target = qa_root / "skills" / slug / "SKILL.md"
        if not target.is_file():
            raise FileNotFoundError(f"Resource not found: {uri}")
        return "text/markdown", target.read_text(encoding="utf-8")
    if uri.startswith("qa://schemas/"):
        slug = uri[len("qa://schemas/") :].strip("/")
        if "/" in slug or ".." in slug or not slug:
            raise ValueError(f"Invalid schema URI: {uri}")
        target = qa_root / "schemas" / f"{slug}.schema.json"
        if not target.is_file():
            raise FileNotFoundError(f"Resource not found: {uri}")
        return "application/json", target.read_text(encoding="utf-8")
    raise ValueError(f"Unsupported resource URI: {uri}")


def _list_prompts() -> list[dict[str, Any]]:
    qa_root = resolve_qa_root()
    prompts: list[dict[str, Any]] = []
    skills_dir = qa_root / "skills"
    if skills_dir.is_dir():
        for sdir in sorted(p for p in skills_dir.iterdir() if p.is_dir() and not p.name.startswith(".")):
            if (sdir / "SKILL.md").is_file():
                prompts.append(
                    {
                        "name": f"qa-{sdir.name}",
                        "description": f"Apply {sdir.name} QA review instructions to a target context or diff",
                        "arguments": [
                            {"name": "context", "description": "Diff, spec, report path, or scenario to review", "required": False}
                        ],
                    }
                )
    return prompts


def _get_prompt(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    if not name.startswith("qa-"):
        raise ValueError(f"Unknown prompt: {name}")
    slug = name[3:]
    _, skill_text = _read_resource(f"qa://skills/{slug}")
    ctx = str(arguments.get("context") or "").strip()
    user_content = skill_text if not ctx else f"{skill_text}\n\n---\nTarget Context:\n{ctx}\n"
    return {
        "description": f"QA workflow prompt backed by skills/{slug}/SKILL.md",
        "messages": [{"role": "user", "content": {"type": "text", "text": user_content}}],
    }


def _execute_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    if name == "summarize_test_report":
        report_path = arguments.get("report_path")
        if not isinstance(report_path, str) or not report_path.strip():
            raise ValueError("'report_path' must be a non-empty string.")
        fmt = arguments.get("format")
        har_path = arguments.get("har_path")
        spans_path = arguments.get("spans_path")
        if har_path or spans_path:
            res = summarize_report_with_traces(
                report_path,
                har_path=har_path,
                spans_path=spans_path,
                format_hint=fmt,
            )
        else:
            res = summarize_report(report_path, format_hint=fmt)
        return validate_contract("report_summary", res)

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
        skills_dir = arguments.get("skills_dir") or str(resolve_qa_root() / "skills")
        return validate_skills_dir(skills_dir)

    if name == "analyze_git_diff_risk":
        res = validate_contract(
            "diff_risk",
            analyze_git_diff_risk(
                diff_text=arguments.get("diff_text"),
                repo_path=arguments.get("repo_path"),
                base_ref=str(arguments.get("base_ref", "HEAD")),
            ),
        )
        if arguments.get("emit_sarif"):
            res = {**res, "sarif": diff_risk_to_sarif(res)}
        return res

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
        history = validate_contract(
            "flake_history",
            query_flake_history(
                db_path=db_path,
                min_runs=int(arguments.get("min_runs", 2)),
                limit=int(arguments.get("limit", 25)),
            ),
        )
        return {"ingested": ingested, "history": history}

    if name == "compare_openapi_contracts":
        base_path = arguments.get("base_path")
        pr_path = arguments.get("pr_path")
        if not isinstance(base_path, str) or not isinstance(pr_path, str):
            raise ValueError("'base_path' and 'pr_path' must be non-empty strings.")
        res = validate_contract("contract_diff", compare_openapi_files(base_path, pr_path))
        if arguments.get("generate_vectors"):
            pr_spec = parse_openapi_text(Path(pr_path).read_text(encoding="utf-8"))
            res["generated_vectors"] = generate_contract_test_vectors(pr_spec)
        if arguments.get("emit_sarif"):
            res["sarif"] = contract_diff_to_sarif(res, spec_uri=pr_path)
        return res

    if name == "check_ai_budget":
        return validate_contract(
            "budget",
            evaluate_run_budget(
                model=str(arguments.get("model", "claude-sonnet-4")),
                input_tokens=int(arguments.get("input_tokens", 0)),
                output_tokens=int(arguments.get("output_tokens", 0)),
                duration_ms=float(arguments.get("duration_ms", 0.0)),
                max_cost_usd=float(arguments.get("max_cost_usd", 0.15)),
                max_latency_ms=float(arguments.get("max_latency_ms", 15000.0)),
            ),
        )

    if name == "onboard_repository":
        target_dir = arguments.get("target_dir")
        if not isinstance(target_dir, str) or not target_dir.strip():
            raise ValueError("'target_dir' must be a non-empty string.")
        return onboard_repository(
            target_dir,
            write_artifacts=bool(arguments.get("write_artifacts", False)),
            generate_missing_skills=bool(arguments.get("generate_missing_skills", False)),
        )

    raise KeyError(f"Unknown tool: {name}")


def handle_request(msg: dict[str, Any]) -> dict[str, Any] | None:
    """Process one parsed JSON-RPC message; return response dict or None for notifications."""
    req_id = msg.get("id")
    method = msg.get("method")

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
                "capabilities": {
                    "tools": {"listChanged": False},
                    "resources": {"subscribe": False, "listChanged": False},
                    "prompts": {"listChanged": False},
                },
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

        tool_def = _TOOLS_BY_NAME.get(tool_name)
        if tool_def is None:
            return _error_response(req_id, -32602, f"Unknown tool: {tool_name}")

        schema_err = _validate_tool_arguments(tool_def["inputSchema"], arguments)
        if schema_err is not None:
            return _error_response(req_id, -32602, f"Invalid tool arguments: {schema_err}")

        otel_log = os.environ.get("QA_OTEL_LOG", "").strip() or None
        try:
            with qa_span(f"qa.mcp.{tool_name}", attributes={"tool": tool_name}, trace_log_path=otel_log):
                payload = _execute_tool(tool_name, arguments)
            return {"jsonrpc": "2.0", "id": req_id, "result": _tool_result(payload, is_error=False)}
        except (FileNotFoundError, ValueError, json.JSONDecodeError, ET.ParseError, OSError) as exc:
            return {"jsonrpc": "2.0", "id": req_id, "result": _tool_result(f"Error: {exc}", is_error=True)}

    if method == "resources/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"resources": _list_resources()}}

    if method == "resources/read":
        uri = params.get("uri")
        if not isinstance(uri, str) or not uri.strip():
            return _error_response(req_id, -32602, "Invalid params: 'uri' must be a string")
        try:
            mime, content = _read_resource(uri)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"contents": [{"uri": uri, "mimeType": mime, "text": content}]},
            }
        except (FileNotFoundError, ValueError) as exc:
            return _error_response(req_id, -32602, str(exc))

    if method == "prompts/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"prompts": _list_prompts()}}

    if method == "prompts/get":
        pname = params.get("name")
        if not isinstance(pname, str) or not pname.strip():
            return _error_response(req_id, -32602, "Invalid params: 'name' must be a string")
        pargs = params.get("arguments") or {}
        if not isinstance(pargs, dict):
            return _error_response(req_id, -32602, "Invalid params: 'arguments' must be an object")
        try:
            return {"jsonrpc": "2.0", "id": req_id, "result": _get_prompt(pname, pargs)}
        except (FileNotFoundError, ValueError) as exc:
            return _error_response(req_id, -32602, str(exc))

    return _error_response(req_id, -32601, f"Method not found: {method}")


def _read_next_stdio_message(stream: Any) -> tuple[bytes | None, bool]:
    """Read either a Content-Length framed payload or a single newline-delimited JSON line."""
    while True:
        first_line = stream.readline()
        if not first_line:
            return None, False
        stripped = first_line.strip()
        if not stripped:
            continue
        low = stripped.lower()
        if low.startswith(b"content-length:"):
            try:
                content_len = int(stripped.split(b":", 1)[1].strip())
            except ValueError:
                return stripped, True
            while True:
                hdr = stream.readline()
                if not hdr or hdr in (b"\r\n", b"\n"):
                    break
            body = stream.read(content_len)
            return body, True
        return stripped, False


def main() -> int:
    stream = sys.stdin.buffer
    while True:
        raw_bytes, framed = _read_next_stdio_message(stream)
        if raw_bytes is None:
            break
        try:
            msg = json.loads(raw_bytes.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            _write_message(_error_response(None, -32700, f"Parse error: {exc}"), framed=framed)
            continue

        if not isinstance(msg, dict):
            _write_message(_error_response(None, -32600, "Invalid Request: expected JSON object"), framed=framed)
            continue

        response = handle_request(msg)
        if response is not None:
            _write_message(response, framed=framed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
