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
- `references/platform-psp.md`: `sceLibFont` among the EBOOT's strings proves nothing; look for it in the import
  tables (`tools/recon/imports.py`). This game draws its text with its own 1-bit font inside the EBOOT.
- `references/pipeline.md` §Extract: strings of an opcode without a handler are comments. Trace every text opcode to
  the code that draws it before counting its strings (here 166 of them), and list tables no code reads.
- `references/pipeline.md` §Recon: a scan that finds nothing needs a positive control (a value known to be there); one
  here looked in the wrong field and "proved" an absence.
- `scripts/psp.py`: its `--timeout` clock starts before `Run()` queues for an emulator slot, so on a busy machine
  `emu.py --smoke` exits 124 with no shots and the game never ran. `emu.py`'s other platforms start it after. Pass
  `--timeout 3000` until fixed.
- `references/pipeline.md` §Marker: compute a unit's size in pixels from the pitch of repeated digits on a ruler shot,
  not from a scale found in the code: here the code said 0.7 and the screen 0.75.
- `references/pipeline.md` §Marker: a second marker build whose text is a digit ruler measures boxes faster than ids.
- `references/pipeline.md` §Marker: tutorial slides can be pictures of the game's own menus, so Japanese "text" in a
  marker shot may be a texture. Look it up in the graphics survey before hunting for a missed string.
