"""Unit tests for JUnit XML and Playwright JSON report summarization and clustering."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "tools"))

from qa_toolbox import format_markdown_summary, summarize_report


class TestReportSummarizer(unittest.TestCase):
    def test_junit_xml_summary_and_failure_clustering(self) -> None:
        xml_content = """<?xml version="1.0" encoding="UTF-8"?>
<testsuites>
  <testsuite name="api" tests="4" time="3.5">
    <testcase classname="tests.auth" name="test_login_ok" time="0.4"/>
    <testcase classname="tests.orders" name="test_order_1" time="1.2">
      <failure message="TimeoutError: locator #checkout-btn failed after 5000ms for order 11111111-2222-3333-4444-555555555555"/>
    </testcase>
    <testcase classname="tests.orders" name="test_order_2" time="1.5">
      <failure message="TimeoutError: locator #checkout-btn failed after 5000ms for order 99999999-aaaa-bbbb-cccc-dddddddddddd"/>
    </testcase>
    <testcase classname="tests.billing" name="test_refund_skip" time="0.01">
      <skipped message="waiting on sandbox key"/>
    </testcase>
  </testsuite>
</testsuites>
"""
        with tempfile.TemporaryDirectory() as tmp:
            xml_path = Path(tmp) / "junit.xml"
            xml_path.write_text(xml_content, encoding="utf-8")
            summary = summarize_report(xml_path)

            self.assertEqual(summary["format"], "junit-xml")
            self.assertEqual(summary["total"], 4)
            self.assertEqual(summary["passed"], 1)
            self.assertEqual(summary["failed"], 2)
            self.assertEqual(summary["skipped"], 1)
            self.assertEqual(len(summary["failure_clusters"]), 1)
            self.assertEqual(summary["failure_clusters"][0]["count"], 2)

            md = format_markdown_summary(summary)
            self.assertIn("Test Summary (FAIL)", md)
            self.assertIn("Failure Clusters", md)

    def test_playwright_json_summary(self) -> None:
        pw_report = {
            "stats": {"duration": 4200},
            "suites": [
                {
                    "title": "auth.spec.ts",
                    "specs": [
                        {
                            "title": "logs in cleanly",
                            "tests": [
                                {
                                    "projectName": "chromium",
                                    "status": "expected",
                                    "results": [{"status": "passed", "duration": 800}],
                                }
                            ],
                        },
                        {
                            "title": "handles flaky toast",
                            "tests": [
                                {
                                    "projectName": "chromium",
                                    "status": "flaky",
                                    "results": [
                                        {"status": "failed", "duration": 900},
                                        {"status": "passed", "duration": 700},
                                    ],
                                }
                            ],
                        },
                        {
                            "title": "shows 403 banner",
                            "tests": [
                                {
                                    "projectName": "chromium",
                                    "status": "unexpected",
                                    "results": [
                                        {
                                            "status": "failed",
                                            "duration": 1800,
                                            "error": {"message": "Expected banner text 'Forbidden'"},
                                        }
                                    ],
                                }
                            ],
                        },
                    ],
                }
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            json_path = Path(tmp) / "results.json"
            json_path.write_text(json.dumps(pw_report), encoding="utf-8")
            summary = summarize_report(json_path)

            self.assertEqual(summary["format"], "playwright-json")
            self.assertEqual(summary["total"], 3)
            self.assertEqual(summary["passed"], 1)
            self.assertEqual(summary["flaky"], 1)
            self.assertEqual(summary["failed"], 1)
            self.assertEqual(summary["duration_ms"], 4200.0)


if __name__ == "__main__":
    unittest.main()
