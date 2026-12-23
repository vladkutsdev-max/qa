---
name: repo-qa-onboarding
description: >-
  Discover a repository's tech stack, existing test runners, auth flows, API schemas,
  and CI gates on Day 1, then generate a project-tailored QA context file and
  Playwright seed spec. Use when joining or bootstrapping QA in a new codebase.
license: MIT
metadata:
  author: vladkutsdev-max
  version: "0.2.0"
---

# Repository QA Onboarding

Quickly map an unfamiliar codebase into a Pydantic-validated QA profile, hydrated context, missing domain skills, and a tailored project MCP server on Day 1.

## Workflow

1. **Run Deterministic Stack & Domain Discovery**
   - Execute [discover_repo.py](scripts/discover_repo.py) (or `python3 tools/qa-hydrate run --target .`):
     ```bash
     python3 scripts/discover_repo.py .
     ```
   - Inspect detected languages, frameworks, domain verticals (`healthcare-pii`, `sync-saas`, `insurance-desktop-web`, `dms-autorepair`, `ecommerce-magento`, `booking-spa`), compliance/PII signals, and `uncovered_technologies`.

2. **Hydrate Placeholders & Synthesize Missing Skills (`HydrationBundle`)**
   - Read auth middleware, route/controller definitions, DB models, state transitions, and test configs.
   - Produce a JSON payload validating against the `HydrationBundle` Pydantic schema (`python3 tools/qa-validate-output --json-schema HydrationBundle`), replacing all `{{...}}` placeholders in `.agents/qa-context.md` and installed skills.
   - For every technology in `uncovered_technologies`, include a `synthesized_skills` entry and apply via `python3 tools/qa-hydrate apply --target . --bundle <file.json>`.

3. **Verify Project MCP & Traceability**
   - Confirm `.agents/mcp/project_mcp.py` and `.mcp.json` expose project routes, smoke runners, synthetic PII-safe fixtures, and OpenTelemetry traceability (`.agents/traceability.db` + `.agents/telemetry/traces.jsonl`).
   - If a web UI exists, create or verify a runnable `tests/seed.spec.ts` paired with `agents/playwright-healer-rules.md`.
