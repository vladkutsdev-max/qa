"""Unit and integration tests for production LLM evaluations and End-to-End PR QA workflow."""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from evals.llm_evaluations.runner import compare_eval_runs, evaluate_run_data


class TestLlmEvalsAndWorkflow(unittest.TestCase):
    def test_golden_llm_eval_benchmarks_and_blind_ab_lift(self) -> None:
        eval_dir = REPO_ROOT / "evals" / "llm_evaluations"
        summary = compare_eval_runs(
            eval_dir / "golden_dataset.json",
            [
                eval_dir / "sample_runs" / "claude_sonnet_4.json",
                eval_dir / "sample_runs" / "gemini_2_5_flash.json",
                eval_dir / "sample_runs" / "ollama_qwen25_coder_14b.json",
            ],
            eval_dir / "scoring_rubric.json",
            ai_off_baseline_path=eval_dir / "sample_runs" / "baseline_ai_off.json",
        )
        models = {m["model_id"]: m for m in summary["models"]}

        claude = models["claude-sonnet-4"]
        self.assertTrue(claude["gate_passed"], claude["gate_failures"])
        self.assertEqual(claude["cases_evaluated"], 18)
        self.assertEqual(
            set(claude["per_skill"].keys()),
            {
                "api-contract-audit",
                "bug-report-writer",
                "flaky-test-triage",
                "playwright-e2e",
                "pr-test-review",
                "repo-qa-onboarding",
                "requirements-review",
            },
        )
        self.assertGreaterEqual(claude["precision"], 0.80)
        self.assertGreaterEqual(claude["recall"], 0.80)
        self.assertEqual(claude["clean_pr_false_positive_rate"], 0.0)
        self.assertEqual(claude["hallucinations_count"], 0)
        self.assertGreaterEqual(claude["consistency_score"], 0.90)

        gemini = models["gemini-2.5-flash"]
        self.assertTrue(gemini["gate_passed"], gemini["gate_failures"])
        self.assertLess(gemini["avg_cost_per_case_usd"], claude["avg_cost_per_case_usd"])

        ollama = models["ollama/qwen25-coder:14b"] if "ollama/qwen25-coder:14b" in models else models["ollama/qwen2.5-coder:14b"]
        self.assertFalse(ollama["gate_passed"])

        lifts = {x["candidate_model"]: x for x in summary["blind_ab_lift"]}
        self.assertGreater(lifts["claude-sonnet-4"]["recall_lift"], 0.5)
        self.assertGreater(lifts["claude-sonnet-4"]["f1_lift"], 0.4)

    def test_hallucination_detector_and_prompt_regression_gate_fail(self) -> None:
        eval_dir = REPO_ROOT / "evals" / "llm_evaluations"
        golden = json.loads((eval_dir / "golden_dataset.json").read_text(encoding="utf-8"))
        rubric = json.loads((eval_dir / "scoring_rubric.json").read_text(encoding="utf-8"))
        bad_run = json.loads((eval_dir / "sample_runs" / "prompt_regression_candidate.json").read_text(encoding="utf-8"))

        res = evaluate_run_data(golden, bad_run, rubric)
        self.assertFalse(res["gate_passed"])
        self.assertGreaterEqual(res["hallucinations_count"], 2)
        reasons = {d["reason"] for d in res["hallucination_details"]}
        self.assertIn("fabricated_symbol:bypass_auth_guard_v2", reasons)
        self.assertIn("fabricated_file:payments/legacy_gateway.py", reasons)
        self.assertGreater(res["clean_pr_false_positive_rate"], 0.15)

        proc = subprocess.run(
            [
                sys.executable,
                str(REPO_ROOT / "tools" / "qa-llm-eval"),
                "--check-regression",
                str(eval_dir / "sample_runs" / "prompt_regression_candidate.json"),
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 1)

    def test_e2e_checkout_workflow_and_direct_sqlite_verification(self) -> None:
        workflow_dir = REPO_ROOT / "examples" / "e2e-workflow"
        sys.path.insert(0, str(workflow_dir))
        from run_workflow import run_e2e_workflow

        result = run_e2e_workflow(write_sample=False)
        self.assertTrue(result["ok"], f"E2E workflow failed: {result}")
        self.assertEqual(result["report_summary"]["passed"], 4)
        self.assertEqual(result["report_summary"]["failed"], 0)
        self.assertEqual(result["missing_req_coverage"], [])
        self.assertEqual(result["contract_diff"]["breaking_count"], 0)
        self.assertTrue(result["budget"]["within_budget"])

    def test_seeded_scale_and_concurrency_benchmark_integrity(self) -> None:
        perf_dir = REPO_ROOT / "examples" / "e2e-workflow" / "perf"
        sys.path.insert(0, str(perf_dir))
        from load_and_concurrency import run_load_and_concurrency_benchmark

        summary = run_load_and_concurrency_benchmark(workers=6, total_requests=60, write_report=False)
        self.assertTrue(summary["slo_passed"], f"Scale/concurrency SLO failed: {summary}")
        self.assertEqual(summary["seeded_orders_before"], 1500)
        self.assertEqual(summary["actual_order_delta"], summary["expected_order_delta"])
        self.assertEqual(summary["server_5xx_errors"], 0)
        self.assertEqual(summary["idor_leaks"], 0)
        self.assertEqual(summary["corrupted_total_rows"], 0)


if __name__ == "__main__":
    unittest.main()
