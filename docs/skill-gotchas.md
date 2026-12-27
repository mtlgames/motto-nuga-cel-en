# Skill gotchas

- `SKILL.md` §Ground rules: with context-mode installed, a whole-file Read or a long Bash output comes back as a
  stub; reading with `offset`/`limit` of ~25 lines returns the text.
- `references/graphics.md` §Survey: a subagent's `output_file` can be empty on Windows; its report is in
  `<profile>/projects/<project>/<session>/subagents/agent-<id>.jsonl` (`tools/recon/agent_report.py`).
- `references/platform-psp.md`: `pyeboot.decrypt` 0.3.0 takes two file paths, not bytes.
- `references/platform-psp.md`: an EBOOT can hold every archive member's sector position (here 16-byte rows), so a
  resized archive boots black until that table is rewritten. An identity build cannot catch it: boot a probe ISO
  with every member of an archive grown in phase 3.
- `references/graphics.md` §Survey: the texture sweep must open every container type on the disc (`CL3L` here), or
  whole images (game over) are missing from the list.
- `references/pipeline.md` §Extract: scan coverage by replacing every extracted string with "@" and searching what
  is left; it found `#PAGE`-prefixed story lines the parser had taken for directives.
- `scripts/psp.py`: parallel `Run`s can pick the same debugger port ("debugger port never opened"); retry once.
- `references/emulator-qa.md` §Debug tool: PSP warps need no Lua: `cpu.breakpoint.add` on the script loader and
  `cpu.setReg` over PPSSPP's WebSocket (`tools/debug/warp.py`); `scene_states.py` has a PSP-shaped sibling in
  `tools/debug/regen.py`.
