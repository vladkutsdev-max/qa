"""Pydantic v2 + zero-dependency stdlib dual validation models for all toolkit and agent outputs."""

from __future__ import annotations

from typing import Any, Literal

try:
    from pydantic import BaseModel, ConfigDict, Field

    HAS_PYDANTIC = True
except ImportError:  # pragma: no cover - stdlib fallback tested in CI
    HAS_PYDANTIC = False
    BaseModel = object  # type: ignore[assignment,misc]
    ConfigDict = dict  # type: ignore[assignment,misc]


def get_validation_backend() -> str:
    """Return active validation engine name ('pydantic-v2' or 'stdlib-contract')."""
    return "pydantic-v2" if HAS_PYDANTIC else "stdlib-contract"


if HAS_PYDANTIC:

    class _BaseContract(BaseModel):
        model_config = ConfigDict(extra="allow", populate_by_name=True)

    class DiffFindingModel(_BaseContract):
        source: str
        rule: str
        file: str
        severity: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
        enforcement: Literal["blocking", "advisory"]
        confidence: Literal["ast", "heuristic"]
        message: str
        line: int | None = None

    class DiffRiskModel(_BaseContract):
        files_changed: int = Field(ge=0)
        overall_risk: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
        app_files_changed: list[str]
        test_files_changed: list[str]
        missing_test_changes: bool
        high_risk_areas: list[dict[str, Any]]
        test_antipatterns: list[dict[str, Any]]
        secret_alerts: list[dict[str, Any]]
        blocking_findings: list[DiffFindingModel]
        advisory_findings: list[DiffFindingModel]
        recommended_skills: list[str]

    class ContractDiffModel(_BaseContract):
        breaking: bool
        breaking_count: int = Field(ge=0)
        non_breaking_count: int = Field(ge=0)
        breaking_changes: list[dict[str, Any]]
        non_breaking_changes: list[dict[str, Any]]
        summary: str

    class ReportSummaryModel(_BaseContract):
        format: Literal["junit-xml", "playwright-json"]
        total: int = Field(ge=0)
        passed: int = Field(ge=0)
        failed: int = Field(ge=0)
        flaky: int = Field(ge=0)
        skipped: int = Field(ge=0)
        duration_ms: float = Field(ge=0.0)
        failure_clusters: list[dict[str, Any]]
        slowest_tests: list[dict[str, Any]]

    class FlakeHistoryModel(_BaseContract):
        db_path: str
        total_runs: int = Field(ge=0)
        tests: list[dict[str, Any]]

    class BudgetModel(_BaseContract):
        model: str
        skill: str = ""
        input_tokens: int = Field(ge=0)
        output_tokens: int = Field(ge=0)
        total_tokens: int = Field(ge=0)
        duration_ms: float = Field(ge=0.0)
        estimated_cost_usd: float = Field(ge=0.0)
        within_budget: bool
        status: Literal["OK", "WARN", "EXCEEDED"]

    class AgentFindingModel(_BaseContract):
        file: str
        category: str
        severity: Literal["low", "medium", "high", "critical", "LOW", "MEDIUM", "HIGH", "CRITICAL"]
        summary: str
        cited_symbol: str = ""
        line: int | None = Field(default=None, ge=1)
        evidence_trace_id: str = ""

    class AgentOutputEnvelopeModel(_BaseContract):
        schema_version: str = "1.0"
        skill: str
        model_id: str = ""
        trace_id: str = ""
        summary: str
        risk_level: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
        findings: list[AgentFindingModel]
        human_review_required: bool = True

    class ProjectContextModel(_BaseContract):
        schema_version: str = "1.0"
        target_dir: str
        detected_stacks: list[str]
        domain_packs: list[str]
        extracted_endpoints: list[dict[str, Any]]
        extracted_models: list[str]
        test_commands: list[str]
        openapi_specs: list[str]
        mcp_tools: list[str]
        generated_skills: list[str]

    _PYDANTIC_REGISTRY: dict[str, type[BaseModel]] = {
        "diff_risk": DiffRiskModel,
        "contract_diff": ContractDiffModel,
        "report_summary": ReportSummaryModel,
        "flake_history": FlakeHistoryModel,
        "budget": BudgetModel,
        "agent_output": AgentOutputEnvelopeModel,
        "project_context": ProjectContextModel,
    }
else:  # pragma: no cover
    _PYDANTIC_REGISTRY = {}


