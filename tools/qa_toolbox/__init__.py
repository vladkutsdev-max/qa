"""Universal QA engineering utilities with Pydantic schemas and OpenTelemetry traceability."""

__version__ = "0.2.0"

from .bootstrap import detect_project_profile, run_doctor
from .diff_risk import analyze_git_diff_risk, scan_test_antipatterns
from .flake_tracker import query_flake_history, record_test_run
from .har import inspect_har, sanitize_har
from .hydrator import apply_hydration_bundle, generate_project_mcp_server, run_ai_hydration, write_hydration_scaffolding
from .reports import format_markdown_summary, parse_report_records, summarize_report
from .scanner import discover_project
from .schemas import SCHEMA_REGISTRY, HydrationBundle, ProjectDiscoveryReport, TraceabilityRecord
from .skills_lint import validate_skills_dir
from .telemetry import query_traceability, record_traceability, start_qa_span
from .testdata import VALID_CATEGORIES, generate_edge_cases

__all__ = [
    "__version__",
    "SCHEMA_REGISTRY",
    "VALID_CATEGORIES",
    "HydrationBundle",
    "ProjectDiscoveryReport",
    "TraceabilityRecord",
    "analyze_git_diff_risk",
    "apply_hydration_bundle",
    "detect_project_profile",
    "discover_project",
    "format_markdown_summary",
    "generate_edge_cases",
    "generate_project_mcp_server",
    "inspect_har",
    "parse_report_records",
    "query_flake_history",
    "query_traceability",
    "record_test_run",
    "record_traceability",
    "run_ai_hydration",
    "run_doctor",
    "sanitize_har",
    "scan_test_antipatterns",
    "start_qa_span",
    "summarize_report",
    "validate_skills_dir",
    "write_hydration_scaffolding",
]
