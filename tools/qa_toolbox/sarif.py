"""SARIF 2.1.0 serializer for diff-risk, OpenAPI contract-diff, and HAR inspection findings."""

from __future__ import annotations

from typing import Any

from . import __version__

_SARIF_SCHEMA = "https://json.schemastore.org/sarif-2.1.0.json"
_SEVERITY_TO_LEVEL = {
    "CRITICAL": "error",
    "HIGH": "error",
    "MEDIUM": "warning",
    "LOW": "note",
}


def build_sarif_report(
    findings: list[dict[str, Any]],
    *,
    tool_name: str = "qa-toolbox",
    tool_uri: str = "https://github.com/vladkutsdev-max/qa",
) -> dict[str, Any]:
    """Build a valid SARIF 2.1.0 log from normalized finding dicts."""
    rules_map: dict[str, dict[str, Any]] = {}
    results: list[dict[str, Any]] = []

    for item in findings:
        rule_id = str(item.get("rule") or "qa_finding")
        sev = str(item.get("severity") or "MEDIUM").upper()
        level = _SEVERITY_TO_LEVEL.get(sev, "warning")
        msg = str(item.get("message") or rule_id)
        uri = str(item.get("file") or "unknown").lstrip("./")
        line = int(item.get("line") or 1)
        if line < 1:
            line = 1

        if rule_id not in rules_map:
            rules_map[rule_id] = {
                "id": rule_id,
                "name": rule_id.replace("_", " ").title(),
                "shortDescription": {"text": msg[:120]},
                "defaultConfiguration": {"level": level},
                "properties": {
                    "confidence": str(item.get("confidence", "heuristic")),
                    "enforcement": str(item.get("enforcement", "advisory")),
                },
            }

        results.append(
            {
                "ruleId": rule_id,
                "level": level,
                "message": {"text": msg},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": uri, "uriBaseId": "%SRCROOT%"},
                            "region": {"startLine": line},
                        }
                    }
                ],
                "properties": {
                    "severity": sev,
                    "source": str(item.get("source", "qa-toolbox")),
                    "enforcement": str(item.get("enforcement", "advisory")),
                    "confidence": str(item.get("confidence", "heuristic")),
                },
            }
        )

    return {
        "$schema": _SARIF_SCHEMA,
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": tool_name,
                        "version": __version__,
                        "informationUri": tool_uri,
                        "rules": list(rules_map.values()),
                    }
                },
                "results": results,
            }
        ],
    }


def diff_risk_to_sarif(diff_report: dict[str, Any], *, include_advisory: bool = True) -> dict[str, Any]:
    """Convert analyze_git_diff_risk() output into SARIF 2.1.0."""
    findings = list(diff_report.get("blocking_findings") or [])
    if include_advisory:
        findings.extend(diff_report.get("advisory_findings") or [])
    return build_sarif_report(findings, tool_name="qa-diff-risk")


def contract_diff_to_sarif(
    contract_report: dict[str, Any],
    *,
    spec_uri: str = "openapi.yaml",
) -> dict[str, Any]:
    """Convert compare_openapi_specs() breaking changes into SARIF 2.1.0."""
    normalized: list[dict[str, Any]] = []
    for chg in contract_report.get("breaking_changes") or []:
        normalized.append(
            {
                "rule": f"openapi_{str(chg.get('rule', 'BREAKING')).lower()}",
                "file": spec_uri,
                "line": 1,
                "severity": "HIGH",
                "enforcement": "blocking",
                "confidence": "ast",
                "source": "contract_diff",
                "message": f"{chg.get('location', '')}: {chg.get('message', '')}".strip(": "),
            }
        )
    return build_sarif_report(normalized, tool_name="qa-contract-diff")
