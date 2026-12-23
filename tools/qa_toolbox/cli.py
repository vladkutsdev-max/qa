"""Packaged console entry points for uvx / pipx installation (`qa-*` commands)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .bootstrap import run_doctor
from .contract_diff import compare_openapi_files
from .cost_tracker import evaluate_run_budget, record_budget_event, summarize_budget_log
from .diff_risk import analyze_git_diff_risk
from .evals_runner import run_skill_evals
from .har import inspect_har, sanitize_har
from .pr_comment import build_pr_comment
from .reports import format_markdown_summary, summarize_report
from .skills_lint import validate_skills_dir


def doctor_main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Diagnose local QA environment and workspace secret hygiene.")
    parser.add_argument("--target", default=".", help="Workspace path to inspect")
    parser.add_argument("--qa-root", default=".", help="QA toolkit root directory")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    args = parser.parse_args(argv)
    report = run_doctor(qa_root=args.qa_root, target_dir=args.target)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        for chk in report["checks"]:
            print(f"[{'PASS' if chk['ok'] else 'WARN'}] {chk['name']}: {chk['detail']}")
    return 0 if report["ok"] else 1


def diff_risk_main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Analyze git diff for QA risk domains and anti-patterns.")
    parser.add_argument("--repo", default=".", help="Repository path")
    parser.add_argument("--base", default="HEAD", help="Git ref")
    parser.add_argument("--diff-file", help="Unified diff file")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    args = parser.parse_args(argv)
    diff_text = Path(args.diff_file).read_text(encoding="utf-8") if args.diff_file else None
    report = analyze_git_diff_risk(diff_text=diff_text, repo_path=args.repo if diff_text is None else None, base_ref=args.base)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"Overall QA Risk: {report['overall_risk']} | Files Changed: {report['files_changed']}")
    return 0


def har_sanitizer_main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Sanitize secrets/PII from a HAR capture.")
    parser.add_argument("--in", dest="input_path", required=True)
    parser.add_argument("--out", dest="output_path", required=True)
    parser.add_argument("--inspect", action="store_true")
    args = parser.parse_args(argv)
    raw = json.loads(Path(args.input_path).read_text(encoding="utf-8"))
    cleaned, stats = sanitize_har(raw)
    Path(args.output_path).write_text(json.dumps(cleaned, indent=2) + "\n", encoding="utf-8")
    out = {"stats": stats}
    if args.inspect:
        out["inspection"] = inspect_har(raw)
    print(json.dumps(out, indent=2))
    return 0


def report_summary_main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Summarize JUnit XML or Playwright JSON reports.")
    parser.add_argument("--input", required=True)
    parser.add_argument("--markdown", action="store_true")
    parser.add_argument("--fail-on-error", action="store_true")
    args = parser.parse_args(argv)
    summary = summarize_report(args.input)
    print(format_markdown_summary(summary) if args.markdown else json.dumps(summary, indent=2))
    return 1 if (args.fail_on_error and summary["failed"] > 0) else 0


def validate_skills_main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate SKILL.md directories.")
    parser.add_argument("skills_dir", nargs="?", default="skills")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    report = validate_skills_dir(args.skills_dir)
    print(json.dumps(report, indent=2) if args.json else f"Checked {report['skills_checked']} skill(s); valid={report['valid']}")
    return 0 if report["valid"] else 1


def eval_skills_main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run deterministic keyword routing and static heuristic checks.")
    parser.add_argument("--qa-root", default=".")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    report = run_skill_evals(args.qa_root)
    print(
        json.dumps(report, indent=2)
        if args.json
        else f"Routing Rules {report['trigger_evals']['passed']}/{report['trigger_evals']['total']} | Static Heuristic Fixtures {report['quality_evals']['cases_passed']}/{report['quality_evals']['cases_total']}"
    )
    return 0 if report["ok"] else 1


def contract_diff_main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compare OpenAPI specs for breaking changes.")
    parser.add_argument("--base", required=True)
    parser.add_argument("--pr", required=True)
    parser.add_argument("--fail-on-breaking", action="store_true")
    args = parser.parse_args(argv)
    res = compare_openapi_files(args.base, args.pr)
    print(json.dumps(res, indent=2))
    return 1 if (args.fail_on_breaking and res["breaking"]) else 0


def budget_main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate AI QA cost/latency budgets.")
    parser.add_argument("--model", default="claude-sonnet-4")
    parser.add_argument("--input-tokens", type=int, default=0)
    parser.add_argument("--output-tokens", type=int, default=0)
    parser.add_argument("--duration-ms", type=float, default=0.0)
    parser.add_argument("--max-cost-usd", type=float, default=0.15)
    parser.add_argument("--max-latency-ms", type=float, default=15000.0)
    parser.add_argument("--log-file")
    parser.add_argument("--summarize", action="store_true")
    parser.add_argument("--fail-on-exceeded", action="store_true")
    args = parser.parse_args(argv)
    if args.summarize:
        print(json.dumps(summarize_budget_log(args.log_file or ".qa-budget-log.jsonl"), indent=2))
        return 0
    rep = evaluate_run_budget(
        args.model, args.input_tokens, args.output_tokens, args.duration_ms, args.max_cost_usd, args.max_latency_ms
    )
    if args.log_file:
        record_budget_event(rep, args.log_file)
    print(json.dumps(rep, indent=2))
    return 2 if (args.fail_on_exceeded and not rep["within_budget"]) else 0


def pr_comment_main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render Markdown PR gate comment.")
    parser.add_argument("--diff-risk")
    parser.add_argument("--report")
    parser.add_argument("--contract-diff")
    parser.add_argument("--budget")
    parser.add_argument("--report-url", default="")
    args = parser.parse_args(argv)
    def _load(p: str | None) -> dict | None:
        return json.loads(Path(p).read_text(encoding="utf-8")) if p and Path(p).is_file() else None

    sys.stdout.write(
        build_pr_comment(
            diff_risk=_load(args.diff_risk),
            report_summary=_load(args.report),
            contract_diff=_load(args.contract_diff),
            budget=_load(args.budget),
            report_url=args.report_url,
        )
    )
    return 0
