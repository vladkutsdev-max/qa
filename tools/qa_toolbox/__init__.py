"""Deterministic QA engineering utilities and clean Python API shared across CLI scripts and qa-toolbox-mcp."""

from __future__ import annotations

__version__ = "1.4.0-dev"

from .bootstrap import detect_project_profile, run_doctor
from .cache import compute_cache_key, get_cached_result, run_with_cache, store_cached_result
from .contract_diff import check_contract_diff, compare_openapi_files, compare_openapi_specs
from .cost_tracker import estimate_cost_usd, evaluate_run_budget, record_budget_event, summarize_budget_log
from .diff_risk import analyze_diff_risk, analyze_git_diff_risk, scan_test_antipatterns
from .flake_tracker import query_flake_history, record_test_run, suggest_quarantine_actions
from .har import inspect_har, sanitize_har
from .pr_comment import build_pr_comment
from .reports import format_markdown_summary, parse_report_records, summarize_report
from .skills_lint import validate_manifest_schemas, validate_skills_dir
from .testdata import VALID_CATEGORIES, audit_synthetic_payload, generate_edge_cases

__all__ = [
    "VALID_CATEGORIES",
    "__version__",
    "analyze_diff_risk",
    "analyze_git_diff_risk",
    "audit_synthetic_payload",
    "build_pr_comment",
    "check_contract_diff",
    "compare_openapi_files",
    "compare_openapi_specs",
    "compute_cache_key",
    "detect_project_profile",
    "estimate_cost_usd",
    "evaluate_run_budget",
    "format_markdown_summary",
    "generate_edge_cases",
    "get_cached_result",
    "inspect_har",
    "parse_report_records",
    "query_flake_history",
    "record_budget_event",
    "record_test_run",
    "run_doctor",
    "run_with_cache",
    "sanitize_har",
    "scan_test_antipatterns",
    "store_cached_result",
    "suggest_quarantine_actions",
    "summarize_budget_log",
    "summarize_report",
    "validate_manifest_schemas",
    "validate_skills_dir",
]
