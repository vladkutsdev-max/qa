---
name: pii-healthcare-qa
description: >-
  Verify healthcare, HIPAA, and PII-sensitive applications for data minimization,
  synthetic test fixtures, object-level RBAC/IDOR, audit trail integrity, and log/HAR
  redaction. Use when testing patient portals, EHR integrations, or PII workflows.
license: MIT
metadata:
  author: vladkutsdev-max
  version: "0.2.0"
---

# Healthcare & PII Quality Assurance

Ensure sensitive patient or personal data is never leaked in tests, logs, captures, or cross-tenant API responses.

## Domain Context (Hydrate Per Project)
- **PII / PHI Fields:** `{{PII_BOUNDARIES}}`
- **Auth & Role Model:** `{{AUTH_FLOW}}`

## Mandatory Verification Rules

1. **Synthetic Data Only (Zero Real PHI/PII)**
   - Generate ephemeral fake patient/user records via project fixtures or `generate_domain_test_fixtures` (never copy production dumps or real SSNs/MRNs/DOBs).
2. **Object-Level Authorization (IDOR / BOLA)**
   - Verify Role A (or Patient A / Clinic A) receives `403` or `404` when requesting another patient's record, attachment, or export endpoint.
3. **Log, HAR & Telemetry Redaction**
   - Assert API responses, error messages, URL query parameters, and browser console logs never expose raw SSNs, MRNs, JWTs, or auth tokens.
   - Always pass `.har` captures through `tools/har-sanitizer` before attaching to defects.
4. **Audit Trail & Consent Verification**
   - Verify read/export/update mutations on PHI entities emit immutable audit log events containing actor ID, timestamp, and resource ID.
