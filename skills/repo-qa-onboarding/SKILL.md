---
name: repo-qa-onboarding
description: >-
  Discover a repository's tech stack, existing test runners, auth flows, API schemas,
  and CI gates on Day 1, then generate a project-tailored QA context file and
  Playwright seed spec. Use when joining or bootstrapping QA in a new codebase.
license: MIT
metadata:
  author: vladkutsdev-max
  version: "0.1.0"
  status: experimental
---

# Repository QA Onboarding

> **Status: Experimental** — Actively maintained, secondary to the four core QA skills (`requirements-review`, `pr-test-review`, `bug-report-writer`, `playwright-e2e`).

Quickly map an unfamiliar codebase into an actionable QA profile so both humans and AI agents know exact test commands, auth setup, and highest-risk flows from Day 1.

## Workflow

1. **Run Deterministic Stack Discovery**
   - Execute [discover_repo.py](scripts/discover_repo.py) against the repository root:
     ```bash
     python3 scripts/discover_repo.py .
     ```
   - Inspect detected languages, frameworks, OpenAPI/GraphQL schemas, existing test suites, and CI workflows.

2. **Identify Critical Assets & Auth Mechanics**
   - Locate route definitions, authentication middleware, payment/webhook handlers, and database migrations.
   - Check how local/CI test accounts and fixtures are seeded (never store real passwords or tokens in docs or specs).

3. **Generate `.agents/qa-context.md`**
   - Write a concise (< 100 lines) project QA cheat sheet summarizing:
     - Fast smoke command vs full regression command
     - Local URL/ports and required test env vars (pointing to `.env.example`)
     - Auth/seeding entrypoints
     - Top 5 high-risk user/API flows

4. **Bootstrap Playwright Test Agents (If Web UI Exists)**
   - Recommend running `npx playwright init-agents --loop=<client>` (for `vscode`, `claude`, `codex`, or `opencode`).
   - Create or verify a runnable `tests/seed.spec.ts` that reaches an authenticated landing state cleanly without fixed sleeps, paired with `agents/playwright-healer-rules.md`.
