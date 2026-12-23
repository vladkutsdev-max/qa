---
name: desktop-web-portal-qa
description: >-
  Verify hybrid architectures combining desktop applications (WPF, WinUI, Electron,
  Java) and web portals such as insurance underwriting or claims systems. Use when
  testing cross-surface synchronization, shared APIs, and desktop UI automation.
license: MIT
metadata:
  author: vladkutsdev-max
  version: "0.2.0"
---

# Desktop + Web Portal Cross-Surface QA

Validate end-to-end consistency when agents/adjusters work in a desktop client while customers or brokers use web portals.

## Domain Context (Hydrate Per Project)
- **Surfaces & Runners:** `{{TEST_COMMANDS}}`
- **Shared Entities & Policies:** `{{CRITICAL_ENTITIES}}`

## Core Workflows

1. **Cross-Surface State Parity**
   - Create or update a record (e.g., policy quote or claim) in the desktop client and verify the web portal reflects the exact status, attachments, and permissions—and vice versa.
2. **Version Skew & Backward Compatibility**
   - Test older desktop client builds against the current backend API to ensure additive schema compatibility and graceful upgrade prompts.
3. **Concurrent Lock & Conflict Handling**
   - Open the same claim/policy in both desktop and web simultaneously; confirm optimistic locking (`409 Conflict` / ETag) prevents silent overwrites.
4. **Resilient Desktop Selectors**
   - Prefer `AutomationId` / accessibility names (`FlaUI`, `WinAppDriver`, Playwright-Electron `getByRole`) over fragile screen-coordinate clicks.
