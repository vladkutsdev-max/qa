# QA Agent Role Definitions

This folder holds specialized **role prompts and guardrails** that complement the task-focused `skills/` folder:

* **Skills (`skills/`)** teach an agent *how* to execute a specific workflow (`requirements-review`, `bug-report-writer`, `playwright-e2e`).
* **Agents (`agents/`)** define specialized *personas* and safety boundaries for multi-step delegation.

## Contents

* [`test-strategist.md`](./test-strategist.md) — Risk-based test planner that translates PRDs, architecture notes, and diffs into lean test strategies and coverage matrices.
* [`exploratory-qa.md`](./exploratory-qa.md) — Session-Based Test Management (SBTM) exploratory tester that executes focused 30–60 minute risk charters against live UI/APIs.
* [`playwright-healer-rules.md`](./playwright-healer-rules.md) — Team guardrails to layer onto Playwright's native Planner, Generator, and Healer agents (`npx playwright init-agents --loop=claude|vscode|codex|opencode`).

## Pairing With Playwright Native Test Agents

Playwright ships built-in **Planner**, **Generator**, and **Healer** agents via:

```bash
npx playwright init-agents --loop=claude   # or vscode, codex, opencode
```

Always combine those generated definitions with `AGENTS.md` and [`playwright-healer-rules.md`](./playwright-healer-rules.md) so generated tests follow your project's locator/fixture standards and healed diffs never mask genuine product regressions.
