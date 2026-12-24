"""Single-source CLI entrypoints shared by console scripts (`pipx`/`uvx`) and `tools/qa-*` wrappers."""

from __future__ import annotations

import argparse
import json
import os
import runpy
import sys
from pathlib import Path

from . import __version__
from ._paths import resolve_qa_root
from .bootstrap import run_doctor
from .cache import run_with_cache
from .contract_diff import (
    compare_openapi_files,
    execute_contract_vectors,
    generate_contract_test_vectors,
    parse_openapi_text,
)
from .cost_tracker import evaluate_run_budget, record_budget_event, summarize_budget_log
from .diff_risk import _load_git_diff, analyze_git_diff_risk
from .evals_runner import run_skill_evals
from .flake_tracker import query_flake_history, record_test_run, suggest_quarantine_actions
from .har import inspect_har, sanitize_har
from .installer import installer_main
from .models import get_validation_backend, validate_agent_output, validate_contract
from .onboard import onboard_repository
from .pr_comment import build_pr_comment
from .reports import format_markdown_summary, summarize_report, summarize_report_with_traces
from .sarif import contract_diff_to_sarif, diff_risk_to_sarif
from .skills_lint import validate_skills_dir
from .telemetry import qa_span


def doctor_main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Diagnose QA toolkit setup, MCP server, skills, and workspace secret hygiene.")
    parser.add_argument("--target", default=".", help="Target workspace path to inspect")
    parser.add_argument("--qa-root", default=None, help="QA toolkit root directory (auto-resolved if omitted)")
    parser.add_argument("--json", action="store_true", help="Output JSON diagnostics")
    args = parser.parse_args(argv)
    report = run_doctor(qa_root=args.qa_root, target_dir=args.target)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        for chk in report["checks"]:
            status = "WARN" if chk.get("warning") else ("PASS" if chk["ok"] else "FAIL")
            print(f"[{status}] {chk['name']}: {chk['detail']}")
        print(f"\nDoctor overall ok={report['ok']}")
    return 0 if report["ok"] else 1


def _otel_log_path() -> str | None:
    val = os.environ.get("QA_OTEL_LOG", "").strip()
    return val or None


def diff_risk_main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Analyze git diff for QA risk domains, missing tests, and anti-patterns.")
    parser.add_argument("--repo", default=".", help="Path to git repository (default: current directory)")
    parser.add_argument("--base", default="HEAD", help="Git ref to diff against (default: HEAD)")
    parser.add_argument("--diff-file", help="Optional unified diff file instead of running git diff")
    parser.add_argument("--use-cache", action="store_true", help="Cache normalized diff risk output by SHA-256")
    parser.add_argument("--cache-dir", default=".qa-cache", help="Cache directory path (default: .qa-cache)")
    parser.add_argument("--fail-on-blocking", action="store_true", help="Exit 1 if blocking_findings is non-empty")
    parser.add_argument("--sarif", action="store_true", help="Emit SARIF 2.1.0 JSON to stdout (unless --sarif-out is used)")
    parser.add_argument("--sarif-out", help="Write SARIF 2.1.0 JSON to a file path")
    parser.add_argument("--json", action="store_true", help="Output structured JSON")
    args = parser.parse_args(argv)

    repo_arg = Path(args.repo)
    raw_diff = Path(args.diff_file).read_text(encoding="utf-8") if args.diff_file else _load_git_diff(repo_arg, args.base)
    repo_ctx = None if args.diff_file else repo_arg

    with qa_span(
        "qa.diff_risk",
        attributes={"base": args.base, "use_cache": bool(args.use_cache), "from_diff_file": bool(args.diff_file)},
        trace_log_path=_otel_log_path(),
    ):
        cache_hit = False
        if args.use_cache:
            report, cache_hit, _ = run_with_cache(
                raw_diff,
                namespace="diff_risk",
                compute_fn=lambda: analyze_git_diff_risk(diff_text=raw_diff, repo_path=repo_ctx),
                cache_dir=args.cache_dir,
                version=__version__,
            )
        else:
            report = analyze_git_diff_risk(diff_text=raw_diff, repo_path=repo_ctx)
        report = validate_contract("diff_risk", report)

    if args.sarif_out:
        sarif_doc = diff_risk_to_sarif(report)
        out_p = Path(args.sarif_out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(sarif_doc, indent=2) + "\n", encoding="utf-8")

    if args.sarif and not args.sarif_out:
        print(json.dumps(diff_risk_to_sarif(report), indent=2))
    elif args.json:
        print(json.dumps(report, indent=2))
    else:
        if cache_hit:
            print("[CACHE HIT — saved ~1,800 tokens]")
        print(
            f"Overall QA Risk: {report['overall_risk']} | Files Changed: {report['files_changed']} "
            f"| Blocking: {len(report['blocking_findings'])} | Advisory: {len(report['advisory_findings'])}"
        )
        print(f"App files: {len(report['app_files_changed'])} | Test files: {len(report['test_files_changed'])}")
        for item in report["blocking_findings"]:
            print(f"  - [BLOCKING:{item['confidence']}:{item['rule']}] {item['file']} — {item['message']}")
        for item in report["advisory_findings"]:
            print(f"  - [ADVISORY:{item['confidence']}:{item['rule']}] {item['file']} — {item['message']}")

    if args.fail_on_blocking and report["blocking_findings"]:
        return 1
    return 0


