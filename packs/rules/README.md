# Community & Custom QA Rule Packs (`packs/rules/`)

Drop-in `*.json` files in this folder (or inside a target project's `.agents/qa-rules/*.json`) are automatically loaded by [`load_custom_qa_rules`](../../tools/qa_toolbox/plugins.py) and evaluated during `qa-diff-risk`.

Keep sample packs ending in `.example.json` unless you want them active across every repository using this checkout.

## Rule JSON Schema

```json
{
  "rules": [
    {
      "id": "healthcare_phi_surface",
      "tag": "healthcare_pii",
      "severity": "CRITICAL",
      "enforcement": "advisory",
      "scope": "added_line",
      "pattern": "\\b(patient_id|ssn|dob|hipaa|phi)\\b",
      "message": "PHI field modified; require har-sanitizer + tenant 403 checks."
    }
  ]
}
```
