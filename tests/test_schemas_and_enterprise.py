"""Tests for JSON output schemas, SHA-256 caching, PII privacy audit, quarantine lifecycle, and manifest versions."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "tools"))

from qa_toolbox import (
    analyze_git_diff_risk,
    audit_synthetic_payload,
    compare_openapi_specs,
    evaluate_run_budget,
    generate_edge_cases,
    query_flake_history,
    record_test_run,
    run_with_cache,
    suggest_quarantine_actions,
    summarize_report,
    validate_manifest_schemas,
)


def _assert_matches_schema(case: unittest.TestCase, data: Any, schema: dict[str, Any], path: str = "$") -> None:
    expected_type = schema.get("type")
    if expected_type == "object":
        case.assertIsInstance(data, dict, f"{path}: expected object")
        for req in schema.get("required", []):
            case.assertIn(req, data, f"{path}: missing required key '{req}'")
        props = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            extra = set(data.keys()) - set(props.keys())
            case.assertFalse(extra, f"{path}: unexpected extra keys {extra}")
        for key, val in data.items():
            if key in props:
                _assert_matches_schema(case, val, props[key], f"{path}.{key}")
    elif expected_type == "array":
        case.assertIsInstance(data, list, f"{path}: expected array")
        item_schema = schema.get("items")
        if item_schema:
            for idx, item in enumerate(data):
                _assert_matches_schema(case, item, item_schema, f"{path}[{idx}]")
    elif expected_type == "string":
        case.assertIsInstance(data, str, f"{path}: expected string")
    elif expected_type == "integer":
        case.assertIsInstance(data, int, f"{path}: expected integer")
        case.assertNotIsInstance(data, bool, f"{path}: bool is not integer")
    elif expected_type == "number":
        case.assertIsInstance(data, int | float, f"{path}: expected number")
        case.assertNotIsInstance(data, bool, f"{path}: bool is not number")
    elif expected_type == "boolean":
        case.assertIsInstance(data, bool, f"{path}: expected boolean")

    if "enum" in schema:
        case.assertIn(data, schema["enum"], f"{path}: value {data!r} not in {schema['enum']}")
    if "minimum" in schema and isinstance(data, int | float):
        case.assertGreaterEqual(data, schema["minimum"], f"{path}: below minimum")
    if "maximum" in schema and isinstance(data, int | float):
        case.assertLessEqual(data, schema["maximum"], f"{path}: above maximum")


class TestSchemasAndEnterprise(unittest.TestCase):
    def test_all_cli_outputs_conform_to_json_schemas(self) -> None:
        schemas_dir = REPO_ROOT / "schemas"
        diff_risk = analyze_git_diff_risk(
            diff_text="diff --git a/src/auth/login.ts b/src/auth/login.ts\n+++ b/src/auth/login.ts\n+export const x = 1;\n"
        )
        _assert_matches_schema(self, diff_risk, json.loads((schemas_dir / "diff_risk.schema.json").read_text(encoding="utf-8")))

        contract = compare_openapi_specs({"paths": {"/a": {"get": {"responses": {"200": {}}}}}}, {"paths": {}})
        _assert_matches_schema(self, contract, json.loads((schemas_dir / "contract_diff.schema.json").read_text(encoding="utf-8")))

        budget = evaluate_run_budget("gemini-2.5-flash", 1000, 300, 420.0, skill="pr-test-review")
        _assert_matches_schema(self, budget, json.loads((schemas_dir / "budget.schema.json").read_text(encoding="utf-8")))

        with tempfile.TemporaryDirectory() as tmp:
            xml = Path(tmp) / "run.xml"
            xml.write_text('<testsuite tests="1" time="0.2"><testcase name="t1" time="0.2"/></testsuite>', encoding="utf-8")
            rep = summarize_report(xml)
            _assert_matches_schema(self, rep, json.loads((schemas_dir / "report_summary.schema.json").read_text(encoding="utf-8")))

            db = Path(tmp) / "flakes.db"
            record_test_run(xml, db_path=db)
            record_test_run(xml, db_path=db)
            hist = query_flake_history(db_path=db, min_runs=2)
            _assert_matches_schema(self, hist, json.loads((schemas_dir / "flake_history.schema.json").read_text(encoding="utf-8")))

    def test_sha256_diff_cache_hit_and_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            calls = 0

            def _compute() -> dict[str, Any]:
                nonlocal calls
                calls += 1
                return {"ok": True, "calls": calls}

            res1, hit1, k1 = run_with_cache("diff a\n+1\n", namespace="test", compute_fn=_compute, cache_dir=tmp)
            res2, hit2, k2 = run_with_cache("diff a\r\n+1", namespace="test", compute_fn=_compute, cache_dir=tmp)
            self.assertFalse(hit1)
            self.assertTrue(hit2)
            self.assertEqual(k1, k2)
            self.assertEqual(calls, 1)
            self.assertEqual(res1, res2)

            diff_file = Path(tmp) / "sample.diff"
            diff_file.write_text("diff --git a/src/a.ts b/src/a.ts\n+++ b/src/a.ts\n+const ok = true;\n", encoding="utf-8")
            cache_dir = Path(tmp) / "cache"
            first = subprocess.run(
                [sys.executable, str(REPO_ROOT / "tools" / "qa-diff-risk"), "--diff-file", str(diff_file), "--use-cache", "--cache-dir", str(cache_dir)],
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertNotIn("CACHE HIT", first.stdout)
            second = subprocess.run(
                [sys.executable, str(REPO_ROOT / "tools" / "qa-diff-risk"), "--diff-file", str(diff_file), "--use-cache", "--cache-dir", str(cache_dir)],
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertIn("CACHE HIT", second.stdout)

    def test_synthetic_privacy_audit_and_quarantine_lifecycle(self) -> None:
        vectors = generate_edge_cases("all")
        self.assertTrue(audit_synthetic_payload(vectors)["clean"])

        unsafe = {
            "user": {"email": "jane.doe@company-prod.com", "phone": "415-867-5309", "ssn": "123-45-6789"},
        }
        audit = audit_synthetic_payload(unsafe)
        self.assertFalse(audit["clean"])
        rules = {v["rule"] for v in audit["violations"]}
        self.assertEqual(rules, {"non_synthetic_email", "non_reserved_phone", "real_looking_ssn"})

        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "history.db"
            pass_xml = Path(tmp) / "pass.xml"
            fail_xml = Path(tmp) / "fail.xml"
            pass_xml.write_text('<testsuite tests="1"><testcase name="test_checkout"/></testsuite>', encoding="utf-8")
            fail_xml.write_text('<testsuite tests="1"><testcase name="test_checkout"><failure message="timeout"/></testcase></testsuite>', encoding="utf-8")

            record_test_run(pass_xml, db_path=db)
            record_test_run(fail_xml, db_path=db)
            record_test_run(fail_xml, db_path=db)
            q1 = suggest_quarantine_actions(db_path=db, min_flaky_failures=2, consecutive_green_promote=5)
            self.assertEqual(len(q1["quarantine_candidates"]), 1)
            self.assertEqual(q1["quarantine_candidates"][0]["action"], "QUARANTINE")

            for _ in range(5):
                record_test_run(pass_xml, db_path=db)
            q2 = suggest_quarantine_actions(db_path=db, min_flaky_failures=2, consecutive_green_promote=5)
            self.assertEqual(len(q2["promote_candidates"]), 1)
            self.assertEqual(q2["promote_candidates"][0]["action"], "PROMOTE")

    def test_manifest_schema_versions_valid(self) -> None:
        res = validate_manifest_schemas(REPO_ROOT)
        self.assertTrue(res["valid"], f"Manifest schema errors: {res['errors']}")
        self.assertGreaterEqual(res["manifests_checked"], 5)

    def test_mutation_suite_and_external_dogfood_conform(self) -> None:
        mut_dir = REPO_ROOT / "examples" / "mutation-check"
        sys.path.insert(0, str(mut_dir))
        from run_mutations import run_mutation_suite

        mut_report = run_mutation_suite()
        self.assertTrue(mut_report["all_killed"])
        self.assertEqual(mut_report["mutants_killed"], 4)

        diff_schema = json.loads((REPO_ROOT / "schemas" / "diff_risk.schema.json").read_text(encoding="utf-8"))
        for fname in ("httpx-pr-3699.diff", "flask-pr-6133.diff"):
            diff_text = (REPO_ROOT / "examples" / "external-dogfood" / fname).read_text(encoding="utf-8")
            analysis = analyze_git_diff_risk(diff_text=diff_text)
            _assert_matches_schema(self, analysis, diff_schema)


if __name__ == "__main__":
    unittest.main()
