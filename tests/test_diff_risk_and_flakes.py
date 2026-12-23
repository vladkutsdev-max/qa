"""Unit tests for diff-risk analysis, anti-pattern scanning, edge-case inputs, and SQLite flake tracking."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "tools"))

from qa_toolbox import (
    VALID_CATEGORIES,
    analyze_git_diff_risk,
    generate_edge_cases,
    query_flake_history,
    record_test_run,
    scan_test_antipatterns,
)


class TestDiffRiskAndFlakes(unittest.TestCase):
    def test_generate_edge_cases(self) -> None:
        all_data = generate_edge_cases("all")
        self.assertEqual(set(all_data["vectors"].keys()), set(VALID_CATEGORIES))
        dates = generate_edge_cases("dates")
        self.assertIn("dates", dates["vectors"])
        with self.assertRaises(ValueError):
            generate_edge_cases("nonexistent")

    def test_diff_risk_and_antipattern_scanning(self) -> None:
        sample = """
        test('good', async ({ page }) => {
          await expect(page.getByRole('button')).toBeVisible();
        });
        test.skip('broken feature');
        test.skip('known issue JIRA-402');
        await page.waitForTimeout(500);
        """
        findings = scan_test_antipatterns(sample, file_path="tests/demo.spec.ts")
        rules = {f["rule"] for f in findings}
        self.assertEqual(rules, {"untracked_skip", "fixed_sleep"})
        self.assertEqual(len(findings), 2)

        diff = (REPO_ROOT / "evals" / "quality_evals" / "buggy_pr_sample.diff").read_text(encoding="utf-8")
        analysis = analyze_git_diff_risk(diff_text=diff)
        self.assertEqual(analysis["overall_risk"], "CRITICAL")
        self.assertEqual(analysis["test_files_changed"], ["tests/e2e/refund.spec.ts"])
        self.assertFalse(analysis["missing_test_changes"])

    def test_flake_tracker_classifies_regression_vs_chronic_flake(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "flakes.db"
            r1 = Path(tmp) / "r1.xml"
            r2 = Path(tmp) / "r2.xml"
            r3 = Path(tmp) / "r3.xml"

            r1.write_text(
                '<testsuite tests="3"><testcase name="t_reg"/><testcase name="t_flake"/>'
                '<testcase name="t_ok"/></testsuite>',
                encoding="utf-8",
            )
            r2.write_text(
                '<testsuite tests="3"><testcase name="t_reg"/>'
                '<testcase name="t_flake"><failure message="timeout"/></testcase>'
                '<testcase name="t_ok"/></testsuite>',
                encoding="utf-8",
            )
            r3.write_text(
                '<testsuite tests="3">'
                '<testcase name="t_reg"><failure message="500 error"/></testcase>'
                '<testcase name="t_flake"/>'
                '<testcase name="t_ok"/></testsuite>',
                encoding="utf-8",
            )

            record_test_run(r1, db_path=db, commit_sha="aaa")
            record_test_run(r2, db_path=db, commit_sha="bbb")
            record_test_run(r3, db_path=db, commit_sha="ccc")

            hist = query_flake_history(db_path=db, min_runs=3)
            by_name = {t["test_name"]: t for t in hist["tests"]}
            self.assertEqual(by_name["t_reg"]["classification"], "NEW_REGRESSION")
            self.assertEqual(by_name["t_flake"]["classification"], "CHRONIC_FLAKE")
            self.assertEqual(by_name["t_ok"]["classification"], "STABLE")


if __name__ == "__main__":
    unittest.main()