_STDLIB_REQUIRED_SPECS: dict[str, dict[str, type[Any] | tuple[type[Any], ...]]] = {
    "diff_risk": {
        "files_changed": int,
        "overall_risk": str,
        "app_files_changed": list,
        "test_files_changed": list,
        "missing_test_changes": bool,
        "high_risk_areas": list,
        "test_antipatterns": list,
        "secret_alerts": list,
        "blocking_findings": list,
        "advisory_findings": list,
        "recommended_skills": list,
    },
    "contract_diff": {
        "breaking": bool,
        "breaking_count": int,
        "non_breaking_count": int,
        "breaking_changes": list,
        "non_breaking_changes": list,
        "summary": str,
    },
    "report_summary": {
        "format": str,
        "total": int,
        "passed": int,
        "failed": int,
        "flaky": int,
        "skipped": int,
        "duration_ms": (int, float),
        "failure_clusters": list,
        "slowest_tests": list,
    },
    "flake_history": {
        "db_path": str,
        "total_runs": int,
        "tests": list,
    },
    "budget": {
        "model": str,
        "input_tokens": int,
        "output_tokens": int,
        "total_tokens": int,
        "duration_ms": (int, float),
        "estimated_cost_usd": (int, float),
        "within_budget": bool,
        "status": str,
    },
    "agent_output": {
        "schema_version": str,
        "skill": str,
        "summary": str,
        "risk_level": str,
        "findings": list,
        "human_review_required": bool,
    },
    "project_context": {
        "schema_version": str,
        "target_dir": str,
        "detected_stacks": list,
        "domain_packs": list,
        "extracted_endpoints": list,
        "extracted_models": list,
        "test_commands": list,
        "openapi_specs": list,
        "mcp_tools": list,
        "generated_skills": list,
    },
}


def validate_contract(model_name: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Validate payload with Pydantic v2 when available, falling back to stdlib type/enum checks."""
    if model_name not in _STDLIB_REQUIRED_SPECS:
        raise ValueError(f"Unknown QA contract model: {model_name}")
    if not isinstance(payload, dict):
        raise ValueError(f"{model_name}: payload must be a JSON object")

    if HAS_PYDANTIC and model_name in _PYDANTIC_REGISTRY:
        model_cls = _PYDANTIC_REGISTRY[model_name]
        validated = model_cls.model_validate(payload)
        return validated.model_dump(mode="json")

    spec = _STDLIB_REQUIRED_SPECS[model_name]
    for field_name, expected_type in spec.items():
        if field_name not in payload:
            raise ValueError(f"{model_name}: missing required field '{field_name}'")
        val = payload[field_name]
        if expected_type is int and isinstance(val, bool):
            raise ValueError(f"{model_name}.{field_name}: bool cannot satisfy int field")
        if not isinstance(val, expected_type):
            raise ValueError(f"{model_name}.{field_name}: invalid type {type(val).__name__}")

    if model_name == "diff_risk" and payload["overall_risk"] not in {"LOW", "MEDIUM", "HIGH", "CRITICAL"}:
        raise ValueError(f"diff_risk.overall_risk: invalid level {payload['overall_risk']!r}")
    if model_name == "agent_output" and payload["risk_level"] not in {"LOW", "MEDIUM", "HIGH", "CRITICAL"}:
        raise ValueError(f"agent_output.risk_level: invalid level {payload['risk_level']!r}")
    if model_name == "budget" and payload["status"] not in {"OK", "WARN", "EXCEEDED"}:
        raise ValueError(f"budget.status: invalid status {payload['status']!r}")

    return dict(payload)


def validate_agent_output(payload: dict[str, Any]) -> dict[str, Any]:
    """Convenience helper verifying structured AI QA review output envelopes."""
    normalized = validate_contract("agent_output", payload)
    for idx, item in enumerate(normalized.get("findings", [])):
        if not isinstance(item, dict):
            raise ValueError(f"agent_output.findings[{idx}]: expected object")
        for req in ("file", "category", "severity", "summary"):
            if not isinstance(item.get(req), str) or not item[req].strip():
                raise ValueError(f"agent_output.findings[{idx}]: missing non-empty '{req}'")
    return normalized


def export_model_json_schema(model_name: str) -> dict[str, Any]:
    """Export JSON Schema from Pydantic model (when installed) or stdlib fallback descriptor."""
    if model_name not in _STDLIB_REQUIRED_SPECS:
        raise ValueError(f"Unknown QA contract model: {model_name}")
    if HAS_PYDANTIC and model_name in _PYDANTIC_REGISTRY:
        return _PYDANTIC_REGISTRY[model_name].model_json_schema()
    return {
        "title": f"qa_toolbox.{model_name}",
        "type": "object",
        "required": sorted(_STDLIB_REQUIRED_SPECS[model_name].keys()),
    }
