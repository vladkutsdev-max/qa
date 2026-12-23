"""Unit, MCP stdio integration, and repo integrity tests for the QA toolkit."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "tools"))
sys.path.insert(0, str(REPO_ROOT / "hooks"))

from qa_guard import process_hook_event  # noqa: E402
from qa_toolbox import (  # noqa: E402
    VALID_CATEGORIES,
    analyze_git_diff_risk,
    detect_project_profile,
    format_markdown_summary,
    generate_edge_cases,
    inspect_har,
    query_flake_history,
    record_test_run,
    run_doctor,
    sanitize_har,
    scan_test_antipatterns,
    summarize_report,
    validate_skills_dir,
)
from qa_toolbox.evals_runner import run_skill_evals  # noqa: E402

SAMPLE_JWT = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dozjgNryP4J3jVmNHl0w5N_XgL0n3I9PlFUP0THsR8U"


def _sample_har() -> dict:
    return {
        "log": {
            "version": "1.2",
            "entries": [
                {
                    "time": 1250.5,
                    "request": {
                        "method": "POST",
                        "url": f"https://api.example.test/v1/login?api_key=secret123&next=/home&token={SAMPLE_JWT}",
                        "headers": [
                            {"name": "Authorization", "value": f"Bearer {SAMPLE_JWT}"},
                            {"name": "Cookie", "value": "sid=abc999"},
                            {"name": "Content-Type", "value": "application/json"},
                        ],
                        "cookies": [{"name": "sid", "value": "abc999"}],
                        "queryString": [
                            {"name": "api_key", "value": "secret123"},
                            {"name": "next", "value": "/home"},
                        ],
                        "postData": {
                            "mimeType": "application/json",
                            "text": json.dumps(
                                {
                                    "email": "qa@example.test",
                                    "password": "super-secret-password",
                                    "custom_pin": "9876",
                                }
                            ),
                        },
                    },
                    "response": {
                        "status": 500,
                        "statusText": "Internal Server Error",
                        "headers": [{"name": "Set-Cookie", "value": "sid=new_cookie; HttpOnly"}],
                        "cookies": [{"name": "sid", "value": "new_cookie"}],
                        "content": {
                            "text": json.dumps(
                                {
                                    "error": "auth_failed",
                                    "access_token": SAMPLE_JWT,
                                    "debug_secret": "leak",
                                }
                            )
                        },
                    },
                },
                {
                    "time": 120.0,
                    "request": {
                        "method": "GET",
                        "url": "http://cdn.insecure.example/script.js",
                        "headers": [],
                        "cookies": [],
                        "queryString": [],
                    },
                    "response": {
                        "status": 200,
                        "statusText": "OK",
                        "headers": [],
                        "cookies": [],
                        "content": {"text": "console.log('ok');"},
                    },
                },
            ],
        }
    }


class TestHarTools(unittest.TestCase):
    def test_sanitize_har_redacts_secrets_and_preserves_input(self) -> None:
        raw = _sample_har()
        cleaned, stats = sanitize_har(raw, extra_sensitive_keys=["custom_pin"])

        # Input must remain untouched
        self.assertIn("super-secret-password", raw["log"]["entries"][0]["request"]["postData"]["text"])

        entry0 = cleaned["log"]["entries"][0]
        req_headers = {h["name"]: h["value"] for h in entry0["request"]["headers"]}
        self.assertEqual(req_headers["Authorization"], "[REDACTED]")
        self.assertEqual(req_headers["Cookie"], "[REDACTED]")
        self.assertEqual(req_headers["Content-Type"], "application/json")

        self.assertEqual(entry0["request"]["cookies"][0]["value"], "[REDACTED]")
        self.assertEqual(entry0["response"]["cookies"][0]["value"], "[REDACTED]")
        self.assertNotIn("secret123", entry0["request"]["url"])
        self.assertNotIn(SAMPLE_JWT, entry0["request"]["url"])
        self.assertIn("next=%2Fhome", entry0["request"]["url"])

        req_body = json.loads(entry0["request"]["postData"]["text"])
        self.assertEqual(req_body["email"], "qa@example.test")
        self.assertEqual(req_body["password"], "[REDACTED]")
        self.assertEqual(req_body["custom_pin"], "[REDACTED]")

        resp_body = json.loads(entry0["response"]["content"]["text"])
        self.assertEqual(resp_body["access_token"], "[REDACTED]")
        self.assertGreater(stats["headers_redacted"], 0)
        self.assertGreater(stats["body_fields_redacted"], 0)

    def test_inspect_har_surfaces_errors_slow_mixed_and_leaks(self) -> None:
        raw = _sample_har()
        report = inspect_har(raw, slow_ms=1000.0)
        self.assertEqual(report["total_entries"], 2)
        self.assertEqual(len(report["http_errors"]), 1)
        self.assertEqual(report["http_errors"][0]["status"], 500)
        self.assertEqual(len(report["slow_requests"]), 1)
        self.assertEqual(len(report["mixed_content"]), 1)
        self.assertGreaterEqual(len(report["potential_leaks"]), 2)
        # Ensure query secret wasn't echoed unredacted in inspection report URL
        self.assertNotIn("secret123", report["http_errors"][0]["url"])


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


class TestEdgeCasesAndSkillsLint(unittest.TestCase):
    def test_generate_edge_cases(self) -> None:
        all_data = generate_edge_cases("all")
        self.assertEqual(set(all_data["vectors"].keys()), set(VALID_CATEGORIES))
        dates = generate_edge_cases("dates")
        self.assertIn("dates", dates["vectors"])
        with self.assertRaises(ValueError):
            generate_edge_cases("nonexistent")

    def test_repo_skills_pass_validation(self) -> None:
        report = validate_skills_dir(REPO_ROOT / "skills")
        self.assertTrue(report["valid"], f"Skill validation errors: {report['errors']}")
        self.assertGreaterEqual(report["skills_checked"], 6)

    def test_skills_validator_catches_spec_violations(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "Bad_Skill"
            bad.mkdir()
            (bad / "SKILL.md").write_text(
                "---\nname: bad--name\ndescription: ''\n---\nSee [missing](references/missing.md)\n",
                encoding="utf-8",
            )
            report = validate_skills_dir(tmp)
            self.assertFalse(report["valid"])
            joined = "\n".join(report["errors"])
            self.assertIn("invalid 'name'", joined)
            self.assertIn("must match directory name", joined)
            self.assertIn("missing required non-empty 'description'", joined)
            self.assertIn("broken relative link", joined)


class TestMcpStdioServer(unittest.TestCase):
    def test_mcp_stdio_roundtrip(self) -> None:
        server_path = REPO_ROOT / "mcp" / "servers" / "qa-toolbox-mcp" / "server.py"
        requests = [
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-11-25",
                    "capabilities": {},
                    "clientInfo": {"name": "unittest", "version": "0.1.0"},
                },
            },
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "ping"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/list"},
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {"name": "generate_edge_case_inputs", "arguments": {"category": "emails"}},
            },
            {
                "jsonrpc": "2.0",
                "id": 5,
                "method": "tools/call",
                "params": {"name": "validate_agent_skills", "arguments": {}},
            },
            {
                "jsonrpc": "2.0",
                "id": 6,
                "method": "tools/call",
                "params": {"name": "summarize_test_report", "arguments": {"report_path": "/no/such/file.xml"}},
            },
            {"jsonrpc": "2.0", "id": 7, "method": "unknown/method"},
        ]

        stdin_payload = "\n".join(json.dumps(req) for req in requests) + "\n"
        stdin_payload += "{not-valid-json}\n"

        proc = subprocess.run(
            [sys.executable, str(server_path)],
            input=stdin_payload,
            text=True,
            capture_output=True,
            timeout=15,
            check=True,
        )
        self.assertEqual(proc.stderr, "")

        responses = [json.loads(line) for line in proc.stdout.strip().splitlines()]
        # 7 requests with id + 1 parse error = 8 responses (notification emits nothing)
        self.assertEqual(len(responses), 8)

        by_id = {resp["id"]: resp for resp in responses}
        self.assertEqual(by_id[1]["result"]["protocolVersion"], "2025-11-25")
        self.assertEqual(by_id[1]["result"]["serverInfo"]["name"], "qa-toolbox-mcp")
        self.assertEqual(by_id[2]["result"], {})

        tool_names = {t["name"] for t in by_id[3]["result"]["tools"]}
        self.assertEqual(
            tool_names,
            {
                "summarize_test_report",
                "sanitize_har_file",
                "inspect_har_errors",
                "generate_edge_case_inputs",
                "validate_agent_skills",
                "analyze_git_diff_risk",
                "track_flaky_tests",
                "validate_qa_output",
                "record_traceability_link",
            },
        )

        edge_res = by_id[4]["result"]
        self.assertFalse(edge_res["isError"])
        self.assertIn("plus-addressing", edge_res["content"][0]["text"])

        skills_res = json.loads(by_id[5]["result"]["content"][0]["text"])
        self.assertTrue(skills_res["valid"])

        missing_file_res = by_id[6]["result"]
        self.assertTrue(missing_file_res["isError"])

        self.assertEqual(by_id[7]["error"]["code"], -32601)
        self.assertEqual(by_id[None]["error"]["code"], -32700)

    def test_mcp_new_tools_and_plugin_wrapper(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            xml_path = Path(tmp) / "run.xml"
            xml_path.write_text(
                '<testsuite tests="1" time="0.5"><testcase name="test_checkout" time="0.5"/></testsuite>',
                encoding="utf-8",
            )
            db_path = Path(tmp) / "history.db"
            reqs = [
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "tools/call",
                    "params": {
                        "name": "analyze_git_diff_risk",
                        "arguments": {
                            "diff_text": (
                                "diff --git a/src/auth/login.ts b/src/auth/login.ts\n"
                                "+++ b/src/auth/login.ts\n"
                                "+export const ok = true;\n"
                            )
                        },
                    },
                },
                {
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": "tools/call",
                    "params": {
                        "name": "track_flaky_tests",
                        "arguments": {
                            "report_path": str(xml_path),
                            "db_path": str(db_path),
                            "min_runs": 1,
                        },
                    },
                },
            ]
            # Test launching via mcp_config.json Python runner with PLUGIN_ROOT unset from REPO_ROOT
            mcp_cfg = json.loads((REPO_ROOT / "mcp_config.json").read_text(encoding="utf-8"))
            cmd_info = mcp_cfg["mcpServers"]["qa-toolbox"]
            py_cmd = shutil.which(cmd_info["command"]) or sys.executable
            proc = subprocess.run(
                [py_cmd, *cmd_info["args"]],
                cwd=str(REPO_ROOT),
                input="\n".join(json.dumps(r) for r in reqs) + "\n",
                text=True,
                capture_output=True,
                timeout=15,
                check=True,
            )
            resps = [json.loads(line) for line in proc.stdout.strip().splitlines()]
            diff_out = json.loads(resps[0]["result"]["content"][0]["text"])
            self.assertEqual(diff_out["overall_risk"], "CRITICAL")
            self.assertTrue(diff_out["missing_test_changes"])

            flake_out = json.loads(resps[1]["result"]["content"][0]["text"])
            self.assertEqual(flake_out["ingested"]["records_ingested"], 1)
            self.assertEqual(flake_out["history"]["tests"][0]["classification"], "STABLE")


class TestDiffRiskFlakesHooksAndEvals(unittest.TestCase):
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

    def test_qa_guard_hooks_pretool_and_stop(self) -> None:
        deny_har = process_hook_event(
            {
                "hookEventName": "PreToolUse",
                "toolCall": {"name": "run_command", "args": {"CommandLine": "git add prod.har"}},
            }
        )
        self.assertEqual(deny_har["decision"], "deny")

        allow_sanitized = process_hook_event(
            {
                "hookEventName": "PreToolUse",
                "toolCall": {"name": "run_command", "args": {"CommandLine": "git add prod.sanitized.har"}},
            }
        )
        self.assertEqual(allow_sanitized["decision"], "allow")

        deny_key = process_hook_event(
            {
                "hookEventName": "PreToolUse",
                "toolCall": {
                    "name": "write_to_file",
                    "args": {
                        "TargetFile": "/tmp/foo.ts",
                        "CodeContent": "const k = '-----BEGIN RSA PRIVATE KEY-----';",
                    },
                },
            }
        )
        self.assertEqual(deny_key["decision"], "deny")

        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["git", "init", tmp], check=True, capture_output=True)
            tests_dir = Path(tmp) / "tests"
            tests_dir.mkdir()
            (tests_dir / "bad.spec.ts").write_text("await page.waitForTimeout(1000);\n", encoding="utf-8")

            stop_block = process_hook_event({"hookEventName": "Stop", "cwd": tmp, "continuationActive": False})
            self.assertEqual(stop_block["decision"], "continue")

            stop_once = process_hook_event({"hookEventName": "Stop", "cwd": tmp, "continuationActive": True})
            self.assertEqual(stop_once, {})

    def test_skill_evals_and_doctor(self) -> None:
        eval_report = run_skill_evals(REPO_ROOT)
        self.assertTrue(eval_report["ok"], f"Eval failures: {eval_report}")
        self.assertEqual(eval_report["skills_count"], 13)

        doc_report = run_doctor(REPO_ROOT, target_dir=REPO_ROOT)
        self.assertTrue(doc_report["ok"], f"Doctor failed: {doc_report}")

    def test_new_skill_scaffolding_validates_cleanly(self) -> None:
        import runpy

        ns = runpy.run_path(str(REPO_ROOT / "tools" / "new-skill"))
        scaffold_skill = ns["scaffold_skill"]

        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            shutil.copytree(REPO_ROOT / "skills", tmp_root / "skills")
            shutil.copytree(REPO_ROOT / "evals", tmp_root / "evals")

            created = scaffold_skill(tmp_root, "mobile-appium")
            self.assertTrue(Path(created["skill_md"]).is_file())
            self.assertTrue(Path(created["eval_file"]).is_file())

            lint_res = validate_skills_dir(tmp_root / "skills")
            self.assertTrue(lint_res["valid"], f"Scaffolded skill lint errors: {lint_res['errors']}")

            eval_res = run_skill_evals(tmp_root)
            self.assertTrue(eval_res["ok"], f"Scaffolded skill eval failure: {eval_res}")


class TestRepoConfigsAndInstaller(unittest.TestCase):
    def test_all_json_files_valid(self) -> None:
        json_files = [
            REPO_ROOT / "plugin.json",
            REPO_ROOT / "hooks.json",
            REPO_ROOT / "mcp_config.json",
            *(REPO_ROOT / ".agents").rglob("*.json"),
            *(REPO_ROOT / ".claude-plugin").rglob("*.json"),
            *(REPO_ROOT / "evals").rglob("*.json"),
            *(REPO_ROOT / "mcp").rglob("*.json"),
            *(REPO_ROOT / "packs").rglob("*.json"),
            *(REPO_ROOT / "templates").rglob("*.json"),
        ]
        self.assertGreater(len(json_files), 0)
        for path in json_files:
            json.loads(path.read_text(encoding="utf-8"))

    def test_auto_detect_pack_and_cross_platform_installer(self) -> None:
        installer_py = REPO_ROOT / "bin" / "install.py"
        with tempfile.TemporaryDirectory() as tmp:
            # 1. Explicit copy mode + --pack security-qa
            copy_target = Path(tmp) / "app-copy"
            subprocess.run(
                [
                    sys.executable,
                    str(installer_py),
                    "--pack",
                    "security-qa",
                    "--template",
                    "playwright-ts",
                    "--mcp",
                    "web-qa",
                    "--target",
                    str(copy_target),
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertTrue((copy_target / ".agents" / "skills" / "api-contract-audit" / "SKILL.md").is_file())
            self.assertTrue((copy_target / "playwright.config.ts").is_file())
            self.assertTrue((copy_target / "AGENTS.md").is_file())
            self.assertTrue((copy_target / ".agents" / "hooks.json").is_file())
            self.assertTrue((copy_target / ".agents" / "hooks" / "qa_guard.py").is_file())
            mcp_cfg = (copy_target / ".mcp.json").read_text(encoding="utf-8")
            self.assertNotIn("__QA_REPO_PATH__", mcp_cfg)
            self.assertIn("server.py", mcp_cfg)
            json.loads(mcp_cfg)

            # 2. --auto + --agent all cross-tool wiring
            auto_target = Path(tmp) / "app-auto"
            auto_target.mkdir()
            (auto_target / "package.json").write_text(
                json.dumps({"dependencies": {"react": "19.0.0"}, "devDependencies": {"@playwright/test": "1.56.0"}}),
                encoding="utf-8",
            )
            profile = detect_project_profile(auto_target)
            self.assertEqual(profile["recommended_mcp_preset"], "cli-first")
            self.assertIn("playwright-e2e", profile["recommended_skills"])

            subprocess.run(
                [sys.executable, str(installer_py), "--auto", "--agent", "all", "--target", str(auto_target)],
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertTrue((auto_target / ".agents" / "skills" / "repo-qa-onboarding" / "SKILL.md").is_file())
            self.assertTrue((auto_target / ".claude" / "skills" / "playwright-e2e" / "SKILL.md").is_file())
            self.assertTrue((auto_target / ".cursor" / "skills" / "playwright-e2e" / "SKILL.md").is_file())
            self.assertTrue((auto_target / ".github" / "skills" / "playwright-e2e" / "SKILL.md").is_file())
            self.assertTrue((auto_target / ".codex" / "skills" / "playwright-e2e" / "SKILL.md").is_file())
            self.assertTrue((auto_target / "CLAUDE.md").is_file())
            self.assertTrue((auto_target / ".github" / "copilot-instructions.md").is_file())
            self.assertTrue((auto_target / ".github" / "workflows" / "qa-pr-gate.yml").is_file())

            if os.name != "nt":
                self.assertTrue((auto_target / ".claude" / "skills" / "playwright-e2e").is_symlink())
                self.assertTrue((auto_target / "CLAUDE.md").is_symlink())

    def test_cli_entrypoints(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            har_in = Path(tmp) / "capture.har"
            har_out = Path(tmp) / "capture.clean.har"
            har_in.write_text(json.dumps(_sample_har()), encoding="utf-8")

            har_proc = subprocess.run(
                [
                    sys.executable,
                    str(REPO_ROOT / "tools" / "har-sanitizer"),
                    "--in",
                    str(har_in),
                    "--out",
                    str(har_out),
                    "--inspect",
                    "--json",
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            har_res = json.loads(har_proc.stdout)
            self.assertTrue(har_out.is_file())
            self.assertEqual(len(har_res["inspection"]["http_errors"]), 1)

            report_in = Path(tmp) / "junit.xml"
            report_in.write_text(
                '<testsuite tests="2" time="1.0"><testcase name="a" time="0.2"/>'
                '<testcase name="b" time="0.8"><failure message="boom"/></testcase></testsuite>',
                encoding="utf-8",
            )
            rep_proc = subprocess.run(
                [
                    sys.executable,
                    str(REPO_ROOT / "tools" / "report-summary"),
                    "--input",
                    str(report_in),
                    "--markdown",
                    "--fail-on-error",
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(rep_proc.returncode, 1)
            self.assertIn("Test Summary (FAIL)", rep_proc.stdout)

            val_proc = subprocess.run(
                [sys.executable, str(REPO_ROOT / "tools" / "validate-skills"), str(REPO_ROOT / "skills"), "--json"],
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertTrue(json.loads(val_proc.stdout)["valid"])

            eval_proc = subprocess.run(
                [sys.executable, str(REPO_ROOT / "tools" / "eval-skills"), "--json"],
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertTrue(json.loads(eval_proc.stdout)["ok"])

            doc_proc = subprocess.run(
                [sys.executable, str(REPO_ROOT / "tools" / "qa-doctor"), "--target", str(REPO_ROOT), "--json"],
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertTrue(json.loads(doc_proc.stdout)["ok"])

            disc_proc = subprocess.run(
                [
                    sys.executable,
                    str(REPO_ROOT / "skills" / "repo-qa-onboarding" / "scripts" / "discover_repo.py"),
                    str(REPO_ROOT),
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertIn("recommended_skills", json.loads(disc_proc.stdout))


if __name__ == "__main__":
    unittest.main()



