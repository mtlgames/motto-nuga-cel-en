# Skill gotchas

- `SKILL.md` §Ground rules: with context-mode installed, a whole-file Read or a long Bash output comes back as a
  stub; reading with `offset`/`limit` of ~25 lines returns the text.
- `references/graphics.md` §Survey: a subagent's `output_file` can be empty on Windows; its report is in
  `<profile>/projects/<project>/<session>/subagents/agent-<id>.jsonl` (`tools/recon/agent_report.py`).
- `references/platform-psp.md`: `pyeboot.decrypt` 0.3.0 takes two file paths, not bytes.