def har_sanitizer_main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Redact auth headers, cookies, tokens, and secrets from a .har file.")
    parser.add_argument("--in", dest="input_path", required=True, help="Path to input .har file")
    parser.add_argument("--out", dest="output_path", help="Path to write sanitized .har file")
    parser.add_argument("--extra-keys", default="", help="Comma-separated extra JSON/query keys to redact")
    parser.add_argument("--inspect", action="store_true", help="Inspect HTTP errors, slow requests, and leaks")
    parser.add_argument("--slow-ms", type=float, default=1000.0, help="Slow threshold in ms (default: 1000)")
    parser.add_argument("--json", action="store_true", help="Output JSON summary")
    args = parser.parse_args(argv)

    in_path = Path(args.input_path)
    if not in_path.is_file():
        print(f"Error: HAR file not found: {in_path}", file=sys.stderr)
        return 2

    raw = json.loads(in_path.read_text(encoding="utf-8"))
    extra = [k for k in args.extra_keys.split(",") if k.strip()] if args.extra_keys else None
    cleaned, stats = sanitize_har(raw, extra_sensitive_keys=extra)
    out_path = Path(args.output_path) if args.output_path else in_path.with_suffix(".sanitized.har")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(cleaned, indent=2) + "\n", encoding="utf-8")

    out: dict[str, object] = {"output_path": str(out_path), "stats": stats}
    if args.inspect:
        out["inspection"] = inspect_har(raw, slow_ms=args.slow_ms)

    if args.json:
        print(json.dumps(out, indent=2))
    else:
        print(f"Sanitized HAR written to: {out_path}")
        print(
            f"Processed {stats['entries_processed']} entries | "
            f"headers={stats['headers_redacted']} cookies={stats['cookies_redacted']} "
            f"query_params={stats['query_params_redacted']} body_fields={stats['body_fields_redacted']} "
            f"tokens={stats['tokens_redacted']}"
        )
        if "inspection" in out:
            insp = out["inspection"]
            assert isinstance(insp, dict)
            print(
                f"Diagnostics: http_errors={len(insp['http_errors'])} "
                f"slow_requests={len(insp['slow_requests'])} "
                f"mixed_content={len(insp['mixed_content'])} "
                f"potential_leaks={len(insp['potential_leaks'])}"
            )
    return 0


def report_summary_main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Summarize JUnit XML or Playwright JSON test reports.")
    parser.add_argument("--input", required=True, help="Path to JUnit XML or Playwright JSON report")
    parser.add_argument("--format", choices=["junit", "playwright"], help="Force report format")
    parser.add_argument("--har", help="Optional sanitized HAR capture for W3C traceparent correlation")
    parser.add_argument("--spans", help="Optional OTLP/JSONL spans file for backend trace correlation")
    parser.add_argument("--markdown", action="store_true", help="Output Markdown summary")
    parser.add_argument("--fail-on-error", action="store_true", help="Exit 1 when failed > 0")
    args = parser.parse_args(argv)

    with qa_span(
        "qa.report_summary",
        attributes={"format": args.format or "auto", "has_har": bool(args.har), "has_spans": bool(args.spans)},
        trace_log_path=_otel_log_path(),
    ):
        if args.har or args.spans:
            summary = summarize_report_with_traces(
                args.input, har_path=args.har, spans_path=args.spans, format_hint=args.format
            )
        else:
            summary = summarize_report(args.input, format_hint=args.format)
        summary = validate_contract("report_summary", summary)

    if args.markdown:
        print(format_markdown_summary(summary), end="")
    else:
        print(json.dumps(summary, indent=2))
    return 1 if (args.fail_on_error and summary["failed"] > 0) else 0


