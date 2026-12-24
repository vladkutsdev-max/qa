"""Unit tests for Python AST diff_risk checks, blocking/advisory split, library API, and action.yml."""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "tools"))

from qa_toolbox import analyze_diff_risk, check_contract_diff, sanitize_har, summarize_report
from qa_toolbox.diff_risk import scan_test_antipatterns


class TestAstAndPublicApi(unittest.TestCase):
    def test_ast_suppresses_comments_and_docstrings_while_catching_real_calls(self) -> None:
        clean_py_test = '''"""Reminder: never call time.sleep(5) in Playwright/pytest specs."""
# Bad example: cursor.execute(f"SELECT * FROM users WHERE id = {uid}")
def test_docstrings_do_not_false_positive():
    note = "Avoid time.sleep(10) and subprocess.run('ls', shell=True)"
    assert "sleep" in note
'''
        self.assertEqual(scan_test_antipatterns(clean_py_test, file_path="tests/test_notes.py"), [])

        clean_diff = (
            "diff --git a/tests/test_clean_doc.py b/tests/test_clean_doc.py\n"
            "+++ b/tests/test_clean_doc.py\n"
            + "\n".join(f"+{line}" for line in clean_py_test.splitlines())
            + "\n"
        )
        res_clean = analyze_diff_risk(diff_text=clean_diff)
        self.assertEqual(res_clean["blocking_findings"], [])

        bad_diff = (
            "diff --git a/api/admin.py b/api/admin.py\n"
            "+++ b/api/admin.py\n"
            "+@router.get('/users')\n"
            "+def find(cursor, uid: str):\n"
            "+    subprocess.run(f'id {uid}', shell=True)\n"
            "+    return cursor.execute(f'SELECT * FROM users WHERE id = {uid}')\n"
            "diff --git a/checkout/pricing.py b/checkout/pricing.py\n"
            "+++ b/checkout/pricing.py\n"
            "+def calc(subtotal):\n"
            "+    return round(subtotal * 1.08, 2)\n"
            "diff --git a/tests/test_slow.py b/tests/test_slow.py\n"
            "+++ b/tests/test_slow.py\n"
            "+def test_bad():\n"
            "+    time.sleep(2)\n"
        )
        res_bad = analyze_diff_risk(diff_text=bad_diff)
        self.assertEqual(res_bad["overall_risk"], "CRITICAL")

        blocking_rules = {(f["rule"], f["confidence"]) for f in res_bad["blocking_findings"]}
        self.assertIn(("sql_injection_ast", "ast"), blocking_rules)
        self.assertIn(("shell_injection_ast", "ast"), blocking_rules)
        self.assertIn(("fixed_sleep", "ast"), blocking_rules)

        advisory_rules = {(f["rule"], f["confidence"]) for f in res_bad["advisory_findings"]}
        self.assertIn(("api_contract_ast", "ast"), advisory_rules)
        self.assertIn(("billing_float_ast", "ast"), advisory_rules)

    def test_top_level_python_api_and_cli_fail_on_blocking(self) -> None:
        contract = check_contract_diff(
            {"paths": {"/health": {"get": {"responses": {"200": {}}}}}},
            {"paths": {}},
        )
        self.assertTrue(contract["breaking"])

        cleaned, stats = sanitize_har({"log": {"entries": []}})
        self.assertEqual(stats["entries_processed"], 0)
        self.assertIsInstance(cleaned, dict)
        self.assertTrue(callable(summarize_report))

        proc = subprocess.run(
            [
                sys.executable,
                str(REPO_ROOT / "tools" / "qa-diff-risk"),
                "--diff-file",
                str(REPO_ROOT / "evals" / "quality_evals" / "secret_leak_skip_sample.diff"),
                "--fail-on-blocking",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 1, proc.stderr)
        self.assertIn("[BLOCKING:", proc.stdout)

    def test_root_action_yml_valid_and_complete(self) -> None:
        action_text = (REPO_ROOT / "action.yml").read_text(encoding="utf-8")
        self.assertIn("using: \"composite\"", action_text)
        self.assertIn("qa-diff-risk", action_text)
        self.assertIn("qa-contract-diff", action_text)
        self.assertIn("qa-pr-comment", action_text)
        self.assertIn("fail-on-blocking", action_text)
        schema = json.loads((REPO_ROOT / "schemas" / "diff_risk.schema.json").read_text(encoding="utf-8"))
        self.assertIn("blocking_findings", schema["required"])
        self.assertIn("advisory_findings", schema["required"])

    def test_oss_8pr_dogfood_benchmark_and_per_skill_evals(self) -> None:
        dogfood_dir = REPO_ROOT / "examples" / "external-dogfood"
        sys.path.insert(0, str(dogfood_dir))
        from run_oss_benchmark import run_oss_benchmark

        bench = run_oss_benchmark(write_report=False)
        self.assertEqual(bench["cases_total"], 8)
        rows = {r["id"]: r for r in bench["rows"]}
        # pytest#15707 modifies AUTHORS and must NOT trigger false auth_rbac alert
        self.assertEqual(rows["OSS-07"]["outcome"], "TN")
        self.assertNotIn("auth_rbac", rows["OSS-07"]["actual_tags"])

        # Both snake_case and camelCase author paths must stay free of auth_rbac FPs
        author_diff = (
            "diff --git a/models/author_bio.py b/models/author_bio.py\n+++ b/models/author_bio.py\n+x = 1\n"
            "diff --git a/models/authorBio.ts b/models/authorBio.ts\n+++ b/models/authorBio.ts\n+export const y = 1;\n"
        )
        author_res = analyze_diff_risk(diff_text=author_diff)
        self.assertEqual(author_res["high_risk_areas"], [])
        # fastapi#17000 router and httpx#3699 auth PRs caught as TP
        self.assertEqual(rows["OSS-01"]["outcome"], "TP")
        self.assertEqual(rows["OSS-02"]["outcome"], "TP")

        sys.path.insert(0, str(REPO_ROOT))
        from evals.llm_evaluations.runner import evaluate_run_data

        eval_dir = REPO_ROOT / "evals" / "llm_evaluations"
        res = evaluate_run_data(
            json.loads((eval_dir / "golden_dataset.json").read_text(encoding="utf-8")),
            json.loads((eval_dir / "sample_runs" / "claude_sonnet_4.json").read_text(encoding="utf-8")),
            json.loads((eval_dir / "scoring_rubric.json").read_text(encoding="utf-8")),
        )
        self.assertIn("pr-test-review", res["per_skill"])
        self.assertIn("requirements-review", res["per_skill"])
        self.assertLess(res["per_skill"]["requirements-review"]["f1"], res["per_skill"]["pr-test-review"]["f1"])


if __name__ == "__main__":
    unittest.main()
