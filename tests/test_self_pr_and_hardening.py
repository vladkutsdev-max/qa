"""Tests for self-PR dogfooding, SARIF hunk mapping, JS/TS lexer, models fallback, OpenAPI HTTP runner, onboarding, and OTel spans."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "tools"))
sys.path.insert(0, str(REPO_ROOT / "mcp" / "servers" / "qa-toolbox-mcp"))
sys.path.insert(0, str(REPO_ROOT / "examples" / "self-dogfood"))

import qa_toolbox.models as qa_models
import server as mcp_server
from qa_toolbox import (
    analyze_git_diff_risk,
    analyze_repository_context,
    compare_openapi_specs,
    diff_risk_to_sarif,
    execute_contract_vectors,
    export_model_json_schema,
    generate_contract_test_vectors,
    parse_openapi_text,
    validate_agent_output,
    validate_contract,
)
from qa_toolbox.cli import (
    budget_main,
    contract_diff_main,
    diff_risk_main,
    flake_tracker_main,
    onboard_main,
    report_summary_main,
)
from qa_toolbox.installer import build_installer_parser, install
from run_self_pr_benchmark import run_self_pr_benchmark


class SelfDogfoodAndHardeningTests(unittest.TestCase):
    def test_context_hunk_line_mapping_and_dict_get_fp_fix(self) -> None:
        sleep_call = "await page.waitFor" + "Timeout(250);"
        diff = "\n".join(
            [
                "diff --git a/tests/checkout.spec.ts b/tests/checkout.spec.ts",
                "--- a/tests/checkout.spec.ts",
                "+++ b/tests/checkout.spec.ts",
                "@@ -10,4 +10,5 @@",
                " export async function runFlow(page: any) {",
                "   const urlRe = /https:\\/\\/example\\.com\\/api\\/[0-9]+/gi;",
                "   const msg = `${`nested ${urlRe.source}`}`;",
                f"+  {sleep_call}",
                "   return msg;",
                " }",
                "diff --git a/app/api/orders.py b/app/api/orders.py",
                "--- a/app/api/orders.py",
                "+++ b/app/api/orders.py",
                "@@ -1,4 +1,9 @@",
                "+@router.get('/orders/{order_id}')",
                "+def fetch_order(order_id: str, db=Depends(get_db)):",
                "+    raw = {'a': 1}",
                "+    val = raw.get('a')",
                "+    return {'id': order_id, 'val': val}",
            ]
        )
        rep = validate_contract("diff_risk", analyze_git_diff_risk(diff_text=diff))
        blk = [f for f in rep["blocking_findings"] if f["rule"] == "fixed_sleep"]
        self.assertEqual(len(blk), 1)
        self.assertEqual(blk[0]["line"], 13)

        sarif = diff_risk_to_sarif(rep)
        sleep_sarif = [r for r in sarif["runs"][0]["results"] if r["ruleId"] == "fixed_sleep"]
        self.assertEqual(sleep_sarif[0]["locations"][0]["physicalLocation"]["region"]["startLine"], 13)

        api_findings = [f for f in rep["advisory_findings"] if f["rule"] == "api_contract_ast"]
        self.assertFalse(any("raw.get" in f["message"] for f in api_findings))
        self.assertTrue(any("Depends" in f["message"] or "@router.get" in f["message"] for f in api_findings))

    def test_installer_portable_mcp_and_mirrored_auto_skills(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "health_app"
            target.mkdir()
            (target / "pyproject.toml").write_text('[project]\nname="health-api"\n', encoding="utf-8")
            (target / "patients.py").write_text(
                "from fastapi import APIRouter\n"
                "router = APIRouter(prefix='/api/v1')\n"
                "@router.get('/patients/{patient_id}')\n"
                "def get_patient(patient_id: str):\n"
                "    return {'patient_id': patient_id, 'ssn': '000'}\n",
                encoding="utf-8",
            )
            args = build_installer_parser().parse_args(
                ["--auto", "--agent", "all", "--portable-mcp", "--target", str(target)]
            )
            res = install(args, qa_root=REPO_ROOT)
            self.assertEqual(res, 0)
            mcp_cfg = json.loads((target / ".mcp.json").read_text(encoding="utf-8"))
            self.assertEqual(mcp_cfg["mcpServers"]["qa-toolbox"]["command"], "qa-toolbox-mcp")
            self.assertEqual(mcp_cfg["mcpServers"]["qa-toolbox"]["args"], [])
            for agent_dir in (".agents", ".claude", ".cursor", ".github", ".codex"):
                self.assertTrue(
                    (target / agent_dir / "skills" / "healthcare-pii-qa" / "SKILL.md").is_file(),
                    f"Missing mirrored domain skill under {agent_dir}",
                )

    def test_yaml_block_scalars_and_live_http_contract_vectors(self) -> None:
        base_yaml = """