def validate_skills_main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate SKILL.md folders against the Agent Skills spec.")
    parser.add_argument("skills_dir", nargs="?", default=None, help="Path to skills root directory")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    args = parser.parse_args(argv)

    skills_path = Path(args.skills_dir) if args.skills_dir else (resolve_qa_root() / "skills")
    report = validate_skills_dir(skills_path)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        for item in report["results"]:
            status = "PASS" if item["valid"] else "FAIL"
            print(f"[{status}] {item['skill']}")
            for err in item["errors"]:
                print(f"  - {err}")
        print(f"\nChecked {report['skills_checked']} skill(s); valid={report['valid']}")
    return 0 if report["valid"] else 1


def eval_skills_main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run deterministic skill routing rules and static diff heuristics.")
    parser.add_argument("--qa-root", default=None, help="Override QA toolkit root directory")
    parser.add_argument("--json", action="store_true", help="Output detailed JSON report")
    args = parser.parse_args(argv)
    report = run_skill_evals(resolve_qa_root(args.qa_root))
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        trig = report["trigger_evals"]
        print(f"Deterministic Routing Rules: {trig['passed']}/{trig['total']} passed (keyword/stem routing)")
        for res in trig["results"]:
            if not res["passed"]:
                print(f"  [FAIL] {res['id']}: expected={res['expected']} predicted={res['predicted']}")
        if report["missing_trigger_coverage"]:
            print(f"Missing trigger coverage for: {', '.join(report['missing_trigger_coverage'])}")
        qual = report["quality_evals"]
        print(
            f"Static Diff Heuristic Fixtures: {qual['cases_passed']}/{qual['cases_total']} passed "
            f"(passed={qual['passed']}; run tools/qa-llm-eval for model precision/recall/hallucination evals)"
        )
    return 0 if report["ok"] else 1


def contract_diff_main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compare two OpenAPI YAML/JSON specs and flag breaking changes.")
    parser.add_argument("--base", required=True, help="Baseline OpenAPI YAML/JSON file")
    parser.add_argument("--pr", required=True, help="Candidate PR OpenAPI YAML/JSON file")
    parser.add_argument("--generate-vectors", action="store_true", help="Emit negative/boundary contract test vectors")
    parser.add_argument("--execute-url", help="Execute generated OpenAPI contract vectors against a live HTTP(S) base URL")
    parser.add_argument(
        "--execute-header",
        action="append",
        default=[],
        help="Optional HTTP header 'Key: Value' sent with --execute-url non-auth vectors (repeatable)",
    )
    parser.add_argument("--sarif", action="store_true", help="Output SARIF 2.1.0 JSON for breaking changes")
    parser.add_argument("--json", action="store_true", help="Print JSON output")
    parser.add_argument("--fail-on-breaking", action="store_true", help="Exit 1 when breaking changes exist")
    args = parser.parse_args(argv)

    with qa_span(
        "qa.contract_diff",
        attributes={"execute_url": bool(args.execute_url), "generate_vectors": bool(args.generate_vectors)},
        trace_log_path=_otel_log_path(),
    ):
        result = validate_contract("contract_diff", compare_openapi_files(args.base, args.pr))
        exec_res: dict[str, object] | None = None
        if args.generate_vectors or args.execute_url:
            pr_spec = parse_openapi_text(Path(args.pr).read_text(encoding="utf-8"))
            vectors = generate_contract_test_vectors(pr_spec)
            if args.generate_vectors:
                result["generated_vectors"] = vectors
            if args.execute_url:
                extra_headers: dict[str, str] = {}
                for raw_hdr in args.execute_header:
                    if ":" in raw_hdr:
                        hk, hv = raw_hdr.split(":", 1)
                        extra_headers[hk.strip()] = hv.strip()
                exec_res = execute_contract_vectors(args.execute_url, vectors, headers=extra_headers)
                result["vector_execution"] = exec_res

    if args.sarif:
        print(json.dumps(contract_diff_to_sarif(result, spec_uri=args.pr), indent=2))
    elif args.json:
        print(json.dumps(result, indent=2))
    else:
        print(result["summary"])
        for chg in result["breaking_changes"]:
            print(f"  - [BREAKING:{chg['rule']}] {chg['location']}: {chg['message']}")
        for chg in result["non_breaking_changes"]:
            print(f"  - [INFO:{chg['rule']}] {chg['location']}: {chg['message']}")
        if "generated_vectors" in result:
            print(f"  Generated {len(result['generated_vectors'])} negative/boundary test vectors.")
        if exec_res is not None:
            print(
                f"  Executed contract vectors against {exec_res['base_url']}: "
                f"{exec_res['passed']}/{exec_res['total']} passed"
            )
            for vr in exec_res["results"]:  # type: ignore[index]
                mark = "PASS" if vr["passed"] else "FAIL"
                print(
                    f"    [{mark}] {vr['category']} {vr['endpoint']} "
                    f"expected={vr['expected_status']} actual={vr['actual_status']}"
                )

    failed_vectors = bool(exec_res is not None and not exec_res["all_passed"])
    return 1 if ((args.fail_on_breaking and result["breaking"]) or failed_vectors) else 0


