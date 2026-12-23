# Failure Modes & Troubleshooting

Common failure modes when running AI-assisted QA pipelines in CI or locally—and how this toolkit handles them deterministically.

## 1. Large PR Diffs Overflowing Model Context
- **Symptom:** Sending raw `git diff` across lockfiles or generated assets blows past LLM token budgets (`qa-budget EXCEEDED`) or exceeds context limits.
- **How the toolkit handles it:** Run `python3 tools/qa-diff-risk --repo . --use-cache --json` first. `diff_risk.py` scans locally with zero LLM calls, ignores non-code docs (`.md`, `.rst`, `.txt`), extracts only affected files, risk tags, and anti-pattern line numbers, and caches repeat runs via SHA-256 (`cache.py`). Pass only compact risk JSON + targeted files to skills (`cli-first.mcp.json`).

## 2. Missing, Truncated, or Unsanitized HAR Captures
- **Symptom:** Raw `.har` dumps contain live `Authorization` headers, cookies, or JWTs, causing secret scanners or `hooks/qa_guard.py` (`git add .` / `Write`) to block the workflow.
- **How the toolkit handles it:** Invalid HAR payloads fail explicitly with `TypeError`/`ValueError` instead of silent empty reports. Run `python3 tools/har-sanitizer --in capture.har --out capture.sanitized.har --inspect` before sharing or attaching captures to tickets; `qa_guard.py` allows `*.sanitized.har` while blocking raw `*.har`.

## 3. Flaky External Services Breaking Eval or CI Runs
- **Symptom:** Eval suites or demo tests fail due to external API rate limits or network blips instead of real product defects.
- **How the toolkit handles it:** Skill trigger and PR defect evals (`evals/triggers/`, `evals/quality_evals/`) and `examples/flake-healing/` run completely offline against deterministic local fixtures/HTTP servers. Live public demos (`SauceDemo`, `Restful-Booker`) live cleanly in `.github/workflows/demo-tests.yml` with explicit retries and `test.fail()` quarantining for known defective personas.

## 4. `qa_guard.py` Blocking Intentional Cleanup or Fixture Edits
- **Symptom:** Bulk `git add .` is denied while untracked `.env` or raw `.har` files sit in the workspace, or `rm -rf .` / secret strings inside a test fixture trigger a PreToolUse block.
- **Fix:** Remove or sanitize sensitive untracked files (`har-sanitizer`), target explicit build directories (`rm -rf node_modules` is allowed while `/`, `~`, `.` are blocked), and never embed real-length token literals (`sk_live_...`, `AKIA...`) in code or PR diffs.

## 5. Windows SQLite Locks & Symlink Permissions
- **Symptom:** Running cross-platform tests on Windows fails cleaning temporary `.db` files or creating `.claude/` / `.github/skills/` symlinks when Developer Mode is disabled.
- **How the toolkit handles it:** [`flake_tracker.py`](tools/qa_toolbox/flake_tracker.py) explicitly closes SQLite connections via `@contextmanager`, and [`bin/install.py`](bin/install.py) automatically falls back to directory copies whenever `os.symlink()` raises `OSError` on Windows.

## 6. Why `verify-macos` Is Non-Blocking in GitHub Actions CI
- **Symptom:** [`ci.yml`](.github/workflows/ci.yml) gates `verify` on `ubuntu-latest` + `windows-latest` + `lint-and-typecheck`, while `verify-macos` runs with `continue-on-error: true`.
- **Trade-off & Rationale:** Public GitHub free-tier `macos-latest` runners frequently queue 10–15+ minutes, blocking rapid PR feedback when `verify` requires every upstream job to finish. Because all CLI/hook modules rely strictly on POSIX/Windows cross-platform stdlib (`pathlib`, explicit SQLite context cleanup, zero OS-specific binaries), Ubuntu + Windows verify OS/path parity deterministically on every PR while macOS runs asynchronously without stalling merges. Organizations with dedicated or self-hosted macOS runners can remove `continue-on-error: true`.

