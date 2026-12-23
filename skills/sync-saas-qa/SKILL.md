---
name: sync-saas-qa
description: >-
  Test synchronization-heavy SaaS products, webhook pipelines, eventual consistency,
  offline/online conflict resolution, idempotency keys, and dead-letter recovery.
  Use when verifying data sync engines, queues, or multi-system integration flows.
license: MIT
metadata:
  author: vladkutsdev-max
  version: "0.2.0"
---

# Sync SaaS & Event-Driven QA

Verify distributed synchronization flows under duplicates, out-of-order delivery, network drops, and concurrent updates.

## Domain Context (Hydrate Per Project)
- **Sync Entities & Queues:** `{{CRITICAL_ENTITIES}}`
- **Conflict / State Rules:** `{{STATE_MACHINES}}`

## Core Test Scenarios

1. **Idempotency & Duplicate Delivery**
   - Replay the identical webhook or sync batch twice; verify no duplicate child records, double counters, or corrupted checkpoints occur.
2. **Out-of-Order Events & Stale Versions**
   - Deliver an older event timestamp after a newer state update; verify version/monotonic guards prevent stale overwrites.
3. **Partial Failure & Dead-Letter Queue (DLQ)**
   - Simulate downstream `429`/`503`/timeout mid-sync; confirm exponential retry, checkpoint resumption, and clean visibility of failed items without silent data loss.
4. **Offline / Concurrent Edits**
   - Modify the same record from two sessions while offline, reconnect both, and verify deterministic conflict resolution (`last-write-wins` or merge prompt).
