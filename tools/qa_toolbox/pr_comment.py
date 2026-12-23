"""Actionable Markdown PR comment formatter aggregating diff risk, test summary, contract drift, flakes, and budget."""

from __future__ import annotations

from typing import Any


def build_pr_comment(
    diff_risk: dict[str, Any] | None = None,
    report_summary: dict[str, Any] | None = None,
    contract_diff: dict[str, Any] | None = None,
    flake_history: dict[str, Any] | None = None,
    budget: dict[str, Any] | None = None,
    report_url: str = "",
) -> str:
    """Combine QA analyzer JSON results into one concise collapsible Markdown PR comment."""
    overall_risk = (diff_risk or {}).get("overall_risk", "LOW")
    failed = int((report_summary or {}).get("failed", 0))
    breaking_count = int((contract_diff or {}).get("breaking_count", 0))
    within_budget = (budget or {}).get("within_budget", True)

    gate_status = "PASS"
    if failed > 0 or breaking_count > 0 or not within_budget or (diff_risk or {}).get("secret_alerts"):
        gate_status = "ACTION REQUIRED"
    elif overall_risk == "CRITICAL" and (diff_risk or {}).get("missing_test_changes"):
        gate_status = "REVIEW REQUIRED"

    lines: list[str] = [
        f"## QA Gate Summary — {gate_status}",
        "",
        "| Signal | Result |",
        "| :--- | :--- |",
    ]

    if diff_risk is not None:
        lines.append(
            f"| **Diff Risk** | `{overall_risk}` ({diff_risk.get('files_changed', 0)} file(s), "
            f"missing tests: `{'yes' if diff_risk.get('missing_test_changes') else 'no'}`) |"
        )
    if report_summary is not None:
        dur_s = float(report_summary.get("duration_ms", 0.0)) / 1000.0
        lines.append(
            f"| **Test Run** | `{report_summary.get('passed', 0)}/{report_summary.get('total', 0)}` passed, "
            f"`{failed}` failed, `{report_summary.get('flaky', 0)}` flaky ({dur_s:.2f}s) |"
        )
    if contract_diff is not None:
        lines.append(
            f"| **OpenAPI Contract** | `{breaking_count}` breaking, "
            f"`{contract_diff.get('non_breaking_count', 0)}` non-breaking |"
        )
    if budget is not None:
        lines.append(
            f"| **AI Budget** | `{budget.get('status', 'OK')}` "
            f"(${float(budget.get('estimated_cost_usd', 0.0)):.4f}, "
            f"{int(budget.get('total_tokens', 0))} tok, {float(budget.get('duration_ms', 0.0)):.0f}ms) |"
        )
    if report_url:
        lines.append(f"| **HTML Report** | [View Playwright / Test Report]({report_url}) |")

    # Top actionable gaps (at most 5 bullets so PR timeline stays crisp)
    gaps: list[str] = []
    if diff_risk:
        if diff_risk.get("secret_alerts"):
            gaps.append(f"**Secret Alert:** {len(diff_risk['secret_alerts'])} credential match(es) detected in diff.")
        if diff_risk.get("missing_test_changes"):
            gaps.append("Application files changed with no matching test updates.")
        for area in (diff_risk.get("high_risk_areas") or [])[:2]:
            gaps.append(f"[{area['severity']}] `{area['file']}` ({', '.join(area['tags'])})")
        for ap in (diff_risk.get("test_antipatterns") or [])[:2]:
            gaps.append(f"Test anti-pattern `{ap['rule']}` in `{ap['file']}:{ap['line']}`")
    if contract_diff and contract_diff.get("breaking_changes"):
        first = contract_diff["breaking_changes"][0]
        gaps.append(f"Breaking API change `{first['rule']}` at `{first['location']}`: {first['message']}")
    if flake_history:
        regressions = [t for t in flake_history.get("tests") or [] if t.get("classification") == "NEW_REGRESSION"]
        if regressions:
            gaps.append(f"New regression candidate: `{regressions[0]['test_name']}`")

    if gaps:
        lines.extend(["", "### Top Findings", ""])
        for g in gaps[:5]:
            lines.append(f"- {g}")

    # Collapsible details for noisy sections
    details: list[str] = []
    clusters = (report_summary or {}).get("failure_clusters") or []
    if clusters:
        details.append("**Failure Clusters**")
        for c in clusters[:5]:
            details.append(f"- `{c['count']}x`: `{c['signature']}`")
    breaking_list = (contract_diff or {}).get("breaking_changes") or []
    if breaking_list:
        details.append("**Breaking OpenAPI Changes**")
        for b in breaking_list[:10]:
            details.append(f"- `{b['rule']}` `{b['location']}` — {b['message']}")
    recs = (diff_risk or {}).get("recommended_skills") or []
    if recs:
        details.append(f"**Recommended Skills:** {', '.join(f'`{s}`' for s in recs)}")

    if details:
        lines.extend(
            [
                "",
                "<details>",
                "<summary>Full diagnostics & recommendations</summary>",
                "",
                *details,
                "",
                "</details>",
            ]
        )

    return "\n".join(lines) + "\n"
