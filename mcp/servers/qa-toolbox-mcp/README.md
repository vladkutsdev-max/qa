# `qa-toolbox-mcp`

A stdio **Model Context Protocol (MCP)** server exposing 9 deterministic QA tools backed by [`tools/qa_toolbox/`](../../../tools/qa_toolbox/), returning `structuredContent` and emitting OpenTelemetry spans.

## Exposed Tools

| Tool | Purpose | Read-Only |
| :--- | :--- | :--- |
| `summarize_test_report` | Parse JUnit XML or Playwright JSON reports and cluster failures by error signature | Yes |
| `sanitize_har_file` | Redact auth headers, cookies, API keys, passwords, and JWTs in `.har` files | Writes `.sanitized.har` |
| `inspect_har_errors` | Surface 4xx/5xx responses, slow endpoints, mixed content, and potential leaks | Yes |
| `generate_edge_case_inputs` | Deterministic boundary/negative test vectors (`strings`, `unicode`, `dates`, `numbers`, `emails`, `urls`, `files`) | Yes |
| `validate_agent_skills` | Lint `SKILL.md` directories against the Agent Skills specification | Yes |
| `analyze_git_diff_risk` | Map a git diff to QA risk domains (auth, billing, migrations), flag missing tests & anti-patterns | Yes |
| `track_flaky_tests` | Persist JUnit/Playwright runs in SQLite and classify `NEW_REGRESSION` vs `CHRONIC_FLAKE` | Updates `.qa-history.db` |
| `validate_qa_output` | Validate any agent JSON output against strict Pydantic v2 QA schemas | Yes |
| `record_traceability_link` | Record/query requirement-to-test traceability links in SQLite with OTel `trace_id` | Updates `.agents/traceability.db` |

## Registration Example

Add to your client's MCP config (replace `/path/to/qa` with your local clone path):

```json
{
  "mcpServers": {
    "qa-toolbox": {
      "command": "python3",
      "args": ["/path/to/qa/mcp/servers/qa-toolbox-mcp/server.py"]
    }
  }
}
```
