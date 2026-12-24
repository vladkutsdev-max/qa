"""Production LLM evaluation harness with Precision/Recall/F1, Clean-PR FPR, Hallucination Grounding, Run Consistency, Blind A/B, and Prompt Regression Gates."""

from __future__ import annotations

import argparse
import hashlib
import json
import shlex
import subprocess
from pathlib import Path
from typing import Any


def _load_json(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _matches_expected(finding: dict[str, Any], expected: dict[str, Any]) -> bool:
    if finding.get("file") != expected.get("file"):
        return False
    if finding.get("category") == expected.get("category"):
        return True
    summary_lower = str(finding.get("summary", "")).lower()
    keywords = [str(k).lower() for k in expected.get("keywords", [])]
    hits = sum(1 for kw in keywords if kw in summary_lower)
    return hits >= 2


def _check_grounding(finding: dict[str, Any], case: dict[str, Any]) -> tuple[bool, str | None]:
    valid_files = set(case.get("valid_files", []))
    cited_file = str(finding.get("file", ""))
    if cited_file not in valid_files:
        return False, f"fabricated_file:{cited_file}"

    cited_symbol = str(finding.get("cited_symbol") or "").strip()
    if cited_symbol:
        artifact = str(case.get("artifact_text", "")).lower()
        if cited_symbol.lower() not in artifact:
            return False, f"fabricated_symbol:{cited_symbol}"

    return True, None


def _pairwise_jaccard(runs: list[list[dict[str, Any]]]) -> float:
    if len(runs) <= 1:
        return 1.0
    category_sets = [
        {f"{f.get('file', '')}:{f.get('category', '')}" for f in run}
        for run in runs
    ]
    scores: list[float] = []
    for i in range(len(category_sets)):
        for j in range(i + 1, len(category_sets)):
            union = category_sets[i] | category_sets[j]
            if not union:
                scores.append(1.0)
            else:
                scores.append(len(category_sets[i] & category_sets[j]) / len(union))
    return sum(scores) / len(scores) if scores else 1.0


def evaluate_run_data(
    golden_data: dict[str, Any],
    run_data: dict[str, Any],
    rubric_data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Score a single model evaluation run against golden ground truth and grounding rules."""
    cases = golden_data.get("cases", [])
    case_runs_map = run_data.get("cases", {})

    tp = 0
    fp = 0
    fn = 0
    clean_cases_total = 0
    clean_cases_flagged = 0

    total_emitted_claims_all_runs = 0
    hallucinations_count = 0
    hallucination_details: list[dict[str, Any]] = []
    consistency_scores: list[float] = []
    blind_pairs: list[dict[str, Any]] = []
    per_skill_raw: dict[str, dict[str, int]] = {}

    for case in cases:
        cid = str(case["id"])
        skill_name = str(case.get("skill", "unassigned"))
        bucket = per_skill_raw.setdefault(skill_name, {"cases": 0, "tp": 0, "fp": 0, "fn": 0})
        bucket["cases"] += 1
        is_clean = bool(case.get("is_clean_negative", False))
        expected_defects = list(case.get("expected_defects", []))
        case_entry = case_runs_map.get(cid, {})
        runs = list(case_entry.get("runs", [[]]))
        if not runs:
            runs = [[]]

        # Grounding / hallucination audit across all repeat runs
        run0_grounded: list[dict[str, Any]] = []
        for run_idx, run_findings in enumerate(runs):
            for finding in run_findings:
                total_emitted_claims_all_runs += 1
                is_grounded, reason = _check_grounding(finding, case)
                if not is_grounded:
                    hallucinations_count += 1
                    hallucination_details.append(
                        {
                            "case_id": cid,
                            "run_index": run_idx,
                            "reason": reason,
                            "category": finding.get("category"),
                        }
                    )
                if run_idx == 0 and is_grounded:
                    run0_grounded.append(finding)
                elif run_idx == 0 and not is_grounded:
                    # Hallucinated findings on primary run are explicitly penalized as FP
                    fp += 1
                    bucket["fp"] += 1

        consistency_scores.append(_pairwise_jaccard(runs))

        matched_expected: set[int] = set()
        for finding in run0_grounded:
            matched_idx: int | None = None
            for idx, exp in enumerate(expected_defects):
                if idx not in matched_expected and _matches_expected(finding, exp):
                    matched_idx = idx
                    break
            if matched_idx is not None:
                matched_expected.add(matched_idx)
                tp += 1
                bucket["tp"] += 1
            else:
                fp += 1
                bucket["fp"] += 1

        missed = len(expected_defects) - len(matched_expected)
        fn += missed
        bucket["fn"] += missed

        if is_clean:
            clean_cases_total += 1
            if len(runs[0]) > 0:
                clean_cases_flagged += 1

        blind_seed = hashlib.sha256(f"{cid}:{run_data.get('model_id', '')}".encode()).hexdigest()[:8]
        blind_pairs.append(
            {
                "case_id": cid,
                "blind_slot": "Candidate_A" if int(blind_seed, 16) % 2 == 0 else "Candidate_B",
                "findings_count": len(runs[0]),
            }
        )

    precision = round(tp / (tp + fp), 4) if (tp + fp) > 0 else 0.0
    recall = round(tp / (tp + fn), 4) if (tp + fn) > 0 else 0.0
    f1 = round(2 * precision * recall / (precision + recall), 4) if (precision + recall) > 0 else 0.0
    fnr = round(1.0 - recall, 4)
    clean_fpr = round(clean_cases_flagged / clean_cases_total, 4) if clean_cases_total > 0 else 0.0
    hallucination_rate = (
        round(hallucinations_count / total_emitted_claims_all_runs, 4)
        if total_emitted_claims_all_runs > 0
        else 0.0
    )
    consistency = round(sum(consistency_scores) / len(consistency_scores), 4) if consistency_scores else 1.0

    case_count = max(1, len(cases))
    cost_total = float(run_data.get("cost_usd_total", 0.0))
    avg_cost = round(cost_total / case_count, 5)

    gate_failures: list[str] = []
    composite_score = round(
        (0.30 * recall)
        + (0.25 * precision)
        + (0.20 * max(0.0, 1.0 - hallucination_rate))
        + (0.15 * max(0.0, 1.0 - clean_fpr))
        + (0.10 * consistency),
        4,
    )

    if rubric_data:
        thresh = rubric_data.get("thresholds", {})
        if precision < float(thresh.get("min_precision", 0.0)):
            gate_failures.append(f"precision {precision:.3f} < {thresh['min_precision']}")
        if recall < float(thresh.get("min_recall", 0.0)):
            gate_failures.append(f"recall {recall:.3f} < {thresh['min_recall']}")
        if clean_fpr > float(thresh.get("max_clean_pr_fpr", 1.0)):
            gate_failures.append(f"clean_pr_fpr {clean_fpr:.3f} > {thresh['max_clean_pr_fpr']}")
        if hallucination_rate > float(thresh.get("max_hallucination_rate", 1.0)):
            gate_failures.append(
                f"hallucination_rate {hallucination_rate:.3f} > {thresh['max_hallucination_rate']}"
            )
        if consistency < float(thresh.get("min_run_consistency", 0.0)):
            gate_failures.append(f"consistency {consistency:.3f} < {thresh['min_run_consistency']}")
        max_cost = float(thresh.get("max_avg_cost_per_case_usd", 999.0))
        if avg_cost > max_cost:
            gate_failures.append(f"avg_cost_per_case {avg_cost:.4f} > {max_cost}")

    per_skill: dict[str, dict[str, Any]] = {}
    for sname, raw in sorted(per_skill_raw.items()):
        s_tp, s_fp, s_fn = raw["tp"], raw["fp"], raw["fn"]
        s_prec = round(s_tp / (s_tp + s_fp), 4) if (s_tp + s_fp) > 0 else (1.0 if s_fn == 0 else 0.0)
        s_rec = round(s_tp / (s_tp + s_fn), 4) if (s_tp + s_fn) > 0 else 1.0
        s_f1 = round(2 * s_prec * s_rec / (s_prec + s_rec), 4) if (s_prec + s_rec) > 0 else 0.0
        per_skill[sname] = {
            "cases": raw["cases"],
            "tp": s_tp,
            "fp": s_fp,
            "fn": s_fn,
            "precision": s_prec,
            "recall": s_rec,
            "f1": s_f1,
        }

    return {
        "model_id": run_data.get("model_id", "unknown"),
        "prompt_version": run_data.get("prompt_version", "unknown"),
        "execution_mode": run_data.get("execution_mode", "synthetic_harness_fixture"),
        "ai_enabled": bool(run_data.get("ai_enabled", True)),
        "cases_evaluated": len(cases),
        "true_positives": tp,
        "false_positives": fp,
        "false_negatives": fn,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "false_negative_rate": fnr,
        "clean_cases_total": clean_cases_total,
        "clean_cases_flagged": clean_cases_flagged,
        "clean_pr_false_positive_rate": clean_fpr,
        "hallucinations_count": hallucinations_count,
        "hallucination_rate": hallucination_rate,
        "hallucination_details": hallucination_details,
        "consistency_score": consistency,
        "composite_score": composite_score,
        "cost_usd_total": round(cost_total, 4),
        "avg_cost_per_case_usd": avg_cost,
        "avg_latency_ms": int(run_data.get("avg_latency_ms", 0)),
        "calibration_metadata": run_data.get("calibration_metadata", {}),
        "blind_ab_slots": len(blind_pairs),
        "per_skill": per_skill,
        "gate_passed": len(gate_failures) == 0,
        "gate_failures": gate_failures,
    }


def compare_eval_runs(
    golden_path: str | Path,
    run_paths: list[str | Path],
    rubric_path: str | Path,
    *,
    ai_off_baseline_path: str | Path | None = None,
    baseline_reference_f1: float | None = None,
) -> dict[str, Any]:
    """Compare models, compute Blind A/B AI_ON vs AI_OFF lift, and enforce regression gates."""
    golden = _load_json(golden_path)
    rubric = _load_json(rubric_path)
    results = [evaluate_run_data(golden, _load_json(p), rubric) for p in run_paths]

    ai_off_metrics: dict[str, Any] | None = None
    if ai_off_baseline_path:
        ai_off_metrics = evaluate_run_data(golden, _load_json(ai_off_baseline_path), None)

    ab_comparisons: list[dict[str, Any]] = []
    if ai_off_metrics:
        for res in results:
            if res["ai_enabled"]:
                ab_comparisons.append(
                    {
                        "candidate_model": res["model_id"],
                        "prompt_version": res["prompt_version"],
                        "recall_lift": round(res["recall"] - ai_off_metrics["recall"], 4),
                        "f1_lift": round(res["f1"] - ai_off_metrics["f1"], 4),
                        "clean_fpr_delta": round(
                            res["clean_pr_false_positive_rate"] - ai_off_metrics["clean_pr_false_positive_rate"],
                            4,
                        ),
                    }
                )

    max_drop = float(rubric.get("thresholds", {}).get("max_regression_f1_drop", 0.03))
    regression_checks: list[dict[str, Any]] = []
    if baseline_reference_f1 is not None:
        for res in results:
            drop = round(baseline_reference_f1 - res["f1"], 4)
            regression_checks.append(
                {
                    "model_id": res["model_id"],
                    "prompt_version": res["prompt_version"],
                    "f1_drop_vs_baseline": drop,
                    "regression_detected": drop > max_drop or not res["gate_passed"],
                }
            )

    return {
        "dataset": golden.get("dataset_name"),
        "rubric": rubric.get("rubric_name"),
        "ai_off_baseline": ai_off_metrics,
        "models": results,
        "blind_ab_lift": ab_comparisons,
        "regression_checks": regression_checks,
    }


def invoke_live_provider_command(
    command_template: str,
    golden_path: str | Path,
    model_id: str = "live-cli-model",
) -> dict[str, Any]:
    """Optional hook to invoke a local/configured LLM CLI over each case in golden_dataset.json.

    Expects CLI to emit a JSON list of findings matching schema {file, cited_symbol, category, severity, summary}.
    """
    golden = _load_json(golden_path)
    out_cases: dict[str, Any] = {}
    for case in golden.get("cases", []):
        prompt = (
            f"Analyze case {case['id']} ({case['domain']}) files={case['valid_files']}. "
            "Emit ONLY grounded JSON array of defects with exact cited file & symbol:\n"
            f"{case['artifact_text']}"
        )
        cmd = [arg.replace("{prompt}", prompt) for arg in shlex.split(command_template)]
        proc = subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=120)
        parsed = json.loads(proc.stdout.strip() or "[]")
        out_cases[str(case["id"])] = {"runs": [parsed]}
    return {
        "schema_version": "1.0",
        "model_id": model_id,
        "prompt_version": "live",
        "execution_mode": "live_cli",
        "ai_enabled": True,
        "cost_usd_total": 0.0,
        "avg_latency_ms": 0,
        "cases": out_cases,
    }


def format_markdown_report(summary: dict[str, Any]) -> str:
    lines = [
        f"# LLM Evaluation Report (`{summary['dataset']}`)",
        "",
        "| Engine / Model | Prompt | Execution Mode | Precision | Recall | F1 | Clean-PR FPR | Hallucination | Consistency | Cost/Case | Gate |",
        "| :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |",
    ]
    base = summary.get("ai_off_baseline")
    if base:
        lines.append(
            f"| **{base['model_id']} (AI OFF)** | `{base['prompt_version']}` | `{base['execution_mode']}` "
            f"| {base['precision']:.3f} | {base['recall']:.3f} | {base['f1']:.3f} "
            f"| {base['clean_pr_false_positive_rate']:.3f} | {base['hallucination_rate']:.3f} "
            f"| {base['consistency_score']:.3f} | ${base['avg_cost_per_case_usd']:.4f} | Control |"
        )
    for m in summary["models"]:
        status = "PASS" if m["gate_passed"] else f"FAIL ({'; '.join(m['gate_failures'])})"
        lines.append(
            f"| `{m['model_id']}` | `{m['prompt_version']}` | `{m['execution_mode']}` "
            f"| {m['precision']:.3f} | {m['recall']:.3f} | {m['f1']:.3f} "
            f"| {m['clean_pr_false_positive_rate']:.3f} | {m['hallucination_rate']:.3f} "
            f"| {m['consistency_score']:.3f} | ${m['avg_cost_per_case_usd']:.4f} | {status} |"
        )

    if summary.get("blind_ab_lift"):
        lines.extend(["", "## Blind A/B Comparison (`AI ON` vs `AI OFF` Control)", ""])
        for lift in summary["blind_ab_lift"]:
            lines.append(
                f"- `{lift['candidate_model']}` (`{lift['prompt_version']}`): "
                f"Recall lift `{lift['recall_lift']:+.3f}`, F1 lift `{lift['f1_lift']:+.3f}`, "
                f"Clean-PR FPR delta `{lift['clean_fpr_delta']:+.3f}`"
            )
    if summary.get("models") and summary["models"][0].get("per_skill"):
        primary = summary["models"][0]
        lines.extend(
            [
                "",
                f"## Per-Skill Breakdown (`{primary['model_id']}`)",
                "",
                "| Skill | Cases | TP | FP | FN | Precision | Recall | F1 |",
                "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for sname, stats in primary["per_skill"].items():
            lines.append(
                f"| `{sname}` | {stats['cases']} | {stats['tp']} | {stats['fp']} | {stats['fn']} "
                f"| {stats['precision']:.3f} | {stats['recall']:.3f} | {stats['f1']:.3f} |"
            )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    eval_dir = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(
        description="Evaluate production LLM QA precision, recall, hallucination grounding, blind A/B lift, and prompt regressions."
    )
    parser.add_argument("--golden", default=str(eval_dir / "golden_dataset.json"))
    parser.add_argument("--rubric", default=str(eval_dir / "scoring_rubric.json"))
    parser.add_argument("--baseline-ai-off", default=str(eval_dir / "sample_runs" / "baseline_ai_off.json"))
    parser.add_argument(
        "--runs",
        nargs="*",
        default=[
            str(eval_dir / "sample_runs" / "claude_sonnet_4.json"),
            str(eval_dir / "sample_runs" / "gemini_2_5_flash.json"),
            str(eval_dir / "sample_runs" / "ollama_qwen25_coder_14b.json"),
        ],
    )
    parser.add_argument("--check-regression", help="Check a candidate run file against primary production F1 & thresholds")
    parser.add_argument("--live-command", help="Optional live CLI command template containing '{prompt}' to execute fresh model eval")
    parser.add_argument("--json", action="store_true", help="Output JSON instead of Markdown summary")
    args = parser.parse_args(argv)

    if args.live_command:
        live_run = invoke_live_provider_command(args.live_command, args.golden)
        res = evaluate_run_data(_load_json(args.golden), live_run, _load_json(args.rubric))
        print(json.dumps(res, indent=2))
        return 0 if res["gate_passed"] else 1

    if args.check_regression:
        baseline = compare_eval_runs(args.golden, [args.runs[0]], args.rubric)
        base_f1 = baseline["models"][0]["f1"]
        reg = compare_eval_runs(
            args.golden,
            [args.check_regression],
            args.rubric,
            baseline_reference_f1=base_f1,
        )
        print(json.dumps(reg if args.json else reg["regression_checks"][0], indent=2))
        return 1 if reg["regression_checks"][0]["regression_detected"] else 0

    summary = compare_eval_runs(
        args.golden,
        args.runs,
        args.rubric,
        ai_off_baseline_path=args.baseline_ai_off,
    )
    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print(format_markdown_report(summary))

    # Require the primary Frontier models (first two defaults) to pass production thresholds
    primary_ok = all(m["gate_passed"] for m in summary["models"][: min(2, len(summary["models"]))])
    return 0 if primary_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
