---
name: bug-report-writer
description: >-
  Convert raw QA notes, screenshots, stack traces, console errors, or HAR captures
  into a clear, deterministic, developer-ready bug report. Use when logging defects,
  triaging failures, or summarizing reproduction steps for GitHub Issues or Jira.
license: MIT
metadata:
  author: vladkutsdev-max
  version: "0.1.0"
---

# Bug Report Writer

Transform unstructured debugging evidence into a concise, reproducible bug report that engineers can fix without back-and-forth clarification.

## Workflow

1. **Sanitize Evidence First**
   - Never include raw bearer tokens, cookies, API keys, passwords, or production PII in bug reports.
   - If a `.har` file is provided, instruct or run `tools/har-sanitizer` (or the `sanitize_har_file` MCP tool) before extracting request/response snippets.

2. **Isolate Minimal Reproduction Steps**
   - Strip unrelated setup steps; state exact preconditions (user role, feature flags, seed data, viewport/OS/browser).
   - Provide a deterministic `curl` command or failing test command when the bug touches an API or automated check.

3. **Separate Observation From Hypothesis**
   - State **Expected Result** (referencing spec/contract) and **Actual Result** (exact HTTP status, UI state, console/server error).
   - Put suspected root cause in an explicit **Notes / Hypothesis** section rather than mixing guesses into repro steps.

4. **Assign Severity & Priority Guidelines**
   - **Severity:** Blocker (data loss/security/crash), Critical (core flow broken, no workaround), Major (flow broken with workaround), Minor (cosmetic/edge).
   - Format output using [the bug report template](assets/bug-report-template.md).
