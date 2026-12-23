---
name: requirements-review
description: >-
  Review user stories, PRDs, tickets, or feature specs from a senior QA perspective
  before implementation begins. Use when refining backlog items, reviewing specs,
  identifying missing acceptance criteria, or surfacing edge cases and risks.
license: MIT
metadata:
  author: vladkutsdev-max
  version: "0.1.0"
---

# Requirements & Story Review

Analyze a feature ticket, PRD, or specification to catch ambiguities, hidden failure modes, and missing acceptance criteria before code is written.

## Workflow

1. **Restate Scope & Actors**
   - Summarize the core user goal, affected actors/roles, and system boundaries in 3–5 bullet points.
   - Flag any assumed preconditions (auth state, feature flags, existing data migrations).

2. **Check Ambiguities & Missing Acceptance Criteria**
   - Identify vague wording ("fast", "handle errors", "admin only", "recent items") and convert each into a concrete question.
   - Verify state transitions: what happens on create, update, cancel, retry, timeout, and delete?
   - Consult [the edge-case question bank](references/question-bank.md) for domain-specific probes.

3. **Map High-Risk Scenarios**
   - **Permissions / RBAC / IDOR:** Who is allowed vs forbidden (`401` vs `403` vs `404`)?
   - **Inputs & Boundaries:** Empty states, max lengths, Unicode/i18n, timezones/DST, zero/negative numbers.
   - **Concurrency & Idempotency:** Double-clicks, retries, duplicate webhooks, stale reads.
   - **Backward Compatibility & Rollback:** Existing mobile clients, DB schema migrations, feature-flag off behavior.

4. **Recommend Test Layering**
   - Assign each key scenario to the lowest effective test layer: **Unit**, **API/Integration**, **Browser E2E**, or **Exploratory/Non-Functional**.

## Output Format

Present the review cleanly under four headings:
1. **Ambiguities & Clarifying Questions** (numbered, prioritized by risk)
2. **Missing Edge Cases & Failure Modes**
3. **Draft Acceptance Criteria (Given / When / Then)**
4. **Suggested Test Pyramid Coverage**
