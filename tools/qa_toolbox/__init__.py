"""Deterministic QA engineering library & CLI API (AST diff-risk, SARIF, YAML OpenAPI, Pydantic, OTel, Onboarding)."""

from __future__ import annotations

__version__ = "1.4.0"

from ._paths import resolve_asset, resolve_qa_root
from .bootstrap import detect_project_profile, run_doctor
from .cache import compute_cache_key, get_cached_result, run_with_cache, store_cached_result
from .contract_diff import (
    check_contract_diff,
    compare_openapi_files,
    compare_openapi_specs,
    execute_contract_vectors,
    generate_contract_test_vectors,
    parse_openapi_text,
)
from .cost_tracker import estimate_cost_usd, evaluate_run_budget, record_budget_event, summarize_budget_log
from .diff_risk import analyze_diff_risk, analyze_git_diff_risk, scan_test_antipatterns
from .flake_tracker import query_flake_history, record_test_run, suggest_quarantine_actions
from .har import inspect_har, sanitize_har
from .models import export_model_json_schema, get_validation_backend, validate_agent_output, validate_contract
from .onboard import analyze_repository_context, onboard_repository
from .plugins import load_custom_qa_rules
from .pr_comment import build_pr_comment
from .reports import (
    format_markdown_summary,
    parse_report_records,
    summarize_report,
    summarize_report_with_traces,
)
from .sarif import build_sarif_report, contract_diff_to_sarif, diff_risk_to_sarif
from .skills_lint import validate_manifest_schemas, validate_skills_dir
from .telemetry import (
    correlate_failures_with_traces,
    extract_har_traces,
    extract_trace_ids_from_text,
    get_telemetry_backend,
    new_trace_context,
    parse_traceparent,
    qa_span,
)
from .testdata import VALID_CATEGORIES, audit_synthetic_payload, generate_edge_cases

__all__ = [
    "VALID_CATEGORIES",
    "__version__",
    "analyze_diff_risk",
    "analyze_git_diff_risk",
    "analyze_repository_context",
    "audit_synthetic_payload",
    "build_pr_comment",
    "build_sarif_report",
    "check_contract_diff",
    "compare_openapi_files",
    "compare_openapi_specs",
    "compute_cache_key",
    "contract_diff_to_sarif",
    "correlate_failures_with_traces",
    "detect_project_profile",
    "diff_risk_to_sarif",
    "estimate_cost_usd",
    "evaluate_run_budget",
    "execute_contract_vectors",
    "export_model_json_schema",
    "extract_har_traces",
    "extract_trace_ids_from_text",
    "format_markdown_summary",
    "generate_contract_test_vectors",
    "generate_edge_cases",
    "get_cached_result",
    "get_telemetry_backend",
    "get_validation_backend",
    "inspect_har",
    "load_custom_qa_rules",
    "new_trace_context",
    "onboard_repository",
    "parse_openapi_text",
    "parse_report_records",
    "parse_traceparent",
    "qa_span",
    "query_flake_history",
    "record_budget_event",
    "record_test_run",
    "resolve_asset",
    "resolve_qa_root",
    "run_doctor",
    "run_with_cache",
    "sanitize_har",
    "scan_test_antipatterns",
    "store_cached_result",
    "suggest_quarantine_actions",
    "summarize_budget_log",
    "summarize_report",
    "summarize_report_with_traces",
    "validate_agent_output",
    "validate_contract",
    "validate_manifest_schemas",
    "validate_skills_dir",
]