openapi: "3.1.0"
info:
  title: Orders API
  description: |
    Multi-line description with literal # hash
    Second line preserved
  summary: >-
    Folded summary across
    two lines
paths:
  /orders:
    post:
      security:
        - bearerAuth: []
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [amount]
              properties:
                amount:
                  type: integer
                  minimum: 1
                channel:
                  type: string
                  enum: [web, mobile]
      responses:
        "201":
          description: Created
  /orders/{order_id}:
    get:
      security:
        - bearerAuth: []
      responses:
        "200":
          description: Found
"""
        pr_yaml = base_yaml.replace("                  enum: [web, mobile]", "                  enum: [web]")
        base_spec = parse_openapi_text(base_yaml)
        pr_spec = parse_openapi_text(pr_yaml)
        self.assertIn("Multi-line description with literal # hash\n", base_spec["info"]["description"])
        self.assertEqual(base_spec["info"]["summary"], "Folded summary across two lines")

        diff_res = validate_contract("contract_diff", compare_openapi_specs(base_spec, pr_spec))
        self.assertTrue(diff_res["breaking"])
        vectors = generate_contract_test_vectors(pr_spec)

        class _ContractHandler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                if not self.headers.get("Authorization"):
                    self.send_response(401)
                    self.end_headers()
                    return
                if "__nonexistent__" in self.path:
                    self.send_response(404)
                    self.end_headers()
                    return
                self.send_response(200)
                self.end_headers()

            def do_POST(self) -> None:
                if not self.headers.get("Authorization"):
                    self.send_response(401)
                    self.end_headers()
                    return
                length = int(self.headers.get("Content-Length", "0") or 0)
                body = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
                if "amount" not in body or body.get("amount", 0) < 1 or body.get("channel") not in (None, "web"):
                    self.send_response(422)
                    self.end_headers()
                    return
                self.send_response(201)
                self.end_headers()

            def log_message(self, format: str, *args: object) -> None:
                return

        srv = ThreadingHTTPServer(("127.0.0.1", 0), _ContractHandler)
        thread = threading.Thread(target=srv.serve_forever, daemon=True)
        thread.start()
        try:
            port = srv.server_address[1]
            exec_res = execute_contract_vectors(
                f"http://127.0.0.1:{port}",
                vectors,
                headers={"Authorization": "Bearer test-token"},
            )
            self.assertGreaterEqual(exec_res["total"], 4)
            self.assertTrue(exec_res["all_passed"], f"Failed vectors: {exec_res}")

            with tempfile.TemporaryDirectory() as tmp:
                base_p = Path(tmp) / "base.yaml"
                pr_p = Path(tmp) / "pr.yaml"
                base_p.write_text(base_yaml, encoding="utf-8")
                pr_p.write_text(pr_yaml, encoding="utf-8")
                rc = contract_diff_main(
                    [
                        "--base",
                        str(base_p),
                        "--pr",
                        str(pr_p),
                        "--execute-url",
                        f"http://127.0.0.1:{port}",
                        "--execute-header",
                        "Authorization: Bearer test-token",
                    ]
                )
                self.assertEqual(rc, 0)
        finally:
            srv.shutdown()
            srv.server_close()

        with self.assertRaises(ValueError):
            execute_contract_vectors("ftp://invalid-host", vectors)

    def test_onboard_fastapi_prefix_nextjs_app_router_graphql_and_proto(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "polyglot_clinic"
            (root / "api").mkdir(parents=True)
            (root / "app" / "api" / "patients" / "[id]").mkdir(parents=True)
            (root / "nest").mkdir()
            (root / "schema").mkdir()
            (root / "proto").mkdir()

            (root / "api" / "orders.py").write_text(
                "from fastapi import APIRouter\n"
                "router = APIRouter(prefix='/api/v2')\n"
                "@router.post('/appointments')\n"
                "def book():\n"
                "    return {}\n",
                encoding="utf-8",
            )
            (root / "app" / "api" / "patients" / "[id]" / "route.ts").write_text(
                "export async function GET() { return new Response('ok'); }\n"
                "export const PATCH = async () => new Response('updated');\n",
                encoding="utf-8",
            )
            (root / "nest" / "claims.controller.ts").write_text(
                "@Controller('claims')\n"
                "export class ClaimsController {\n"
                "  @Post(':id/approve')\n"
                "  approve() {}\n"
                "}\n",
                encoding="utf-8",
            )
            (root / "schema" / "clinical.graphql").write_text(
                "type Query {\n  patientRecord(id: ID!): Patient\n}\n"
                "type Mutation {\n  createEncounter(patientId: ID!): Patient\n}\n"
                "type Patient { id: ID! }\n",
                encoding="utf-8",
            )
            (root / "proto" / "billing.proto").write_text(
                "service BillingService {\n  rpc ChargeCard (ChargeReq) returns (ChargeResp);\n}\n"
                "message ChargeReq { int32 cents = 1; }\n",
                encoding="utf-8",
            )

            ctx = analyze_repository_context(root)
            ep_pairs = {(e["method"], e["path"]) for e in ctx["extracted_endpoints"]}
            self.assertIn(("POST", "/api/v2/appointments"), ep_pairs)
            self.assertIn(("GET", "/api/patients/{id}"), ep_pairs)
            self.assertIn(("PATCH", "/api/patients/{id}"), ep_pairs)
            self.assertIn(("POST", "/claims/:id/approve"), ep_pairs)
            self.assertIn(("GRAPHQL_QUERY", "patientRecord"), ep_pairs)
            self.assertIn(("GRAPHQL_MUTATION", "createEncounter"), ep_pairs)
            self.assertIn(("GRPC", "/BillingService/ChargeCard"), ep_pairs)
            self.assertIn("Patient", ctx["extracted_models"])
            self.assertIn("ChargeReq", ctx["extracted_models"])
            self.assertIn("graphql", ctx["detected_stacks"])
            self.assertIn("grpc", ctx["detected_stacks"])

    def test_models_validation_both_pydantic_and_stdlib_fallback(self) -> None:
        valid_payloads = {
            "diff_risk": {
                "files_changed": 1,
                "overall_risk": "LOW",
                "app_files_changed": [],
                "test_files_changed": [],
                "missing_test_changes": False,
                "high_risk_areas": [],
                "test_antipatterns": [],
                "secret_alerts": [],
                "blocking_findings": [],
                "advisory_findings": [],
                "recommended_skills": ["pr-test-review"],
            },
            "contract_diff": {
                "breaking": False,
                "breaking_count": 0,
                "non_breaking_count": 0,
                "breaking_changes": [],
                "non_breaking_changes": [],
                "summary": "OK",
            },
            "report_summary": {
                "format": "junit-xml",
                "total": 2,
                "passed": 2,
                "failed": 0,
                "flaky": 0,
                "skipped": 0,
                "duration_ms": 10.0,
                "failure_clusters": [],
                "slowest_tests": [],
                "trace_ids": [],
            },
            "flake_history": {
                "db_path": ".qa-history.db",
                "total_runs": 1,
                "tests": [
                    {
                        "test_name": "t1",
                        "runs": 2,
                        "failures": 1,
                        "instability_rate": 0.5,
                        "classification": "FLAKY",
                    }
                ],
            },
            "budget": {
                "model": "claude-sonnet-4",
                "skill": "",
                "input_tokens": 100,
                "output_tokens": 50,
                "total_tokens": 150,
                "duration_ms": 0.0,
                "estimated_cost_usd": 0.001,
                "within_budget": True,
                "status": "OK",
                "warnings": [],
                "violations": [],
            },
            "agent_output": {
                "schema_version": "1.0",
                "skill": "pr-test-review",
                "summary": "Review complete.",
                "risk_level": "HIGH",
                "human_review_required": True,
                "findings": [
                    {"file": "app.py", "category": "auth_rbac", "severity": "HIGH", "summary": "Missing auth check"}
                ],
            },
            "project_context": {
                "schema_version": "1.0",
                "target_dir": "/tmp/app",
                "detected_stacks": ["python"],
                "domain_packs": ["pr-test-review"],
                "extracted_endpoints": [],
                "extracted_models": [],
                "test_commands": ["pytest"],
                "openapi_specs": [],
                "mcp_tools": ["analyze_git_diff_risk"],
                "generated_skills": [],
            },
        }
        invalid_payloads = [
            ("diff_risk", {**valid_payloads["diff_risk"], "overall_risk": "EXTREME"}),
            ("diff_risk", {**valid_payloads["diff_risk"], "blocking_findings": "bad"}),
            ("contract_diff", {"breaking": False}),
            ("report_summary", {"passed": 1}),
            ("flake_history", {**valid_payloads["flake_history"], "tests": "bad"}),
            ("budget", {**valid_payloads["budget"], "status": "NOPE"}),
            ("agent_output", {**valid_payloads["agent_output"], "risk_level": "EXTREME"}),
            ("project_context", {"schema_version": "1.0"}),
        ]

        for mode_patch in (None, False):
            ctx_mgr = (
                mock.patch.object(qa_models, "HAS_PYDANTIC", mode_patch)
                if mode_patch is False
                else mock.MagicMock()
            )
            with ctx_mgr:
                for name, payload in valid_payloads.items():
                    out = validate_contract(name, payload)
                    self.assertIsInstance(out, dict)
                    schema = export_model_json_schema(name)
                    self.assertIn("title", schema)

                agent_res = validate_agent_output(valid_payloads["agent_output"])
                self.assertEqual(agent_res["risk_level"], "HIGH")

                for name, bad in invalid_payloads:
                    with self.assertRaises(ValueError):
                        validate_contract(name, bad)

                with self.assertRaises(ValueError):
                    validate_contract("diff_risk", [])  # type: ignore[arg-type]

                with self.assertRaises(ValueError):
                    validate_contract("unknown_model", {})

    def test_cli_mcp_otel_spans_playwright_fixture_and_self_pr_benchmark(self) -> None:
        fixture_ts = (
            REPO_ROOT / "templates" / "playwright-ts" / "tests" / "fixtures" / "base.fixture.ts"
        ).read_text(encoding="utf-8")
        self.assertIn("traceparent", fixture_ts)
        self.assertIn("route.fallback", fixture_ts)
        self.assertIn("testInfo.annotations.push", fixture_ts)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            otel_log = tmp_dir / "spans.jsonl"
            diff_file = tmp_dir / "change.diff"
            diff_file.write_text("--- a/README.md\n+++ b/README.md\n+docs update\n", encoding="utf-8")
            junit_file = tmp_dir / "junit.xml"
            junit_file.write_text(
                '<testsuite name="s" tests="1" failures="0"><testcase classname="c" name="t1" time="0.1"/></testsuite>',
                encoding="utf-8",
            )
            db_file = tmp_dir / "hist.db"

            with mock.patch.dict(os.environ, {"QA_OTEL_LOG": str(otel_log)}):
                self.assertEqual(diff_risk_main(["--diff-file", str(diff_file), "--json"]), 0)
                self.assertEqual(report_summary_main(["--input", str(junit_file)]), 0)
                self.assertEqual(flake_tracker_main(["--report", str(junit_file), "--db", str(db_file), "--json"]), 0)
                self.assertEqual(budget_main(["--input-tokens", "100", "--output-tokens", "50", "--json"]), 0)
                self.assertEqual(onboard_main(["--target", str(tmp_dir), "--json"]), 0)

                mcp_resp = mcp_server.handle_request(
                    {
                        "jsonrpc": "2.0",
                        "id": 99,
                        "method": "tools/call",
                        "params": {
                            "name": "check_ai_budget",
                            "arguments": {
                                "model": "claude-sonnet-4",
                                "input_tokens": 100,
                                "output_tokens": 20,
                                "duration_ms": 12.5,
                            },
                        },
                    }
                )
                assert mcp_resp is not None
                self.assertFalse(mcp_resp["result"]["isError"])

            spans = [json.loads(line) for line in otel_log.read_text(encoding="utf-8").splitlines() if line.strip()]
            span_names = {s["name"] for s in spans}
            self.assertTrue(
                {
                    "qa.diff_risk",
                    "qa.report_summary",
                    "qa.flake_tracker",
                    "qa.budget",
                    "qa.onboard",
                    "qa.mcp.check_ai_budget",
                }.issubset(span_names)
            )

        summary = run_self_pr_benchmark(live_gh=False, write_report=False)
        self.assertTrue(summary["all_passed"], f"Self-PR benchmark failed: {summary}")
        self.assertEqual(summary["cases_passed"], 5)
        self.assertEqual(summary["total_dict_get_false_positives"], 0)


if __name__ == "__main__":
    unittest.main()
