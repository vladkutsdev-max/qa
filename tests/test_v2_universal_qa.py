"""Tests for v2 Pydantic schemas, OpenTelemetry traceability, multi-domain scanner, hydrator, and project MCP."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from pydantic import ValidationError

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "tools"))

from qa_toolbox import (  # noqa: E402
    HydrationBundle,
    apply_hydration_bundle,
    discover_project,
    query_traceability,
    record_traceability,
    run_ai_hydration,
    start_qa_span,
    validate_skills_dir,
)
from qa_toolbox.schemas import BugReport  # noqa: E402

SAMPLE_JWT = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dozjgNryP4J3jVmNHl0w5N_XgL0n3I9PlFUP0THsR8U"


class TestPydanticSchemasAndTelemetry(unittest.TestCase):
    def test_bug_report_rejects_unmasked_secrets_and_extra_fields(self) -> None:
        with self.assertRaises(ValidationError):
            BugReport.model_validate(
                {
                    "title": "Auth fails with raw token leaked",
                    "severity": "Critical",
                    "environment": "staging",
                    "reproducibility": "5/5",
                    "steps_to_reproduce": ["Call /api/me"],
                    "expected_result": "401 Unauthorized",
                    "actual_result": "500 Internal Server Error",
                    "sanitized_evidence": f"Authorization: Bearer {SAMPLE_JWT}",
                }
            )

        with self.assertRaises(ValidationError):
            BugReport.model_validate(
                {
                    "title": "Valid bug title",
                    "severity": "Major",
                    "environment": "staging",
                    "reproducibility": "5/5",
                    "steps_to_reproduce": ["Submit empty form"],
                    "expected_result": "422 validation error",
                    "actual_result": "500 error",
                    "unexpected_extra": "should fail",
                }
            )

        clean = BugReport.model_validate(
            {
                "title": "Submit empty form returns 500",
                "severity": "Major",
                "environment": "staging",
                "reproducibility": "5/5",
                "steps_to_reproduce": ["Open /form", "Click Submit"],
                "expected_result": "422 validation message",
                "actual_result": "500 Server Error",
                "sanitized_evidence": "Authorization: Bearer [REDACTED]",
            }
        )
        self.assertEqual(clean.severity, "Major")

    def test_otel_jsonl_spans_and_sqlite_traceability(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            tel_dir = tmp_path / "telemetry"
            db_path = tmp_path / "traceability.db"

            with start_qa_span(
                "qa.test.span",
                telemetry_dir=tel_dir,
                attributes={"qa.domain": "healthcare-pii"},
            ) as span:
                tid = span["trace_id"]

            traces_file = tel_dir / "traces.jsonl"
            self.assertTrue(traces_file.is_file())
            logged = [json.loads(line) for line in traces_file.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(logged), 1)
            self.assertEqual(logged[0]["trace_id"], tid)
            self.assertEqual(len(tid), 32)
            self.assertEqual(logged[0]["attributes"]["qa.domain"], "healthcare-pii")

            record_traceability(
                {
                    "trace_id": tid,
                    "requirement_id": "HIPAA-42",
                    "risk_domain": "healthcare-pii",
                    "skill_used": "pii-healthcare-qa",
                    "test_ids": ["test_patient_idor_403"],
                    "execution_status": "passed",
                },
                db_path=db_path,
                telemetry_dir=tel_dir,
            )

            queried = query_traceability(db_path=db_path, requirement_id="HIPAA-42")
            self.assertEqual(queried["total"], 1)
            self.assertEqual(queried["records"][0]["trace_id"], tid)
            self.assertEqual(queried["records"][0]["test_ids"], ["test_patient_idor_403"])

    def test_validate_output_and_qa_trace_clis(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            bug_file = tmp_path / "bug.json"
            bug_file.write_text(
                json.dumps(
                    {
                        "title": "Double click charges twice on checkout",
                        "severity": "Critical",
                        "environment": "staging",
                        "reproducibility": "Always",
                        "steps_to_reproduce": ["Click Pay twice rapidly"],
                        "expected_result": "Single idempotent charge",
                        "actual_result": "Two Stripe charges created",
                    }
                ),
                encoding="utf-8",
            )
            env = {**os.environ, "QA_TELEMETRY_DIR": str(tmp_path / "tel")}
            val_proc = subprocess.run(
                [sys.executable, str(REPO_ROOT / "tools" / "qa-validate-output"), "--schema", "BugReport", "--input", str(bug_file)],
                check=True,
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertTrue(json.loads(val_proc.stdout)["valid"])

            db_path = tmp_path / "trace.db"
            subprocess.run(
                [
                    sys.executable,
                    str(REPO_ROOT / "tools" / "qa-trace"),
                    "record",
                    "--db",
                    str(db_path),
                    "--req",
                    "DMS-88",
                    "--risk",
                    "dms-autorepair",
                    "--tests",
                    "test_ro_invoice",
                    "--status",
                    "passed",
                ],
                check=True,
                capture_output=True,
                text=True,
                env=env,
            )
            qry_proc = subprocess.run(
                [sys.executable, str(REPO_ROOT / "tools" / "qa-trace"), "query", "--db", str(db_path), "--req", "DMS-88"],
                check=True,
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(json.loads(qry_proc.stdout)["total"], 1)


class TestMultiDomainScannerAndHydrator(unittest.TestCase):
    def test_detects_healthcare_insurance_dms_magento_booking_and_uncovered(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)

            # 1. Healthcare PII
            hc = base / "healthcare"
            hc.mkdir()
            (hc / "pyproject.toml").write_text('[project]\ndependencies=["fastapi","pytest"]', encoding="utf-8")
            (hc / "patient_fhir_records.py").write_text(
                "class PatientRecord:\n    mrn: str\n    ssn: str\n    hipaa_consent: bool\n",
                encoding="utf-8",
            )
            hc_rep = discover_project(hc, qa_root=REPO_ROOT)
            self.assertIn("healthcare-pii", hc_rep.domain_verticals)
            self.assertIn("pii-healthcare-qa", hc_rep.recommended_skills)
            self.assertIn("pii-data-protection", hc_rep.compliance_signals)

            # 2. Insurance Desktop (WPF) + Web Portal (React)
            ins = base / "insurance"
            ins.mkdir()
            (ins / "AdjusterClient.csproj").write_text("<Project><PropertyGroup><UseWPF>true</UseWPF></PropertyGroup></Project>", encoding="utf-8")
            (ins / "ClaimUnderwriting.cs").write_text("public class ClaimPolicy { decimal premium; }", encoding="utf-8")
            (ins / "package.json").write_text(json.dumps({"dependencies": {"react": "19.0.0"}}), encoding="utf-8")
            ins_rep = discover_project(ins, qa_root=REPO_ROOT)
            self.assertIn("desktop", ins_rep.app_surfaces)
            self.assertIn("web-spa", ins_rep.app_surfaces)
            self.assertIn("insurance-desktop-web", ins_rep.domain_verticals)
            self.assertIn("desktop-web-portal-qa", ins_rep.recommended_skills)

            # 3. Auto-Repair DMS
            dms = base / "dms"
            dms.mkdir()
            (dms / "repair_order_service.py").write_text(
                "class RepairOrder:\n    vin: str\n    service_bay: int\n    parts_inventory: list\n    estimate: float\n",
                encoding="utf-8",
            )
            dms_rep = discover_project(dms, qa_root=REPO_ROOT)
            self.assertIn("dms-autorepair", dms_rep.domain_verticals)
            self.assertIn("dms-lifecycle-qa", dms_rep.recommended_skills)

            # 4. Magento 2 E-Commerce
            mag = base / "magento"
            (mag / "etc").mkdir(parents=True)
            (mag / "composer.json").write_text(json.dumps({"require": {"magento/product-community-edition": "2.4.7"}}), encoding="utf-8")
            (mag / "etc" / "webapi.xml").write_text('<routes><route url="/V1/carts/mine" method="GET"/></routes>', encoding="utf-8")
            (mag / "etc" / "schema.graphqls").write_text("type Cart { id: ID! sku: String }", encoding="utf-8")
            mag_rep = discover_project(mag, qa_root=REPO_ROOT)
            self.assertIn("magento2", mag_rep.frameworks)
            self.assertIn("ecommerce-magento", mag_rep.domain_verticals)
            self.assertIn("/V1/carts/mine", mag_rep.detected_routes)
            self.assertIn("ecommerce-magento-qa", mag_rep.recommended_skills)

            # 5. Angular Ticket Booking + Non-standard gRPC proto uncovered tech
            book = base / "booking"
            book.mkdir()
            (book / "angular.json").write_text("{}", encoding="utf-8")
            (book / "package.json").write_text(
                json.dumps({"dependencies": {"@angular/core": "19.0.0"}, "devDependencies": {"@playwright/test": "1.56.0"}}),
                encoding="utf-8",
            )
            (book / "seat_lock_timer.ts").write_text(
                "export class SeatMapReservation { hold_expiry = 600; ticket = true; }",
                encoding="utf-8",
            )
            (book / "tickets.proto").write_text("syntax = 'proto3';", encoding="utf-8")
            book_rep = discover_project(book, qa_root=REPO_ROOT)
            self.assertIn("angular", book_rep.frameworks)
            self.assertIn("booking-spa", book_rep.domain_verticals)
            self.assertIn("booking-concurrency-qa", book_rep.recommended_skills)
            self.assertIn("grpc", book_rep.uncovered_technologies)

    def test_generated_project_mcp_server_and_ai_hydration_bundle(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            app_dir = Path(tmp) / "dms-app"
            app_dir.mkdir()
            (app_dir / "pyproject.toml").write_text('[project]\ndependencies=["pytest"]', encoding="utf-8")
            (app_dir / "repair_order.py").write_text(
                "class RepairOrder:\n    vin: str\n    service_bay: int\n    parts_inventory: str\n",
                encoding="utf-8",
            )
            (app_dir / "tickets.proto").write_text("syntax = 'proto3';", encoding="utf-8")

            # Mock AI CLI script that reads hydration-prompt.md from stdin and returns a HydrationBundle JSON
            mock_cli = Path(tmp) / "mock_ai_cli.py"
            mock_cli.write_text(
                """import json, sys
