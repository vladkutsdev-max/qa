"""Strict Pydantic v2 output contracts for QA agents, discovery, MCP tools, and traceability."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

_SECRET_LEAK_PATTERNS = (
    re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"),
    re.compile(r"(?i)\bBearer\s+(?!\[REDACTED\])[A-Za-z0-9\-._~+/=]{12,}"),
    re.compile(r"\b(?:ghp|gho|ghu|ghs)_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bsk_live_[A-Za-z0-9]{16,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
)

_SKILL_NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


def _assert_no_secrets(text: str, field_name: str) -> str:
    for pattern in _SECRET_LEAK_PATTERNS:
        if pattern.search(text):
            raise ValueError(
                f"Field '{field_name}' contains an unmasked token, JWT, or secret. "
                "Sanitize evidence before emitting output."
            )
    return text


class StrictQAModel(BaseModel):
    """Base model disallowing unexpected fields so agent outputs stay contract-safe."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ProjectDiscoveryReport(StrictQAModel):
    target_dir: str
    languages: list[str] = Field(default_factory=list)
    frameworks: list[str] = Field(default_factory=list)
    test_runners: list[str] = Field(default_factory=list)
    api_protocols: list[str] = Field(default_factory=list)
    app_surfaces: list[str] = Field(default_factory=list)
    domain_verticals: list[str] = Field(default_factory=list)
    compliance_signals: list[str] = Field(default_factory=list)
    detected_entities: list[str] = Field(default_factory=list)
    detected_routes: list[str] = Field(default_factory=list)
    detected_test_commands: list[str] = Field(default_factory=list)
    uncovered_technologies: list[str] = Field(default_factory=list)
    recommended_packs: list[str] = Field(default_factory=list)
    recommended_skills: list[str] = Field(default_factory=list)
    recommended_templates: list[str] = Field(default_factory=list)
    recommended_mcp_preset: str = "cli-first"
    placeholders: dict[str, str] = Field(default_factory=dict)


class RiskItem(StrictQAModel):
    area: str
    failure_mode: str
    impact: Literal["Critical", "High", "Medium", "Low"]
    test_layer: Literal["Unit", "API/Integration", "Browser E2E", "Desktop E2E", "Exploratory", "Performance"]
    mitigation: str


class TestStrategyPlan(StrictQAModel):
    feature_name: str
    architecture_summary: str
    critical_flows: list[str] = Field(min_length=1)
    risks: list[RiskItem] = Field(min_length=1)
    state_transitions: list[str] = Field(default_factory=list)
    test_data_strategy: str
    exit_criteria: list[str] = Field(min_length=1)
    out_of_scope: list[str] = Field(default_factory=list)


class BugReport(StrictQAModel):
    title: str = Field(min_length=5, max_length=180)
    severity: Literal["Blocker", "Critical", "Major", "Minor"]
    environment: str
    reproducibility: str
    preconditions: list[str] = Field(default_factory=list)
    steps_to_reproduce: list[str] = Field(min_length=1)
    expected_result: str = Field(min_length=3)
    actual_result: str = Field(min_length=3)
    sanitized_evidence: str = ""
    requirement_id: str = ""
    trace_id: str = ""

    @field_validator("sanitized_evidence", "actual_result", "title")
    @classmethod
    def check_no_leaked_secrets(cls, value: str, info) -> str:  # type: ignore[no-untyped-def]
        return _assert_no_secrets(value, info.field_name)


class ContractFinding(StrictQAModel):
    endpoint_or_schema: str
    category: Literal["Schema", "Auth/RBAC", "Validation", "Idempotency", "Pagination", "ErrorContract"]
    severity: Literal["Critical", "High", "Medium", "Low"]
    detail: str
    recommended_test: str


class ContractAuditReport(StrictQAModel):
    target: str
    findings: list[ContractFinding] = Field(default_factory=list)
    summary: str


class AntipatternFinding(StrictQAModel):
    file: str
    line: int = Field(ge=1)
    rule: str
    message: str
    snippet: str = ""


class HighRiskArea(StrictQAModel):
    file: str
    severity: Literal["CRITICAL", "HIGH", "MEDIUM", "LOW"]
    tags: list[str]


class DiffRiskReport(StrictQAModel):
    files_changed: int = Field(ge=0)
    overall_risk: Literal["CRITICAL", "HIGH", "MEDIUM", "LOW"]
    app_files_changed: list[str] = Field(default_factory=list)
    test_files_changed: list[str] = Field(default_factory=list)
    missing_test_changes: bool = False
    high_risk_areas: list[HighRiskArea] = Field(default_factory=list)
    test_antipatterns: list[AntipatternFinding] = Field(default_factory=list)
    secret_alerts: list[dict[str, str]] = Field(default_factory=list)
    recommended_skills: list[str] = Field(default_factory=list)


class SynthesizedSkillSpec(StrictQAModel):
    name: str = Field(min_length=2, max_length=64)
    description: str = Field(min_length=15, max_length=1024)
    target_technology: str
    workflow_steps: list[str] = Field(min_length=2)
    edge_cases: list[str] = Field(min_length=2)
    checklist_items: list[str] = Field(min_length=2)
    trigger_prompts: list[str] = Field(min_length=2)

    @field_validator("name")
    @classmethod
    def validate_skill_slug(cls, value: str) -> str:
        if not _SKILL_NAME_RE.match(value):
            raise ValueError("Skill 'name' must be lowercase alphanumeric with single hyphens.")
        return value


class HydrationBundle(StrictQAModel):
    """Structured output produced by an AI coding CLI to hydrate a product repository."""

    product_summary: str = Field(min_length=10)
    auth_mechanism: str
    test_data_seeding: str
    critical_business_flows: list[str] = Field(min_length=1)
    smoke_command: str
    regression_command: str
    state_machines: list[str] = Field(default_factory=list)
    pii_and_compliance_rules: list[str] = Field(default_factory=list)
    placeholder_values: dict[str, str] = Field(default_factory=dict)
    synthesized_skills: list[SynthesizedSkillSpec] = Field(default_factory=list)


class TraceabilityRecord(StrictQAModel):
    trace_id: str = Field(min_length=8)
    requirement_id: str = Field(min_length=1)
    risk_domain: str = "general"
    skill_used: str = ""
    agent_cli: str = ""
    artifact_path: str = ""
    test_ids: list[str] = Field(default_factory=list)
    execution_status: Literal["planned", "passed", "failed", "flaky", "blocked"] = "planned"
    defect_ids: list[str] = Field(default_factory=list)
    timestamp_utc: str = ""


SCHEMA_REGISTRY: dict[str, type[BaseModel]] = {
    "ProjectDiscoveryReport": ProjectDiscoveryReport,
    "TestStrategyPlan": TestStrategyPlan,
    "BugReport": BugReport,
    "ContractAuditReport": ContractAuditReport,
    "DiffRiskReport": DiffRiskReport,
    "SynthesizedSkillSpec": SynthesizedSkillSpec,
    "HydrationBundle": HydrationBundle,
    "TraceabilityRecord": TraceabilityRecord,
}
