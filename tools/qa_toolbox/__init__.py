"""Deterministic QA engineering utilities shared across CLI scripts and qa-toolbox-mcp."""

from __future__ import annotations

__version__ = "1.0.0"

from .bootstrap import detect_project_profile, run_doctor
from .contract_diff import compare_openapi_files, compare_openapi_specs
from .cost_tracker import estimate_cost_usd, evaluate_run_budget, record_budget_event, summarize_budget_log
from .diff_risk import analyze_git_diff_risk, scan_test_antipatterns
from .flake_tracker import query_flake_history, record_test_run
from .har import inspect_har, sanitize_har
from .pr_comment import build_pr_comment
from .reports import format_markdown_summary, parse_report_records, summarize_report
from .skills_lint import validate_skills_dir
from .testdata import VALID_CATEGORIES, generate_edge_cases

__all__ = [
    "VALID_CATEGORIES",
    "__version__",
    "analyze_git_diff_risk",
    "build_pr_comment",
    "compare_openapi_files",
    "compare_openapi_specs",
    "detect_project_profile",
    "estimate_cost_usd",
    "evaluate_run_budget",
    "format_markdown_summary",
    "generate_edge_cases",
    "inspect_har",
    "parse_report_records",
    "query_flake_history",
    "record_budget_event",
    "record_test_run",
    "run_doctor",
    "sanitize_har",
    "scan_test_antipatterns",
    "summarize_budget_log",
    "summarize_report",
    "validate_skills_dir",
]
