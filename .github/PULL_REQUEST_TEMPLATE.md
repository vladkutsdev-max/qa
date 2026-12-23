## Summary

<!-- Describe what you added or changed and what QA problem it solves. -->

## Contribution Type

- [ ] New or updated Agent Skill (`skills/<name>/SKILL.md` + `evals/triggers/<name>.json`)
- [ ] Playbook / Checklist (`playbooks/`)
- [ ] Domain Pack (`packs/`) or Starter Template (`templates/`)
- [ ] CLI Tool / MCP Server / Guard Hook (`tools/`, `mcp/`, `hooks/`)
- [ ] Documentation / Bugfix

## Verification Checklist

- [ ] Ran `python3 -m unittest discover -s tests -v` (all tests pass)
- [ ] Ran `python3 tools/validate-skills skills` (all skills valid)
- [ ] Ran `python3 tools/eval-skills` (all trigger & quality evals pass)
- [ ] Ran `python3 tools/qa-doctor --target .` (`ok=True`)
- [ ] Verified **zero secrets**, internal company URLs, or unsanitized `.har` files are included