def budget_main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate and enforce token/cost/latency budgets for AI QA runs.")
    parser.add_argument("--model", default="claude-sonnet-4")
    parser.add_argument("--input-tokens", type=int, default=0)
    parser.add_argument("--output-tokens", type=int, default=0)
    parser.add_argument("--duration-ms", type=float, default=0.0)
    parser.add_argument("--skill", default="")
    parser.add_argument("--max-cost-usd", type=float, default=0.15)
    parser.add_argument("--max-latency-ms", type=float, default=15000.0)
    parser.add_argument("--log-file")
    parser.add_argument("--summarize", action="store_true")
    parser.add_argument("--fail-on-exceeded", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    if args.summarize:
        if not args.log_file:
            parser.error("--summarize requires --log-file")
        summary = summarize_budget_log(args.log_file)
        if args.json:
            print(json.dumps(summary, indent=2))
        else:
            print(
                f"Budget Log ({summary['runs']} runs): {summary['total_tokens']} tokens | "
                f"${summary['total_cost_usd']:.4f} | exceeded={summary['exceeded_runs']}"
            )
        return 0

    with qa_span(
        "qa.budget",
        attributes={"model": args.model, "skill": args.skill or "unknown"},
        trace_log_path=_otel_log_path(),
    ):
        rep = validate_contract(
            "budget",
            evaluate_run_budget(
                args.model,
                args.input_tokens,
                args.output_tokens,
                args.duration_ms,
                args.max_cost_usd,
                args.max_latency_ms,
                skill=args.skill,
            ),
        )
        if args.log_file:
            record_budget_event(rep, args.log_file)

    if args.json:
        print(json.dumps(rep, indent=2))
    else:
        print(
            f"Budget [{rep['status']}] model={rep['model']} cost=${rep['estimated_cost_usd']:.4f} "
            f"tokens={rep['total_tokens']} duration={rep['duration_ms']:.0f}ms"
        )
        for w in rep["warnings"]:
            print(f"  WARN: {w}")
        for v in rep["violations"]:
            print(f"  EXCEEDED: {v}")

    return 2 if (args.fail_on_exceeded and not rep["within_budget"]) else 0


def pr_comment_main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render actionable Markdown PR comment from QA analyzer JSON outputs.")
    parser.add_argument("--diff-risk")
    parser.add_argument("--report")
    parser.add_argument("--contract-diff")
    parser.add_argument("--budget")
    parser.add_argument("--report-url", default="")
    parser.add_argument("--out", help="Optional output markdown file path")
    args = parser.parse_args(argv)

    def _load(p: str | None) -> dict | None:
        return json.loads(Path(p).read_text(encoding="utf-8")) if p and Path(p).is_file() else None

    md = build_pr_comment(
        diff_risk=_load(args.diff_risk),
        report_summary=_load(args.report),
        contract_diff=_load(args.contract_diff),
        budget=_load(args.budget),
        report_url=args.report_url,
    )
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(md, encoding="utf-8")
    else:
        sys.stdout.write(md)
    return 0


def flake_tracker_main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Record test reports in SQLite, classify flakes, and suggest @quarantine/promote actions.")
    parser.add_argument("--report", help="Optional JUnit XML or Playwright JSON file to ingest")
    parser.add_argument("--db", default=".qa-history.db", help="SQLite history DB path (default: .qa-history.db)")
    parser.add_argument("--branch", default="")
    parser.add_argument("--commit-sha", default="")
    parser.add_argument("--min-runs", type=int, default=2)
    parser.add_argument("--limit", type=int, default=25)
    parser.add_argument("--quarantine-check", action="store_true", help="Include quarantine/promote lifecycle suggestions")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    with qa_span(
        "qa.flake_tracker",
        attributes={"ingesting_report": bool(args.report), "quarantine_check": bool(args.quarantine_check)},
        trace_log_path=_otel_log_path(),
    ):
        ingested = None
        if args.report:
            ingested = record_test_run(args.report, db_path=args.db, branch=args.branch, commit_sha=args.commit_sha)
        history = validate_contract("flake_history", query_flake_history(db_path=args.db, min_runs=args.min_runs, limit=args.limit))
        out: dict[str, object] = {"ingested": ingested, "history": history}
        if args.quarantine_check:
            out["quarantine"] = suggest_quarantine_actions(db_path=args.db)

    if args.json:
        print(json.dumps(out, indent=2))
    else:
        print(f"Flake DB: {history['db_path']} | runs={history['total_runs']} | tracked={len(history['tests'])}")
        for item in history["tests"]:
            trace_suffix = f" trace={item['latest_trace_id']}" if item.get("latest_trace_id") else ""
            print(f"  - [{item['classification']}] {item['test_name']} (instability={item['instability_rate']}){trace_suffix}")
    return 0


def onboard_main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Scan any codebase and generate grounded .agents/qa-context artifacts, custom skills, and rules.")
    parser.add_argument("--target", default=".", help="Target repository directory to analyze")
    parser.add_argument("--write", action="store_true", help="Write .agents/project-context.json and .agents/qa-context.md")
    parser.add_argument("--generate-missing-skills", action="store_true", help="Synthesize domain-specific skills & rules")
    parser.add_argument("--json", action="store_true", help="Output full JSON profile")
    args = parser.parse_args(argv)

    with qa_span(
        "qa.onboard",
        attributes={"write": bool(args.write), "generate_missing_skills": bool(args.generate_missing_skills)},
        trace_log_path=_otel_log_path(),
    ):
        res = onboard_repository(
            args.target,
            write_artifacts=args.write,
            generate_missing_skills=args.generate_missing_skills,
        )
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        ctx = res["context"]
        print(
            f"Onboarded `{ctx['target_dir']}` ({ctx['validation_backend']}): "
            f"stacks={ctx['detected_stacks']} domains={ctx.get('detected_domains', [])}"
        )
        print(
            f"  Extracted {len(ctx['extracted_endpoints'])} endpoints, {len(ctx['extracted_models'])} models, "
            f"{len(ctx['openapi_specs'])} OpenAPI spec(s)"
        )
        if res["written_files"]:
            print(f"  Wrote {len(res['written_files'])} file(s); generated skills={res['generated_skills']}")
    return 0


def validate_agent_output_main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate structured AI QA agent JSON output against Pydantic/stdlib schema.")
    parser.add_argument("input", nargs="?", default="-", help="JSON file path or '-' for stdin")
    args = parser.parse_args(argv)

    raw_text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
    try:
        validated = validate_agent_output(json.loads(raw_text))
    except (ValueError, json.JSONDecodeError) as exc:
        print(f"INVALID agent output ({get_validation_backend()}): {exc}", file=sys.stderr)
        return 1
    print(json.dumps({"valid": True, "backend": get_validation_backend(), "data": validated}, indent=2))
    return 0


def install_main(argv: list[str] | None = None) -> int:
    return installer_main(argv)


def mcp_server_main(argv: list[str] | None = None) -> int:
    server_script = resolve_qa_root() / "mcp" / "servers" / "qa-toolbox-mcp" / "server.py"
    old_argv = sys.argv
    sys.argv = [str(server_script), *(argv or [])]
    try:
        runpy.run_path(str(server_script), run_name="__main__")
        return 0
    finally:
        sys.argv = old_argv
