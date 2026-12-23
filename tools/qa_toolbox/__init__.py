"""Deterministic QA engineering utilities shared across CLI scripts and qa-toolbox-mcp."""

__version__ = "0.2.0"

from .bootstrap import detect_project_profile, run_doctor
from .diff_risk import analyze_git_diff_risk, scan_test_antipatterns
from .flake_tracker import query_flake_history, record_test_run
from .har import inspect_har, sanitize_har
from .reports import format_markdown_summary, parse_report_records, summarize_report
from .skills_lint import validate_skills_dir
from .testdata import VALID_CATEGORIES, generate_edge_cases

__all__ = [
    "__version__",
    "VALID_CATEGORIES",
    "analyze_git_diff_risk",
    "detect_project_profile",
    "format_markdown_summary",
    "generate_edge_cases",
    "inspect_har",
    "parse_report_records",
    "query_flake_history",
    "record_test_run",
    "run_doctor",
    "sanitize_har",
    "scan_test_antipatterns",
    "summarize_report",
    "validate_skills_dir",
]
