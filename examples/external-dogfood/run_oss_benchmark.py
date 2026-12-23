#!/usr/bin/env python3
"""Measure qa-diff-risk Precision, Recall, Clean-PR False Positive Rate, and misses across 8 real OSS PR diffs."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

DOGFOOD_DIR = Path(__file__).resolve().parent
REPO_ROOT = DOGFOOD_DIR.parents[1]
if str(REPO_ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "tools"))

from qa_toolbox import analyze_diff_risk

_RANK = {"LOW": 1, "MEDIUM": 2, "HIGH": 3, "CRITICAL": 4}


def run_oss_benchmark(*, write_report: bool = True) -> dict[str, Any]:
    spec = json.loads((DOGFOOD_DIR / "oss_benchmark.json").read_text(encoding="utf-8"))
    rows: list[dict[str, Any]] = []
    tp = fp = fn = tn = 0

    for case in spec["cases"]:
        diff_text = (DOGFOOD_DIR / case["diff_path"]).read_text(encoding="utf-8")
        res = analyze_diff_risk(diff_text=diff_text)
        actual_rank = _RANK[res["overall_risk"]]
        expected_min_rank = _RANK[case["expected_risk_min"]]
        actual_tags = {t for area in res["high_risk_areas"] for t in area["tags"]}
        flagged_risk = actual_rank >= _RANK["MEDIUM"]

        if case["is_clean_negative"]:
            if flagged_risk:
                outcome = "FP"
                fp += 1
            else:
                outcome = "TN"
                tn += 1
        else:
            tags_ok = all(t in actual_tags for t in case["expected_tags"])
            if actual_rank >= expected_min_rank and tags_ok:
                outcome = "TP"
                tp += 1
            else:
                outcome = "FN"
                fn += 1

        rows.append(
            {
                "id": case["id"],
                "repo": case["repo"],
                "pr": case["pr"],
                "title": case["title"],
                "is_clean_negative": case["is_clean_negative"],
                "expected_risk_min": case["expected_risk_min"],
                "actual_risk": res["overall_risk"],
                "actual_tags": sorted(actual_tags),
                "missing_test_changes": res["missing_test_changes"],
                "outcome": outcome,
                "notes": case["notes"],
            }
        )

    precision = round(tp / (tp + fp), 4) if (tp + fp) else 0.0
    recall = round(tp / (tp + fn), 4) if (tp + fn) else 0.0
    clean_fpr = round(fp / (fp + tn), 4) if (fp + tn) else 0.0

    summary = {
        "cases_total": len(rows),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": precision,
        "recall": recall,
        "clean_pr_fpr": clean_fpr,
        "rows": rows,
    }

    if write_report:
        md = [
            "# External Open-Source PR Benchmark (`qa-diff-risk`)",
            "",
            "Measured offline across **8 unmodified public PR diffs** fetched from GitHub (`encode/httpx`, `pallets/flask`, `pytest-dev/pytest`, `tiangolo/fastapi`).",
            "",
            "## Summary Metrics (Unfiltered Real PRs)",
            "",
            f"- **Precision:** `{precision:.1%}` (`{tp} TP / {tp + fp} flagged`)",
            f"- **Recall (Risk Detection):** `{recall:.1%}` (`{tp} caught / {tp + fn} risky PRs`)",
            f"- **Clean-PR False Positive Rate:** `{clean_fpr:.1%}` (`{fp} false alarm / {fp + tn} clean PRs`)",
            "",
            "| Case | Repo PR | Control / Risky | Expected Min | Actual Risk | Tags | Outcome | Diagnostic Notes |",
            "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
        ]
        for r in rows:
            kind = "Clean Control" if r["is_clean_negative"] else "Risky PR"
            tags = ", ".join(r["actual_tags"]) or "none"
            md.append(
                f"| `{r['id']}` | `{r['repo']}#{r['pr']}` | {kind} | `{r['expected_risk_min']}` | "
                f"`{r['actual_risk']}` (`missing_tests={r['missing_test_changes']}`) | `{tags}` | **{r['outcome']}** | {r['notes']} |"
            )
        md.extend(
            [
                "",
                "## Honest Findings: Caught Bug & Known Limitations",
                "",
                "1. **Real bug caught & fixed via dogfooding:** `pytest#15707` modifies `AUTHORS`; an earlier unanchored `auth` regex wrongly flagged `AUTHORS` as `CRITICAL (auth_rbac)`. Anchoring domain tokens fixed the false positive (`pytest#15707` -> `LOW` / **TN**).",
                "2. **Measured False Positive (`flask#6176`, 1/4 clean PRs):** Modifying a docstring inside `src/flask/app.py` triggered `missing_test_changes: true` (`MEDIUM`) because partial unified diff hunks inside `.py` files do not resolve whether added lines sit inside an outer class/function docstring.",
                "3. **Measured False Negative (`flask#6133`, 1/4 risky PRs):** Adding a new `@app.query` route decorator inside `src/flask/sansio/scaffold.py` stayed `LOW` because the file path does not contain `route`/`router`/`api` and full-file AST parsing of unmodified surrounding decorator chains was not available from the short hunk.",
                "",
            ]
        )
        (DOGFOOD_DIR / "BENCHMARK_REPORT.md").write_text("\n".join(md), encoding="utf-8")

    return summary


def main() -> int:
    summary = run_oss_benchmark(write_report=True)
    print(
        f"OSS Benchmark ({summary['cases_total']} PRs): "
        f"Precision={summary['precision']:.3f} Recall={summary['recall']:.3f} "
        f"Clean_FPR={summary['clean_pr_fpr']:.3f} "
        f"(TP={summary['tp']} FP={summary['fp']} FN={summary['fn']} TN={summary['tn']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
