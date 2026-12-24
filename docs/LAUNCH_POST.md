# Why Deterministic Guardrails Matter Around AI QA Tools

In 2026, generating a happy-path Playwright script with an LLM is trivial. Teams adopting AI coding agents in CI hit harder operational failures:

- **Agents leak secrets:** Passing raw browser `.har` captures into an LLM prompt exposes session cookies, JWTs, and API keys.
- **Runaway CI token bills:** Re-analyzing unchanged PR diffs or dumping raw DOM snapshots on every push burns budget quickly.
- **Weakened assertions:** An automated "healer" that silently swaps `expect(total).toHaveText('$32.00')` for `toBeVisible()` turns real regressions into false greens.

Instead of shipping prompts alone, [`vladkutsdev-max/qa`](https://github.com/vladkutsdev-max/qa) pairs deterministic Python CLIs with lightweight skills and hooks:

1. **Deterministic parsing first, LLM reasoning second:** HAR redaction (`har-sanitizer`), OpenAPI breaking-change detection (`qa-contract-diff`), SHA-256 cached risk scoring (`qa-diff-risk --use-cache`), report clustering (`report-summary`), and cost/latency caps (`qa-budget`) execute locally at `$0.00` token cost with Draft 2020-12 JSON Schemas (`schemas/`).
2. **Lifecycle guardrails (`hooks/qa_guard.py`):** Blocks force-pushes to `main`/`master` regardless of flag order, prevents `git add .` when `.env` or raw `.har` files exist, stops destructive shell wipes/exfiltration, detects prompt-injection patterns in diffs, and flags `waitForTimeout` / `.only()` / unlinked `test.skip`—backed by explicit bypass disclosures in [`SECURITY.md`](../SECURITY.md).
3. **Executable test evidence:** Verified Playwright + `axe-core` specs on SauceDemo (with published GitHub Pages HTML reports), 3-class `30/30` flake-healing stability checks, direct `orders.db` persistence + 1,500-row 16-worker concurrent load benchmarks, and a golden-set LLM evaluation harness (`tools/qa-llm-eval`).

Repository & live Playwright HTML report: https://github.com/vladkutsdev-max/qa

*(Interview/career notes live separately in [`docs/career/INTERVIEW_NOTES.md`](career/INTERVIEW_NOTES.md).)*