_prompt = sys.stdin.read()
bundle = {
  "product_summary": "Auto-repair DMS managing VIN check-in, estimates, parts, and invoicing.",
  "auth_mechanism": "JWT bearer + role RBAC (Advisor, Technician, Parts, Cashier)",
  "test_data_seeding": "python3 scripts/seed_ro.py --synthetic",
  "critical_business_flows": ["VIN check-in -> Estimate approval -> Parts allocation -> Invoice payment"],
  "smoke_command": "pytest -m smoke",
  "regression_command": "pytest",
  "state_machines": ["DRAFT -> ESTIMATE_SENT -> APPROVED -> IN_BAY -> INVOICED -> CLOSED"],
  "pii_and_compliance_rules": ["Mask customer phone/email in logs and HARs"],
  "placeholder_values": {
    "CRITICAL_ENTITIES": "RepairOrder, VehicleVIN, ServiceEstimate, PartsReservation",
    "SAMPLE_ROUTES": "/api/repair-orders, /api/estimates, /api/parts/reserve",
    "TEST_COMMANDS": "pytest -m smoke | pytest"
  },
  "synthesized_skills": [
    {
      "name": "grpc-service-qa",
      "description": "Test gRPC protobuf contracts, deadlines, status codes, and backward compatibility in DMS microservices. Use when testing .proto services.",
      "target_technology": "grpc",
      "workflow_steps": ["Validate .proto backward compatibility", "Test deadline exceeded and UNAUTHENTICATED status codes"],
      "edge_cases": ["Missing required proto fields", "Oversized stream payloads"],
      "checklist_items": ["Protobuf wire compatibility verified", "Deadline/cancellation tested"],
      "trigger_prompts": ["Test our gRPC protobuf endpoints for deadline and error codes", "Audit .proto service compatibility"]
    }
  ]
}
print(json.dumps(bundle))
""",
                encoding="utf-8",
            )

            # Run full install.py --hydrate --ai-cmd
            subprocess.run(
                [
                    sys.executable,
                    str(REPO_ROOT / "bin" / "install.py"),
                    "--hydrate",
                    "--ai-cmd",
                    f"{sys.executable} {mock_cli}",
                    "--agent",
                    "all",
                    "--target",
                    str(app_dir),
                ],
                check=True,
                capture_output=True,
                text=True,
            )

            # 1. Placeholders hydrated cleanly with zero {{...}} remaining
            qa_ctx = (app_dir / ".agents" / "qa-context.md").read_text(encoding="utf-8")
            self.assertIn("Auto-repair DMS managing VIN check-in", qa_ctx)
            self.assertNotIn("{{", qa_ctx)

            dms_skill = (app_dir / ".agents" / "skills" / "dms-lifecycle-qa" / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("RepairOrder, VehicleVIN", dms_skill)
            self.assertNotIn("{{STATE_MACHINES}}", dms_skill)

            # 2. Missing skill synthesized and spec-valid!
            grpc_skill = app_dir / ".agents" / "skills" / "grpc-service-qa" / "SKILL.md"
            self.assertTrue(grpc_skill.is_file())
            lint = validate_skills_dir(app_dir / ".agents" / "skills")
            self.assertTrue(lint["valid"], f"Hydrated skills invalid: {lint['errors']}")

            # 3. OpenTelemetry traces & SQLite traceability written
            traces_file = app_dir / ".agents" / "telemetry" / "traces.jsonl"
            self.assertTrue(traces_file.is_file())
            trace_rows = query_traceability(db_path=app_dir / ".agents" / "traceability.db", requirement_id="QA-HYDRATION")
            self.assertEqual(trace_rows["total"], 1)

            # 4. Generated project_mcp.py responds over stdio JSON-RPC with synthetic fixtures & allowlisted commands
            proj_mcp = app_dir / ".agents" / "mcp" / "project_mcp.py"
            self.assertTrue(proj_mcp.is_file())
            mcp_cfg = json.loads((app_dir / ".mcp.json").read_text(encoding="utf-8"))
            self.assertIn("project-qa", mcp_cfg["mcpServers"])
            self.assertIn("qa-toolbox", mcp_cfg["mcpServers"])

            mcp_reqs = [
                {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25"}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "get_project_qa_profile", "arguments": {}}},
                {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "generate_domain_test_fixtures", "arguments": {"domain": "dms-autorepair"}}},
                {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "run_project_smoke_tests", "arguments": {"command": "rm -rf /"}}},
            ]
            proc = subprocess.run(
                [sys.executable, str(proj_mcp)],
                input="\n".join(json.dumps(r) for r in mcp_reqs) + "\n",
                text=True,
                capture_output=True,
                timeout=15,
                check=True,
            )
            resps = {r["id"]: r for r in (json.loads(line) for line in proc.stdout.strip().splitlines())}
            tool_names = {t["name"] for t in resps[2]["result"]["tools"]}
            self.assertIn("generate_domain_test_fixtures", tool_names)

            profile_sc = resps[3]["result"]["structuredContent"]
            self.assertIn("Auto-repair DMS", profile_sc["qa_context"])

            fix_sc = resps[4]["result"]["structuredContent"]
            self.assertTrue(fix_sc["synthetic_only"])
            self.assertIn("vin", fix_sc["fixture"])

            # Non-allowlisted shell command must be rejected!
            self.assertTrue(resps[5]["result"]["isError"])

    def test_qa_toolbox_mcp_v2_tools_with_otel(self) -> None:
        server_path = REPO_ROOT / "mcp" / "servers" / "qa-toolbox-mcp" / "server.py"
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            tel_dir = tmp_path / "otel"
            db_path = tmp_path / "trace.db"
            reqs = [
                {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25"}},
                {
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": "tools/call",
                    "params": {
                        "name": "validate_qa_output",
                        "arguments": {
                            "schema_name": "BugReport",
                            "payload": {
                                "title": "Leaked JWT in bug",
                                "severity": "Critical",
                                "environment": "prod",
                                "reproducibility": "Always",
                                "steps_to_reproduce": ["Open console"],
                                "expected_result": "Masked",
                                "actual_result": "Raw token",
                                "sanitized_evidence": f"Bearer {SAMPLE_JWT}",
                            },
                        },
                    },
                },
                {
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {
                        "name": "record_traceability_link",
                        "arguments": {
                            "action": "record",
                            "db_path": str(db_path),
                            "requirement_id": "MAG-102",
                            "risk_domain": "ecommerce-magento",
                            "test_ids": ["test_guest_cart_merge"],
                            "execution_status": "passed",
                        },
                    },
                },
            ]
            env = {**os.environ, "QA_TELEMETRY_DIR": str(tel_dir)}
            proc = subprocess.run(
                [sys.executable, str(server_path)],
                input="\n".join(json.dumps(r) for r in reqs) + "\n",
                text=True,
                capture_output=True,
                timeout=15,
                check=True,
                env=env,
            )
            resps = {r["id"]: r for r in (json.loads(line) for line in proc.stdout.strip().splitlines())}
            # BugReport containing raw JWT must fail Pydantic validation
            self.assertTrue(resps[2]["result"]["isError"])
            # Traceability link succeeds with structuredContent and writes OTel spans
            self.assertFalse(resps[3]["result"]["isError"])
            self.assertEqual(resps[3]["result"]["structuredContent"]["record"]["requirement_id"], "MAG-102")
            self.assertTrue((tel_dir / "traces.jsonl").is_file())


if __name__ == "__main__":
    unittest.main()
