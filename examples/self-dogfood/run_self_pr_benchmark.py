#!/usr/bin/env python3
"""Run deterministic qa-toolbox analyzers against vladkutsdev-max/qa's own merged PRs (#3-#7)."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
if str(REPO_ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "tools"))

from qa_toolbox.diff_risk import analyze_git_diff_risk
from qa_toolbox.models import get_validation_backend, validate_contract
from qa_toolbox.onboard import analyze_repository_context
from qa_toolbox.pr_comment import build_pr_comment
from qa_toolbox.sarif import diff_risk_to_sarif

RISK_ORDER = {"LOW": 0, "MEDIUM": 1, "HIGH": 2, "CRITICAL": 3}


def _collect_tags(report: dict[str, Any]) -> set[str]:
    tags: set[str] = set()
    for area in report.get("high_risk_areas", []):
        for t in area.get("tags", []):
            tags.add(str(t))
    for grp in ("blocking_findings", "advisory_findings"):
        for item in report.get(grp, []):
            if item.get("rule"):
                tags.add(str(item["rule"]))
            for t in item.get("risk_tags", []):
                tags.add(str(t))
    return tags


def run_self_pr_benchmark(*, live_gh: bool = False, write_report: bool = True) -> dict[str, Any]:
    manifest = json.loads((HERE / "self_pr_benchmark.json").read_text(encoding="utf-8"))
    results: list[dict[str, Any]] = []
    all_passed = True

    for case in manifest["cases"]:
        if live_gh:
            diff_text = subprocess.check_output(["gh", "pr", "diff", str(case["pr"])], text=True, cwd=str(REPO_ROOT))
        else:
            diff_text = (HERE / case["diff_path"]).read_text(encoding="utf-8")

        raw_report = analyze_git_diff_risk(diff_text=diff_text)
        report = validate_contract("diff_risk", raw_report)
        sarif_doc = diff_risk_to_sarif(report)
        pr_md = build_pr_comment(diff_risk=report)

        tags_found = _collect_tags(report)
        blocking_rules = [f["rule"] for f in report["blocking_findings"]]
        advisory_rules = [f["rule"] for f in report["advisory_findings"]]
        sarif_results = sarif_doc["runs"][0]["results"]

        sarif_ok = (
            sarif_doc.get("version") == "2.1.0"
            and len(sarif_results) == (len(report["blocking_findings"]) + len(report["advisory_findings"]))
            and all(
                r.get("locations", [{}])[0]
                .get("physicalLocation", {})
                .get("region", {})
                .get("startLine", 0)
                >= 1
                for r in sarif_results
            )
        )
        risk_ok = RISK_ORDER.get(report["overall_risk"], -1) >= RISK_ORDER.get(case["expected_risk_min"], 0)
        blocking_ok = len(report["blocking_findings"]) == int(case["expected_blocking_count"])
        tags_ok = all(t in tags_found for t in case.get("expected_tags", []))
        dict_get_noise = sum(
            1
            for f in report["advisory_findings"]
            if f["rule"] == "api_contract_ast" and ".get()" in f.get("message", "")
        )
        passed = bool(risk_ok and blocking_ok and tags_ok and sarif_ok and dict_get_noise == 0 and bool(pr_md.strip()))
        if not passed:
            all_passed = False

        results.append(
            {
                "id": case["id"],
                "pr": case["pr"],
                "title": case["title"],
                "overall_risk": report["overall_risk"],
                "files_changed": report["files_changed"],
                "blocking_count": len(report["blocking_findings"]),
                "blocking_rules": blocking_rules,
                "advisory_count": len(report["advisory_findings"]),
                "advisory_rules_sample": advisory_rules[:5],
                "dict_get_ast_false_positives": dict_get_noise,
                "sarif_results_count": len(sarif_results),
                "sarif_valid": sarif_ok,
                "tags_found": sorted(tags_found),
                "passed": passed,
                "notes": case["notes"],
            }
        )

    onboard_ctx = analyze_repository_context(REPO_ROOT)
    summary = {
        "schema_version": "1.0",
        "repository": manifest["repository"],
        "source_mode": "live_gh_pr_diff" if live_gh else "committed_diff_snapshots",
        "validation_backend": get_validation_backend(),
        "cases_total": len(results),
        "cases_passed": sum(1 for r in results if r["passed"]),
        "total_dict_get_false_positives": sum(r["dict_get_ast_false_positives"] for r in results),
        "onboard_stacks": onboard_ctx["detected_stacks"],
        "onboard_domains": onboard_ctx["detected_domains"],
        "onboard_models_count": len(onboard_ctx["extracted_models"]),
        "all_passed": all_passed,
        "results": results,
    }

    if write_report:
        (HERE / "self_pr_results.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        lines = [
            "# Self-Dogfooding Audit: Running `qa-toolbox` on `vladkutsdev-max/qa` PRs (#3-#7)",
            "",
            f"- **Validation Backend:** `{summary['validation_backend']}` (`models.validate_contract('diff_risk', ...)`)",
            f"- **Snapshot Source:** `{summary['source_mode']}`",
            f"- **Self-PR Benchmark Passed:** **{summary['cases_passed']}/{summary['cases_total']}**",
            f"- **Dict `.get()` AST False Positives:** **{summary['total_dict_get_false_positives']}** "
            "(down from 195 across PRs #3-#7 before fixing `api_contract_ast` to inspect decorators/Depends only)",
            f"- **Self-Onboard (`qa-onboard --target .`):** stacks=`{summary['onboard_stacks']}`, "
            f"domains=`{summary['onboard_domains']}`, models=`{summary['onboard_models_count']}`",
            "",
            "| Case | PR | Risk | Files | Blocking | Advisory | Dict `.get()` Noise | SARIF | Pass |",
            "|------|----|------|-------|----------|----------|---------------------|-------|------|",
        ]
        for r in results:
            lines.append(
                f"| `{r['id']}` | #{r['pr']} | `{r['overall_risk']}` | {r['files_changed']} | "
                f"{r['blocking_count']} | {r['advisory_count']} | {r['dict_get_ast_false_positives']} | "
                f"{r['sarif_results_count']} | {'PASS' if r['passed'] else 'FAIL'} |"
            )
        lines.extend(
            [
                "",
                "## Honest Scope & Reproducibility Notes",
                "",
                "- Deterministic analyzers (`qa-diff-risk`, `qa-contract-diff`, `qa-pr-comment`, SARIF 2.1.0, `qa-onboard`, Pydantic/stdlib contracts) executed directly on the real code & workflow diffs of PRs `#3` through `#7`.",
                "- PR `#4` intentionally retains `2` real blocking findings because `examples/flake-healing/` deliberately ships `waitForTimeout` (`flaky-before.spec.ts`) and `innerHTML` (`app-server.mjs`) as before/after remediation targets.",
                "- Live external LLM reasoning (`tools/qa-llm-eval --live-command ...`) is **not** executed in offline CI because no cloud LLM API keys or CLI runtimes are provisioned in GitHub Actions; supply your own CLI/key externally to benchmark live models against `evals/llm_evaluations/`.",
            ]
        )
        (HERE / "SELF_PR_AUDIT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Dogfood qa-toolbox across repo's own merged PRs (#3-#7).")
    parser.add_argument("--live-gh", action="store_true", help="Fetch fresh diffs via `gh pr diff` instead of local snapshots")
    parser.add_argument("--json", action="store_true", help="Print JSON summary")
    args = parser.parse_args()

    summary = run_self_pr_benchmark(live_gh=args.live_gh, write_report=True)
    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print(
            f"Self-PR Benchmark ({summary['cases_passed']}/{summary['cases_total']} passed | "
            f"dict.get AST noise={summary['total_dict_get_false_positives']} | backend={summary['validation_backend']})"
        )
        for r in summary["results"]:
            print(
                f"  [{ 'PASS' if r['passed'] else 'FAIL' }] PR #{r['pr']}: risk={r['overall_risk']} "
                f"blocking={r['blocking_count']} advisory={r['advisory_count']} sarif={r['sarif_results_count']}"
            )
    return 0 if summary["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
