"""Unit & integration tests for SOTA platform capabilities: polyglot AST/lexer, SARIF, YAML OpenAPI, Pydantic, OTel, onboarding, plugins, and single-source CLI."""

from __future__ import annotations

import io
import json
import sqlite3
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "tools"))

from qa_toolbox import (
    analyze_git_diff_risk,
    cli,
    compare_openapi_files,
    contract_diff_to_sarif,
    diff_risk_to_sarif,
    export_model_json_schema,
    generate_contract_test_vectors,
    get_validation_backend,
    new_trace_context,
    onboard_repository,
    parse_traceparent,
    qa_span,
    query_flake_history,
    record_test_run,
    scan_test_antipatterns,
    summarize_report_with_traces,
    validate_agent_output,
    validate_contract,
    validate_skills_dir,
)


class TestSotaPlatform(unittest.TestCase):
    def test_polyglot_per_hunk_ast_ts_lexer_and_repo_docstring_filter(self) -> None:
        # 1. Disconnected Python hunks: fragment 'except:' must not abort AST SQLi detection in another hunk
        multi_hunk_diff = (
            "diff --git a/api/query.py b/api/query.py\n"
            "+++ b/api/query.py\n"
            "@@ -10,2 +10,2 @@\n"
            "+    except ValueError:\n"
            "+        pass\n"
            "@@ -42,3 +42,3 @@\n"
            "+def fetch_order(cur, oid: str):\n"
            "+    return cur.execute(f'SELECT * FROM orders WHERE id = {oid}')\n"
        )
        res = analyze_git_diff_risk(diff_text=multi_hunk_diff)
        blk_rules = {f["rule"] for f in res["blocking_findings"]}
        self.assertIn("sql_injection_ast", blk_rules)
        sqli_finding = next(f for f in res["blocking_findings"] if f["rule"] == "sql_injection_ast")
        self.assertGreaterEqual(sqli_finding["line"], 42)

        # 2. Pure docstring edit in local repo suppresses missing_test_changes FP
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / "app").mkdir()
            py_file = repo / "app" / "core.py"
            py_file.write_text(
                '"""Updated documentation.\n\nDetails added cleanly.\n"""\n\ndef ok() -> int:\n    return 1\n',
                encoding="utf-8",
            )
            doc_diff = (
                "diff --git a/app/core.py b/app/core.py\n"
                "+++ b/app/core.py\n"
                "@@ -1,3 +1,4 @@\n"
                '+"""Updated documentation.\n'
                "+\n"
                "+Details added cleanly.\n"
                '+"""\n'
            )
            doc_res = analyze_git_diff_risk(diff_text=doc_diff, repo_path=repo)
            self.assertFalse(doc_res["missing_test_changes"])
            self.assertEqual(doc_res["app_files_changed"], [])

        # 3. TS/JS multi-line waitForTimeout caught, while comments/strings ignored; XSS + SQL template caught
        ts_test = """
        // await page.waitForTimeout(999);
        const note = "do not use waitForTimeout(500)";
        test('checkout', async ({ page }) => {
          await page
            .waitForTimeout(
              400
            );
        });
        """
        ts_findings = scan_test_antipatterns(ts_test, file_path="tests/e2e/checkout.spec.ts")
        self.assertEqual(len(ts_findings), 1)
        self.assertEqual(ts_findings[0]["rule"], "fixed_sleep")

        ts_app_diff = (
            "diff --git a/src/routes/users.ts b/src/routes/users.ts\n"
            "+++ b/src/routes/users.ts\n"
            "@@ -1,6 +1,6 @@\n"
            "+router.post('/users', async (req, res) => {\n"
            "+  const q = `SELECT * FROM users WHERE name = '${req.body.name}'`;\n"
            "+  el.innerHTML = req.body.bio;\n"
            "+});\n"
        )
        ts_res = analyze_git_diff_risk(diff_text=ts_app_diff)
        ts_rules = {f["rule"] for f in ts_res["blocking_findings"]}
        self.assertIn("sql_injection_ts", ts_rules)
        self.assertIn("dom_xss_risk_ts", ts_rules)
        adv_rules = {f["rule"] for f in ts_res["advisory_findings"]}
        self.assertIn("api_contract_ts", adv_rules)

        # SARIF 2.1.0 conversion
        sarif = diff_risk_to_sarif(ts_res)
        self.assertEqual(sarif["version"], "2.1.0")
        self.assertGreaterEqual(len(sarif["runs"][0]["results"]), 2)

    def test_yaml_openapi_contract_diff_allof_oneof_vectors_and_sarif(self) -> None:
        base_yaml = """
openapi: "3.0.3"
components:
  schemas:
    PaymentReq:
      type: object
      required:
        - amount
      properties:
        amount:
          type: integer
          minimum: 10
        method:
          oneOf:
            - type: string
            - type: integer
paths:
  /payments:
    post:
      security:
        - bearerAuth: []
      requestBody:
        required: true
        content:
          application/json:
            schema:
              allOf:
                - $ref: "#/components/schemas/PaymentReq"
                - type: object
                  properties:
                    currency:
                      type: string
                      enum: [USD, EUR]
      responses:
        "201":
          content:
            application/json:
              schema:
                type: object
                properties:
                  id:
                    type: string
        """
        pr_yaml = """
openapi: "3.0.3"
components:
  schemas:
    PaymentReq:
      type: object
      required:
        - amount
      properties:
        amount:
          type: integer
          minimum: 10
        method:
          oneOf:
            - type: string
paths:
  /payments:
    post:
      security:
        - bearerAuth: []
      requestBody:
        required: true
        content:
          application/json:
            schema:
              allOf:
                - $ref: "#/components/schemas/PaymentReq"
                - type: object
                  required: [currency]
                  properties:
                    currency:
                      type: string
                      enum: [USD]
      responses:
        "201":
          content:
            application/json:
              schema:
                type: object
                properties:
                  id:
                    type: string
        """
        with tempfile.TemporaryDirectory() as tmp:
            p_base = Path(tmp) / "openapi-base.yaml"
            p_pr = Path(tmp) / "openapi-pr.yaml"
            p_base.write_text(base_yaml, encoding="utf-8")
            p_pr.write_text(pr_yaml, encoding="utf-8")

            res = compare_openapi_files(p_base, p_pr)
            self.assertTrue(res["breaking"])
            rules = {c["rule"] for c in res["breaking_changes"]}
            self.assertIn("UNION_VARIANT_REMOVED", rules)
            self.assertIn("ENUM_VALUE_REMOVED", rules)
            self.assertIn("REQUIRED_REQUEST_FIELD_ADDED", rules)

            sarif = contract_diff_to_sarif(res, spec_uri="openapi-pr.yaml")
            self.assertEqual(sarif["version"], "2.1.0")
            self.assertGreaterEqual(len(sarif["runs"][0]["results"]), 3)

            from qa_toolbox.contract_diff import parse_openapi_text

            vectors = generate_contract_test_vectors(parse_openapi_text(base_yaml))
            vcats = {v["category"] for v in vectors}
            self.assertIn("MISSING_AUTH_401", vcats)
            self.assertIn("MISSING_REQUIRED_FIELD_400", vcats)
            self.assertIn("INVALID_ENUM_400", vcats)
            self.assertIn("NUMERIC_BOUNDARY_400", vcats)

    def test_pydantic_dual_models_and_opentelemetry_trace_correlation(self) -> None:
        envelope = {
            "schema_version": "1.0",
            "skill": "pr-test-review",
            "summary": "Caught missing 403 ownership check",
            "risk_level": "CRITICAL",
            "findings": [
                {
                    "file": "api/orders.py",
                    "category": "idor",
                    "severity": "critical",
                    "summary": "Missing owner verification",
                }
            ],
            "human_review_required": True,
        }
        validated = validate_agent_output(envelope)
        self.assertEqual(validated["skill"], "pr-test-review")
        schema = export_model_json_schema("agent_output")
        self.assertIn("title", schema)
        with self.assertRaises(ValueError):
            validate_contract("agent_output", {"skill": "only"})
        self.assertIn(get_validation_backend(), {"pydantic-v2", "stdlib-contract"})

        tctx = new_trace_context()
        parsed_tp = parse_traceparent(tctx["traceparent"])
        self.assertIsNotNone(parsed_tp)
        self.assertEqual(parsed_tp["trace_id"], tctx["trace_id"])

        with tempfile.TemporaryDirectory() as tmp:
            spans_path = Path(tmp) / "spans.jsonl"
            with qa_span("test.checkout", attributes={"order_id": "123", "token": "ignore"}, trace_log_path=spans_path, trace_id=tctx["trace_id"]):
                pass
            span_line = json.loads(spans_path.read_text(encoding="utf-8").strip())
            self.assertNotIn("token", span_line["attributes"])

            har_path = Path(tmp) / "trace.sanitized.har"
            har_path.write_text(
                json.dumps(
                    {
                        "log": {
                            "entries": [
                                {
                                    "time": 450,
                                    "request": {
                                        "method": "POST",
                                        "url": "https://api.example.com/checkout",
                                        "headers": [{"name": "traceparent", "value": tctx["traceparent"]}],
                                    },
                                    "response": {"status": 500, "headers": []},
                                }
                            ]
                        }
                    }
                ),
                encoding="utf-8",
            )
            xml_path = Path(tmp) / "junit.xml"
            xml_path.write_text(
                f'<testsuite tests="1" time="0.5"><testcase name="test_checkout"><failure message="500 traceparent={tctx["traceparent"]}"/></testcase></testsuite>',
                encoding="utf-8",
            )
            rep = summarize_report_with_traces(xml_path, har_path=har_path, spans_path=spans_path)
            self.assertIn(tctx["trace_id"], rep["trace_ids"])
            corr = rep["trace_correlation"]["correlated_failures"]
            self.assertEqual(len(corr), 1)
            self.assertEqual(corr[0]["http_requests"][0]["status"], 500)
            self.assertEqual(corr[0]["backend_spans"][0]["name"], "test.checkout")

            # Also verify legacy DB without trace_id migrates automatically cleanly
            db_path = Path(tmp) / "legacy.db"
            conn = sqlite3.connect(db_path)
            conn.executescript(
                """
                CREATE TABLE test_runs (id INTEGER PRIMARY KEY AUTOINCREMENT, run_at TEXT NOT NULL, branch TEXT NOT NULL DEFAULT '', commit_sha TEXT NOT NULL DEFAULT '', report_format TEXT NOT NULL);
                CREATE TABLE test_outcomes (id INTEGER PRIMARY KEY AUTOINCREMENT, run_id INTEGER NOT NULL, test_name TEXT NOT NULL, status TEXT NOT NULL, duration_ms REAL NOT NULL DEFAULT 0, error_signature TEXT NOT NULL DEFAULT '');
                """
            )
            conn.close()
            record_test_run(xml_path, db_path=db_path)
            hist = query_flake_history(db_path=db_path, min_runs=1)
            self.assertEqual(hist["tests"][0]["latest_trace_id"], tctx["trace_id"])

    def test_universal_onboarding_and_community_plugin_spi(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "medvidi-portal"
            (repo / "src").mkdir(parents=True)
            (repo / "migrations").mkdir()
            (repo / "package.json").write_text(
                json.dumps(
                    {
                        "dependencies": {"@angular/core": "19.0.0", "express": "4.21.0"},
                        "devDependencies": {"@playwright/test": "1.66.1"},
                        "scripts": {"test": "playwright test", "typecheck": "tsc --noEmit"},
                    }
                ),
                encoding="utf-8",
            )
            (repo / ".env.example").write_text("DATABASE_URL=postgres://user:pass@localhost/med\n", encoding="utf-8")
            (repo / "src" / "patient_routes.ts").write_text(
                "export interface PatientChart { patient_id: string; ssn: string; }\n"
                "router.post('/api/appointments/book', (req, res) => {});\n",
                encoding="utf-8",
            )
            (repo / "migrations" / "001_init.sql").write_text(
                "CREATE TABLE patient_appointments (id INT PRIMARY KEY, patient_id INT);\n",
                encoding="utf-8",
            )

            onb = onboard_repository(repo, write_artifacts=True, generate_missing_skills=True)
            ctx = onb["context"]
            self.assertEqual(ctx["extracted_endpoints"][0]["path"], "/api/appointments/book")
            self.assertIn("patient_appointments", ctx["extracted_models"])
            self.assertIn("healthcare-pii-qa", onb["generated_skills"])
            self.assertIn("booking-frontend-qa", onb["generated_skills"])
            self.assertTrue((repo / ".agents" / "qa-context.md").is_file())
            self.assertTrue((repo / ".agents" / "project-context.json").is_file())

            lint_res = validate_skills_dir(repo / ".agents" / "skills")
            self.assertTrue(lint_res["valid"], lint_res["errors"])

            # Generated custom plugin rule in .agents/qa-rules must fire during analyze_git_diff_risk!
            diff = (
                "diff --git a/src/intake.py b/src/intake.py\n"
                "+++ b/src/intake.py\n"
                "@@ -1,2 +1,2 @@\n"
                "+def load_patient(patient_id: str, ssn: str):\n"
                "+    return {'id': patient_id}\n"
            )
            risk = analyze_git_diff_risk(diff_text=diff, repo_path=repo)
            adv_rules = {f["rule"] for f in risk["advisory_findings"]}
            self.assertIn("healthcare_phi_surface", adv_rules)

    def test_single_source_cli_entrypoints_direct(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            diff_file = tdir / "d.diff"
            diff_file.write_text(
                "diff --git a/tests/e2e.spec.ts b/tests/e2e.spec.ts\n+++ b/tests/e2e.spec.ts\n+await page.waitForTimeout(100);\n",
                encoding="utf-8",
            )
            sarif_out = tdir / "out.sarif"
            buf = io.StringIO()
            with redirect_stdout(buf):
                ec = cli.diff_risk_main(
                    ["--diff-file", str(diff_file), "--use-cache", "--cache-dir", str(tdir / "cache"), "--sarif-out", str(sarif_out), "--fail-on-blocking"]
                )
            self.assertEqual(ec, 1)
            self.assertTrue(sarif_out.is_file())

            buf2 = io.StringIO()
            with redirect_stdout(buf2):
                ec2 = cli.onboard_main(["--target", str(REPO_ROOT), "--json"])
            self.assertEqual(ec2, 0)
            self.assertIn("context", json.loads(buf2.getvalue()))

            # Contract diff YAML via CLI + generate-vectors
            b_yaml = tdir / "b.yaml"
            p_yaml = tdir / "p.yaml"
            b_yaml.write_text('openapi: "3.0.3"\npaths:\n  /a:\n    get:\n      responses:\n        "200": {}\n', encoding="utf-8")
            p_yaml.write_text('openapi: "3.0.3"\npaths:\n  /a:\n    post:\n      responses:\n        "201": {}\n', encoding="utf-8")
            buf3 = io.StringIO()
            with redirect_stdout(buf3):
                ec3 = cli.contract_diff_main(["--base", str(b_yaml), "--pr", str(p_yaml), "--generate-vectors", "--json", "--fail-on-breaking"])
            self.assertEqual(ec3, 1)
            self.assertIn("generated_vectors", json.loads(buf3.getvalue()))

            # Agent output validation CLI via stdin mock
            payload = json.dumps(
                {
                    "schema_version": "1.0",
                    "skill": "pr-test-review",
                    "summary": "Verified",
                    "risk_level": "LOW",
                    "findings": [],
                    "human_review_required": True,
                }
            )
            buf4 = io.StringIO()
            with patch.object(sys, "stdin", io.StringIO(payload)), redirect_stdout(buf4):
                ec4 = cli.validate_agent_output_main(["-"])
            self.assertEqual(ec4, 0)
            self.assertTrue(json.loads(buf4.getvalue())["valid"])

            # Flake tracker CLI
            xml_p = tdir / "r.xml"
            xml_p.write_text('<testsuite tests="1"><testcase name="t1"/></testsuite>', encoding="utf-8")
            db_p = tdir / "f.db"
            buf5 = io.StringIO()
            with redirect_stdout(buf5):
                ec5 = cli.flake_tracker_main(["--report", str(xml_p), "--db", str(db_p), "--min-runs", "1", "--quarantine-check", "--json"])
            self.assertEqual(ec5, 0)
            self.assertEqual(json.loads(buf5.getvalue())["history"]["tests"][0]["classification"], "STABLE")

            # Remaining single-source CLI entrypoints (doctor, validate-skills, eval-skills, install, budget, pr-comment, report-summary, har)
            for fn, argv in (
                (cli.doctor_main, ["--target", str(REPO_ROOT), "--json"]),
                (cli.validate_skills_main, ["--json"]),
                (cli.eval_skills_main, ["--json"]),
                (cli.install_main, ["--list"]),
                (cli.budget_main, ["--model", "gemini-2.5-flash", "--input-tokens", "500", "--output-tokens", "100", "--duration-ms", "200", "--json"]),
                (cli.report_summary_main, ["--input", str(xml_p), "--markdown"]),
            ):
                out_buf = io.StringIO()
                with redirect_stdout(out_buf):
                    self.assertEqual(fn(argv), 0)

            out_md = tdir / "pr_comment.md"
            cli.pr_comment_main(["--out", str(out_md)])
            self.assertTrue(out_md.is_file())

            # Exercise human-readable / SARIF stdout / budget summarize branches in cli.py
            har_in = tdir / "in.har"
            har_in.write_text(json.dumps({"log": {"entries": []}}), encoding="utf-8")
            log_file = tdir / "budget.jsonl"
            for fn, argv in (
                (cli.diff_risk_main, ["--diff-file", str(diff_file)]),
                (cli.diff_risk_main, ["--diff-file", str(diff_file), "--sarif"]),
                (cli.har_sanitizer_main, ["--in", str(har_in), "--inspect"]),
                (cli.contract_diff_main, ["--base", str(b_yaml), "--pr", str(p_yaml), "--sarif"]),
                (cli.contract_diff_main, ["--base", str(b_yaml), "--pr", str(p_yaml), "--generate-vectors"]),
                (cli.budget_main, ["--model", "claude-sonnet-4", "--input-tokens", "100", "--output-tokens", "50", "--duration-ms", "100", "--log-file", str(log_file)]),
                (cli.budget_main, ["--summarize", "--log-file", str(log_file)]),
                (cli.flake_tracker_main, ["--db", str(db_p), "--min-runs", "1"]),
                (cli.onboard_main, ["--target", str(REPO_ROOT)]),
                (cli.doctor_main, ["--target", str(REPO_ROOT)]),
                (cli.validate_skills_main, []),
                (cli.eval_skills_main, []),
            ):
                b = io.StringIO()
                with redirect_stdout(b):
                    fn(argv)

    def test_pydantic_and_otel_stdlib_fallbacks_plugins_and_installer(self) -> None:
        from qa_toolbox import _paths, installer, models, plugins, telemetry

        self.assertTrue((_paths.resolve_qa_root() / "skills").is_dir())
        self.assertTrue(_paths.resolve_asset("skills").is_dir())

        with tempfile.TemporaryDirectory() as tmp:
            troot = Path(tmp)
            pkg = troot / "app"
            pkg.mkdir()
            (pkg / "package.json").write_text(json.dumps({"dependencies": {"react": "19.0.0"}, "devDependencies": {"@playwright/test": "1.66.1"}}), encoding="utf-8")

            out_buf = io.StringIO()
            with redirect_stdout(out_buf):
                self.assertEqual(installer.installer_main(["--auto", "--agent", "all", "--copy", "--target", str(pkg)]), 0)
                self.assertEqual(installer.installer_main(["--doctor", "--target", str(pkg)]), 0)
            self.assertTrue((pkg / ".agents" / "qa-context.md").is_file())
            self.assertTrue((pkg / ".agents" / "hooks.json").is_file())

            # Test bad custom JSON rule skipped cleanly & entry_points SPI
            rules_dir = pkg / ".agents" / "qa-rules"
            rules_dir.mkdir(parents=True, exist_ok=True)
            (rules_dir / "bad.json").write_text("{broken", encoding="utf-8")
            (rules_dir / "custom.json").write_text(json.dumps({"rules": [{"id": "r1", "pattern": "billing", "scope": "path"}]}), encoding="utf-8")

            class _FakeEP:
                name = "fake_ep"
                def load(self):
                    return lambda: [{"id": "ep_rule", "pattern": "claim", "scope": "added_line", "severity": "HIGH"}]

            with patch("importlib.metadata.entry_points", return_value=[_FakeEP()]):
                loaded = plugins.load_custom_qa_rules(repo_path=pkg)
            self.assertGreaterEqual(len(loaded), 2)

        with patch.object(models, "HAS_PYDANTIC", False), patch.object(telemetry, "HAS_OTEL", False):
            self.assertEqual(models.get_validation_backend(), "stdlib-contract")
            self.assertEqual(telemetry.get_telemetry_backend(), "w3c-tracecontext-stdlib")
            ok_out = models.validate_agent_output(
                {
                    "schema_version": "1.0",
                    "skill": "pr-test-review",
                    "summary": "Fallback validated",
                    "risk_level": "MEDIUM",
                    "findings": [{"file": "app.py", "category": "auth", "severity": "high", "summary": "Missing 403"}],
                    "human_review_required": True,
                }
            )
            self.assertEqual(ok_out["risk_level"], "MEDIUM")
            self.assertIn("required", models.export_model_json_schema("diff_risk"))
            with self.assertRaises(ValueError):
                models.validate_contract("diff_risk", {"files_changed": True, "overall_risk": "LOW", "app_files_changed": [], "test_files_changed": [], "missing_test_changes": False, "high_risk_areas": [], "test_antipatterns": [], "secret_alerts": [], "blocking_findings": [], "advisory_findings": [], "recommended_skills": []})
            with self.assertRaises(ValueError):
                models.validate_contract("budget", {"model": "x", "status": "BOGUS", "input_tokens": 0, "output_tokens": 0, "total_tokens": 0, "duration_ms": 0, "estimated_cost_usd": 0, "within_budget": True})
            with qa_span("stdlib.span", attributes={"case": "ci"}) as sp:
                self.assertEqual(sp["backend"], "w3c-tracecontext-stdlib")


if __name__ == "__main__":
    unittest.main()
