# Team Training, Review Standards & Governance (Reference Playbook)

> **Status: Proposed Reference Playbook.** Ready-to-adapt onboarding workshop curriculum, PR review checklist, and model/MCP governance rules pairing directly with tools in this repository.

---

## 1. Two-Hour Onboarding Workshop Curriculum (Hands-On Lab)

Every new QA engineer and developer joining the AI-assisted QA workflow completes this 120-minute interactive session before using automated PR test-drafting in production repositories.

| Module | Time | Format | Hands-On Exercise & Pass Criteria |
| --- | --- | --- | --- |
| **1. Guardrails, Threat Model & Non-Goals** | 0:00 – 0:20 | Walkthrough + Lab | Inspect [`SECURITY.md`](../SECURITY.md); intentionally trigger `qa_guard.py` and verify `har-sanitizer` redacts cookies/tokens before prompt submission. |
| **2. Diff-First Scoping & Ambiguity Audit** | 0:20 – 0:50 | Live PR Exercise | Run `qa-diff-risk` and `qa-contract-diff` on [`examples/e2e-workflow/`](../examples/e2e-workflow/); identify hidden breaking API changes and ambiguous acceptance criteria before writing code. |
| **3. Assertion Quality & Mutation Testing** | 0:50 – 1:20 | Break-the-Test Lab | Review an AI-generated happy-path test; execute `qa-mutation-check` (or inject an auth/tax bug) and harden assertions so the test fails on broken code. |
| **4. Flake Triage Without Weakening Checks** | 1:20 – 1:45 | Debugging Lab | Inspect [`examples/flake-healing/`](../examples/flake-healing/); replace `waitForTimeout` / CSS indices with role selectors and response waits verified by `--repeat-each=10`. |
| **5. Assessment & Sign-Off Simulation** | 1:45 – 2:00 | Capstone Review | Reject an ungrounded AI PR finding (hallucinated line/file) and complete a [`HUMAN_SIGNOFF_TEMPLATE.md`](../examples/e2e-workflow/HUMAN_SIGNOFF_TEMPLATE.md) decision. |

---

## 2. Standard for AI-Assisted Code & Test Review

Per [`AGENTS.md`](../AGENTS.md) Rule #6, **no AI-generated or AI-healed test merges without human sign-off**. Reviewers reject PRs failing any item below:

1. **Requirement Link Exists:** Every non-trivial test maps to a documented requirement ID (`REQ-*`) or bug ticket (`BUG-*`).
2. **Failure Mode Verified:** Author demonstrates the new test **fails** against the buggy/missing-feature state (via mutation check, reproducer run, or TDD red phase)—proving assertions are non-vacuous.
3. **Negative, Boundary & Auth Coverage Present:** Never accept happy-path-only coverage on endpoints or forms handling input validation, permissions (`401` vs `403` vs `404`), or state transitions.
4. **Resilient Selectors & Deterministic Waits:** Zero `waitForTimeout`, `time.sleep`, or deep structural CSS selectors (`nth-child`); uses `getByRole`, `getByLabel`, `data-testid`, and explicit API/UI readiness awaits.
5. **Test Isolation:** Test creates and cleans its own state (`fixtures`, temp DBs, unique IDs); passes cleanly in random order and `--workers=4`.
6. **Zero Silent Weakening:** Diffs from an AI healer may NOT replace `toBeVisible()`/`403` checks with broader status ranges, `|| true`, or `test.skip` without an approved quarantine ticket.
7. **Zero Secrets or Raw Traces:** No raw `.har` dumps, bearer tokens, cookies, `.env` values, or production PII in diffs or issue attachments.

---

## 3. Model, Prompt & MCP Governance Policy

| Control Domain | Policy Requirement | Enforcement Mechanism |
| --- | --- | --- |
| **Skill & Prompt Versioning** | All `skills/*/SKILL.md`, `packs/*.json`, and `.claude-plugin/plugin.json` declare `schema_version` and prompt revision history. | Automated schema validation (`tools/validate-skills`) in CI. |
| **Mandatory Regression Evals** | Any edit to QA prompts, skills, or default model routing MUST run `tools/qa-llm-eval` against `golden_dataset.json` before merging. | CI blocks merge if Precision `< 0.80`, Recall `< 0.80`, or Hallucinations `> 0.05`. |
| **Data Classification** | **Public / Synthetic / Sanitized Staging** -> approved hosted models allowed after `har-sanitizer`. **Prod DBs / Customer PII / Raw Secrets** -> strictly prohibited in external prompts. | `.pre-commit-config.yaml`, `qa_guard.py`, read-only staging DB creds. |
| **MCP Least Privilege** | Default [`mcp/presets/cli-first.mcp.json`](../mcp/presets/cli-first.mcp.json) exposes deterministic local tools and read-only lookups; no MCP tool holds prod write or autonomous PR-merge scopes. | [`SECURITY.md`](../SECURITY.md) Section 4 capability matrix. |
| **Spend & Loop Guards** | Automated CI AI runs enforce `--max-cost-usd 0.15` and content-hash dedup (`qa-cache`). | `tools/qa-budget` fails runaway workflows before billing spikes. |

---

## 4. Requirements-to-Test-to-Defect Traceability Standard

Traceability breaks down when spreadsheets rot apart from git history. Every tracked initiative links specifications, tests, database assertions, and known defects in version-controlled JSON validated in CI (see live working schema in [`examples/e2e-workflow/traceability.json`](../examples/e2e-workflow/traceability.json)):

```
REQ-ID (Product Spec) ──► Automated Test IDs (UI / API / DB SQL) ──► CI Execution Evidence + BUG-ID
```

1. **Product Spec (`specs/*.md`):** Assigns explicit atomic IDs (`REQ-001`, `REQ-002`, ...) and captures resolved ambiguities before coding starts.
2. **Test Modules:** Tag test names or docstrings cleanly (`[REQ-001]`, `[BUG-02]`) so traceability generation remains verifiable without brittle spreadsheets.
3. **Centralized QA Knowledge Base:** Domain-specific rules (e.g., tax rounding laws, payment idempotency keys, regulated audit trails) live alongside `skills/` in git as versioned markdown specs—preventing tribal knowledge loss and grounding future AI reviews against real business invariants.
