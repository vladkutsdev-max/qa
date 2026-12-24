"""Integration tests for qa-toolbox-mcp stdio server, JSON configs, CLIs, and cross-platform installer."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_har_tools import sample_har

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "tools"))

from qa_toolbox import detect_project_profile


class TestMcpAndInstaller(unittest.TestCase):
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

        stdin_payload = "\n".join(json.dumps(req) for req in requests) + "\n{not-valid-json}\n"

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
        self.assertEqual(len(responses), 8)

        by_id = {resp["id"]: resp for resp in responses}
        self.assertEqual(by_id[1]["result"]["protocolVersion"], "2025-11-25")
        self.assertEqual(by_id[1]["result"]["serverInfo"]["name"], "qa-toolbox-mcp")
        self.assertIn("resources", by_id[1]["result"]["capabilities"])
        self.assertIn("prompts", by_id[1]["result"]["capabilities"])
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
                "compare_openapi_contracts",
                "check_ai_budget",
                "onboard_repository",
            },
        )

        self.assertFalse(by_id[4]["result"]["isError"])
        self.assertIn("plus-addressing", by_id[4]["result"]["content"][0]["text"])
        self.assertTrue(json.loads(by_id[5]["result"]["content"][0]["text"])["valid"])
        self.assertTrue(by_id[6]["result"]["isError"])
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
                        "arguments": {"report_path": str(xml_path), "db_path": str(db_path), "min_runs": 1},
                    },
                },
            ]
            mcp_cfg = json.loads((REPO_ROOT / "mcp_config.json").read_text(encoding="utf-8"))
            cmd_info = mcp_cfg["mcpServers"]["qa-toolbox"]
            py_cmd = shutil.which(cmd_info["command"]) or sys.executable
            proc = subprocess.run(
                [py_cmd, *cmd_info["args"]],
                cwd=str(REPO_ROOT),
                input="\n".join(json.dumps(r) for r in reqs) + "\n",
                text=True,
                capture_output=True,
                timeout=30,
                check=True,
            )
            resps = [json.loads(line) for line in proc.stdout.strip().splitlines()]
            diff_out = json.loads(resps[0]["result"]["content"][0]["text"])
            self.assertEqual(diff_out["overall_risk"], "CRITICAL")
            self.assertTrue(diff_out["missing_test_changes"])

            flake_out = json.loads(resps[1]["result"]["content"][0]["text"])
            self.assertEqual(flake_out["ingested"]["records_ingested"], 1)
            self.assertEqual(flake_out["history"]["tests"][0]["classification"], "STABLE")

    def test_all_json_files_valid(self) -> None:
        json_files = [
            REPO_ROOT / "plugin.json",
            REPO_ROOT / "hooks.json",
            REPO_ROOT / "mcp_config.json",
            *(REPO_ROOT / ".agents").rglob("*.json"),
            *(REPO_ROOT / ".claude-plugin").rglob("*.json"),
            *(REPO_ROOT / ".devcontainer").rglob("*.json"),
            *(REPO_ROOT / "evals").rglob("*.json"),
            *(REPO_ROOT / "mcp").rglob("*.json"),
            *(REPO_ROOT / "packs").rglob("*.json"),
            *(REPO_ROOT / "schemas").rglob("*.json"),
            *(REPO_ROOT / "templates").rglob("*.json"),
        ]
        self.assertGreater(len(json_files), 0)
        for path in json_files:
            json.loads(path.read_text(encoding="utf-8"))

    def test_auto_detect_pack_and_cross_platform_installer(self) -> None:
        installer_py = REPO_ROOT / "bin" / "install.py"
        with tempfile.TemporaryDirectory() as tmp:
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
            self.assertTrue((copy_target / "package-lock.json").is_file())
            self.assertTrue((copy_target / "AGENTS.md").is_file())
            self.assertTrue((copy_target / ".agents" / "hooks.json").is_file())
            self.assertTrue((copy_target / ".agents" / "hooks" / "qa_guard.py").is_file())
            hooks_cfg = json.loads((copy_target / ".agents" / "hooks.json").read_text(encoding="utf-8"))
            guard_cmd_str = hooks_cfg["qa-secret-and-har-guard"]["PreToolUse"][0]["hooks"][0]["command"]
            self.assertIn("./.agents/hooks/qa_guard.py", guard_cmd_str)
            self.assertNotIn(" ./hooks/qa_guard.py", guard_cmd_str)

            # Execute installed hook command directly inside copy_target to verify path works!
            hook_proc = subprocess.run(
                [sys.executable, "./.agents/hooks/qa_guard.py"],
                cwd=str(copy_target),
                input=json.dumps(
                    {
                        "hookEventName": "PreToolUse",
                        "toolCall": {"name": "run_command", "args": {"CommandLine": "git push --force origin main"}},
                    }
                ),
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertEqual(json.loads(hook_proc.stdout)["decision"], "deny")

            mcp_cfg = (copy_target / ".mcp.json").read_text(encoding="utf-8")
            self.assertNotIn("__QA_REPO_PATH__", mcp_cfg)
            self.assertIn("server.py", mcp_cfg)
            json.loads(mcp_cfg)

            auto_target = Path(tmp) / "app-auto"
            auto_target.mkdir()
            (auto_target / "package.json").write_text(
                json.dumps({"dependencies": {"react": "19.0.0"}, "devDependencies": {"@playwright/test": "1.66.1"}}),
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
            self.assertTrue((auto_target / ".agents" / "project-context.json").is_file())
            self.assertTrue((auto_target / ".agents" / "qa-context.md").is_file())
            self.assertTrue((auto_target / ".claude" / "skills" / "playwright-e2e" / "SKILL.md").is_file())
            self.assertTrue((auto_target / "CLAUDE.md").is_file())
            self.assertTrue((auto_target / ".github" / "workflows" / "qa-pr-gate.yml").is_file())

            if os.name != "nt":
                self.assertTrue((auto_target / ".claude" / "skills" / "playwright-e2e").is_symlink())
                self.assertTrue((auto_target / "CLAUDE.md").is_symlink())

    def test_mcp_content_length_framing_schema_validation_resources_and_prompts(self) -> None:
        server_path = REPO_ROOT / "mcp" / "servers" / "qa-toolbox-mcp" / "server.py"

        def _frame(obj: dict) -> bytes:
            raw = json.dumps(obj).encode("utf-8")
            return f"Content-Length: {len(raw)}\r\n\r\n".encode("ascii") + raw

        frames = b"".join(
            [
                _frame({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25"}}),
                _frame({"jsonrpc": "2.0", "id": 2, "method": "resources/list"}),
                _frame({"jsonrpc": "2.0", "id": 3, "method": "resources/read", "params": {"uri": "qa://skills/pr-test-review"}}),
                _frame({"jsonrpc": "2.0", "id": 4, "method": "prompts/list"}),
                _frame({"jsonrpc": "2.0", "id": 5, "method": "prompts/get", "params": {"name": "qa-pr-test-review", "arguments": {"context": "diff"}}}),
                _frame({"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "compare_openapi_contracts", "arguments": {"base_path": "only_one"}}}),
                _frame({"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "onboard_repository", "arguments": {"target_dir": str(REPO_ROOT)}}}),
            ]
        )
        proc = subprocess.run(
            [sys.executable, str(server_path)],
            input=frames,
            capture_output=True,
            timeout=20,
            check=True,
        )
        raw_out = proc.stdout
        parsed: dict[int, dict] = {}
        pos = 0
        while pos < len(raw_out):
            idx = raw_out.index(b"\r\n\r\n", pos)
            hdr = raw_out[pos:idx].decode("ascii")
            clen = int(hdr.split(":", 1)[1].strip())
            body_start = idx + 4
            obj = json.loads(raw_out[body_start : body_start + clen].decode("utf-8"))
            parsed[obj["id"]] = obj
            pos = body_start + clen

        self.assertGreaterEqual(len(parsed[2]["result"]["resources"]), 10)
        self.assertIn("Pull Request Test & Quality Review", parsed[3]["result"]["contents"][0]["text"])
        self.assertEqual(len(parsed[4]["result"]["prompts"]), 7)
        self.assertIn("Target Context:\ndiff", parsed[5]["result"]["messages"][0]["content"]["text"])
        self.assertEqual(parsed[6]["error"]["code"], -32602)
        onboard_res = json.loads(parsed[7]["result"]["content"][0]["text"])
        self.assertIn("context", onboard_res)

    def test_cli_entrypoints(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            har_in = Path(tmp) / "capture.har"
            har_out = Path(tmp) / "capture.clean.har"
            har_in.write_text(json.dumps(sample_har()), encoding="utf-8")

            har_proc = subprocess.run(
                [sys.executable, str(REPO_ROOT / "tools" / "har-sanitizer"), "--in", str(har_in), "--out", str(har_out), "--inspect", "--json"],
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertTrue(har_out.is_file())
            self.assertEqual(len(json.loads(har_proc.stdout)["inspection"]["http_errors"]), 1)

            report_in = Path(tmp) / "junit.xml"
            report_in.write_text(
                '<testsuite tests="2" time="1.0"><testcase name="a" time="0.2"/>'
                '<testcase name="b" time="0.8"><failure message="boom"/></testcase></testsuite>',
                encoding="utf-8",
            )
            rep_proc = subprocess.run(
                [sys.executable, str(REPO_ROOT / "tools" / "report-summary"), "--input", str(report_in), "--markdown", "--fail-on-error"],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(rep_proc.returncode, 1)
            self.assertIn("Test Summary (FAIL)", rep_proc.stdout)

            for script in ("validate-skills", "eval-skills", "qa-doctor"):
                cmd = [sys.executable, str(REPO_ROOT / "tools" / script)]
                if script == "validate-skills":
                    cmd.append(str(REPO_ROOT / "skills"))
                elif script == "qa-doctor":
                    cmd.extend(["--target", str(REPO_ROOT)])
                cmd.append("--json")
                subprocess.run(cmd, check=True, capture_output=True, text=True)


if __name__ == "__main__":
    unittest.main()
