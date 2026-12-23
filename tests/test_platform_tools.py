"""Unit and CLI tests for OpenAPI contract_diff, cost_tracker, pr_comment, and multi-fixture quality evals."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "tools"))

from qa_toolbox import (
    build_pr_comment,
    compare_openapi_files,
    compare_openapi_specs,
    evaluate_run_budget,
    record_budget_event,
    summarize_budget_log,
)
from qa_toolbox.evals_runner import run_skill_evals


def _sample_openapi_base() -> dict:
    return {
        "openapi": "3.0.3",
        "components": {
            "schemas": {
                "OrderResponse": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string"},
                        "status": {"type": "string", "enum": ["PENDING", "PAID", "CANCELED"]},
                        "total": {"type": "integer"},
                    },
                }
            }
        },
        "paths": {
            "/orders": {
                "post": {
                    "requestBody": {
                        "required": False,
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "properties": {"currency": {"type": "string"}},
                                }
                            }
                        },
                    },
                    "responses": {
                        "201": {
                            "content": {"application/json": {"schema": {"$ref": "#/components/schemas/OrderResponse"}}}
                        }
                    },
                }
            },
            "/legacy/health": {"get": {"responses": {"200": {}}}},
        },
    }


class TestPlatformTools(unittest.TestCase):
    def test_contract_diff_flags_breaking_and_non_breaking_changes(self) -> None:
        base_spec = _sample_openapi_base()
        pr_spec = _sample_openapi_base()
        # Breaking changes: remove /legacy/health, make currency required, drop CANCELED enum, remove response field
        del pr_spec["paths"]["/legacy/health"]
        pr_spec["paths"]["/orders"]["post"]["requestBody"]["required"] = True
        pr_spec["paths"]["/orders"]["post"]["requestBody"]["content"]["application/json"]["schema"]["required"] = [
            "currency"
        ]
        pr_spec["components"]["schemas"]["OrderResponse"]["properties"]["status"]["enum"] = ["PENDING", "PAID"]
        del pr_spec["components"]["schemas"]["OrderResponse"]["properties"]["total"]
        # Non-breaking: new GET /metrics endpoint + new optional response field
        pr_spec["paths"]["/metrics"] = {"get": {"responses": {"200": {}}}}
        pr_spec["components"]["schemas"]["OrderResponse"]["properties"]["receipt_url"] = {"type": "string"}

        diff = compare_openapi_specs(base_spec, pr_spec)
        self.assertTrue(diff["breaking"])
        rules = {c["rule"] for c in diff["breaking_changes"]}
        self.assertIn("PATH_REMOVED", rules)
        self.assertIn("REQUIRED_BODY_ADDED", rules)
        self.assertIn("REQUIRED_REQUEST_FIELD_ADDED", rules)
        self.assertIn("ENUM_VALUE_REMOVED", rules)
        self.assertIn("RESPONSE_FIELD_REMOVED", rules)

        info_rules = {c["rule"] for c in diff["non_breaking_changes"]}
        self.assertIn("PATH_ADDED", info_rules)
        self.assertIn("RESPONSE_FIELD_ADDED", info_rules)

        with tempfile.TemporaryDirectory() as tmp:
            p_base = Path(tmp) / "base.json"
            p_pr = Path(tmp) / "pr.json"
            p_base.write_text(json.dumps(base_spec), encoding="utf-8")
            p_pr.write_text(json.dumps(pr_spec), encoding="utf-8")
            file_res = compare_openapi_files(p_base, p_pr)
            self.assertEqual(file_res["breaking_count"], diff["breaking_count"])

            cli_proc = subprocess.run(
                [
                    sys.executable,
                    str(REPO_ROOT / "tools" / "qa-contract-diff"),
                    "--base",
                    str(p_base),
                    "--pr",
                    str(p_pr),
                    "--fail-on-breaking",
                    "--json",
                ],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(cli_proc.returncode, 1)
            self.assertTrue(json.loads(cli_proc.stdout)["breaking"])

    def test_cost_tracker_budgets_warnings_and_jsonl_summary(self) -> None:
        ok = evaluate_run_budget(
            model="gemini-2.5-flash",
            input_tokens=4000,
            output_tokens=1000,
            duration_ms=1200,
            max_cost_usd=0.15,
            max_latency_ms=15000,
            skill="pr-test-review",
        )
        self.assertEqual(ok["status"], "OK")
        self.assertTrue(ok["within_budget"])

        warn = evaluate_run_budget(
            model="claude-sonnet-4",
            input_tokens=20000,
            output_tokens=4500,
            duration_ms=13000,
            max_cost_usd=0.15,
            max_latency_ms=15000,
        )
        self.assertEqual(warn["status"], "WARN")
        self.assertTrue(warn["within_budget"])
        self.assertGreaterEqual(len(warn["warnings"]), 1)

        exceeded = evaluate_run_budget(
            model="claude-sonnet-4",
            input_tokens=60000,
            output_tokens=10000,
            duration_ms=20000,
            max_cost_usd=0.15,
            max_latency_ms=15000,
        )
        self.assertEqual(exceeded["status"], "EXCEEDED")
        self.assertFalse(exceeded["within_budget"])

        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "budget.jsonl"
            record_budget_event(ok, log_path=log)
            record_budget_event(exceeded, log_path=log)
            summary = summarize_budget_log(log)
            self.assertEqual(summary["runs"], 2)
            self.assertEqual(summary["exceeded_runs"], 1)

            cli = subprocess.run(
                [
                    sys.executable,
                    str(REPO_ROOT / "tools" / "qa-budget"),
                    "--model",
                    "claude-sonnet-4",
                    "--input-tokens",
                    "60000",
                    "--output-tokens",
                    "10000",
                    "--duration-ms",
                    "20000",
                    "--fail-on-exceeded",
                ],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(cli.returncode, 2)
            self.assertIn("EXCEEDED", cli.stdout)

    def test_pr_comment_and_multi_fixture_quality_evals(self) -> None:
        evals = run_skill_evals(REPO_ROOT)
        self.assertTrue(evals["ok"], f"Eval failures: {evals}")
        self.assertGreaterEqual(evals["quality_evals"]["cases_total"], 4)
        self.assertEqual(
            evals["quality_evals"]["cases_passed"],
            evals["quality_evals"]["cases_total"],
        )

        md = build_pr_comment(
            diff_risk={
                "overall_risk": "CRITICAL",
                "files_changed": 3,
                "missing_test_changes": True,
                "high_risk_areas": [{"file": "src/checkout.ts", "severity": "CRITICAL", "tags": ["payments_billing"]}],
                "test_antipatterns": [{"file": "tests/e2e/a.spec.ts", "line": 4, "rule": "fixed_sleep"}],
                "secret_alerts": [],
                "recommended_skills": ["pr-test-review", "playwright-e2e"],
            },
            report_summary={"total": 10, "passed": 9, "failed": 1, "flaky": 0, "duration_ms": 5000, "failure_clusters": [{"count": 1, "signature": "TimeoutError"}]},
            contract_diff={"breaking_count": 1, "non_breaking_count": 0, "breaking_changes": [{"rule": "PATH_REMOVED", "location": "/v1/old", "message": "Removed"}]},
            budget={"status": "OK", "estimated_cost_usd": 0.0123, "total_tokens": 2500, "duration_ms": 950, "within_budget": True},
            report_url="https://vladkutsdev-max.github.io/qa/",
        )
        self.assertIn("QA Gate Summary — ACTION REQUIRED", md)
        self.assertIn("PATH_REMOVED", md)
        self.assertIn("<details>", md)
        self.assertIn("https://vladkutsdev-max.github.io/qa/", md)


if __name__ == "__main__":
    unittest.main()
