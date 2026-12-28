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
- `references/translation.md` §Review: a reviewer's suggested line can cover only part of a long box. Applying it as a
  replacement drops the rest; compare lengths with the old line after each round (15 lines here).
- `assets/batches.py`: lines of only punctuation or digits (…, ！？) reach no translator and stay blank. List entries
  with no English before the build.
- `references/graphics.md`: battle sound effects can be drawn mirrored. Flip a kana that reads as nonsense before
  guessing it, and compare the masks of all of them: pairs are mirror images.
- `references/graphics.md` §Parallel redraws: a fit check says nothing about leftover strokes of the Japanese. Ask the
  redraw agents for 3x crops against the original, and look at the sheets yourself.
- `references/graphics.md` §Edit and re-import: a texture can sit on the disc twice, once in its archive and once gzipped
  inside the executable. The game showed Japanese for 129 members whose archive copy was English. Search the
  decompressed streams of the EXE too, and look at the redraws in the game before calling them done.
- `scripts/qa_gate.py`: a verdict file rewritten with the same words keeps its first-seen time (`.mtimes`), so after
  the sheet changed it still prints NO VERDICT. Write a new note, saying what was fixed.
- `references/platform-psp.md`: a PSP game can keep PS2 texture habits: 256-colour palettes with entries 8-15 and 16-23
  of every 32 swapped, and 0x80 as opaque. Read plain, a sheet looks almost right (noisy edges, odd outlines), so
  compare one decoded texture with the emulator's picture, colour by colour, before any redraw.
- `references/translation.md` §Review: a story verdict of `fixed` written by hand passes `qa_gate.py` with no second
  reading. Keep the hash of the text each report judged and compare it (`tools/review.py`, `tools/check_phase6.py`).
- `assets/batches.py`: nothing notices a batch that never got a line review. Compare the ids of `work/tl/b*.tsv` with
  those of the pairs files that have a report.
- `scripts/rectcover.py`: on many small boxes side by side it reports each neighbour. Take all boxes of a texture as
  one mask and look only for ink that goes on past it (`tools/gfx.py edges`, with a list of the inspected ones).
- `references/pipeline.md` §Checks: a harness on Windows can start a check with an invalid stdin handle; then
  `subprocess.run` with captured output dies with `WinError 6`. Pass `stdin=subprocess.DEVNULL` in every check script.
- `assets/batches.py`: count line-review coverage from the script, not from the batches: tables translated outside
  numbered batches passed the gate unread (2,501 entries). `tools/batches.py rest NAME` writes the missing pairs files.
- `SKILL.md` §Ground rules: Edit also drops a tab at the end of an edit string in a TSV, which joins two columns. End
  every edit inside a column and count the columns after it.
- `references/graphics.md`: PIL `polygon` paints past its corners; sample points yourself for a tilted sign face
  (`quad:` in `tools/gfx.py`).
- `references/graphics.md`: read the reasons in the kept list against the game. "No readable letters" was スカ, the miss
  effect, lying on its side in two textures; the texture names in the archive (`su_moji`, `ka_moji`) said so.
- `references/graphics.md`: an accepted-edges list can hide real leftovers. Look at the waived crops zoomed, original
  beside redraw, before a phase ends.
- `references/platform-psp.md`: a caption's end time read at 2 frames a second can be half a second short; frame-check
  each end against the original before calling a re-encoded movie done.
- `references/emulator-qa.md` §Debug tool: a scene proven by a non-blank shot can silently miss (a save route that
  answered No left every gallery scene on "no save data"). Look at the shots.
- `references/translation.md` §Review: `qa_gate.py init` drops the verdict of a changed chapter, so run it before
  `review.py story`, or a fresh verdict is thrown away.
- `references/graphics.md` §Voiced FMV: text behind a see-through speech bubble shows faintly through it: paint it out
  inside the bubble too, and check every frame of each slide-in and fade, not one frame per line.
- `references/pipeline.md` §ROM-level checks: a write log made from the finished buffer proves nothing: it takes its
  "intended" bytes from what it should check, and merging overlapping spans hides a write over a write. Log the bytes at
  the write itself (`eboot.Image.put`, `iso9660.patch(log=)`; SHA-1s where a file is hundreds of MB).
- `references/pipeline.md` §ROM-level checks: comparing decoded leaves misses gaps, headers and sector padding inside a
  translated container. Also rebuild the dump's container around the intended leaves and compare whole members.
- `references/pipeline.md` §Leftover Japanese: do not exempt address ranges in a program file. Map code, pictures, sounds
  and fonts by their own headers (`tools/elf_map.py`); here 14,900 hits came down to 88, few enough to read and list by
  offset, bytes and reason.
- `scripts/jp_left.py`: 1.7 s for a 4.7 MB file; the same runs as one `re` pattern take 20 ms (`verify.RUN`).
- `scripts/romdiff.py`: 20 s on a disc image whose files moved (it bisects byte by byte inside allowed ranges); comparing
  the gaps between writes as blocks takes under a second.
- `references/platform-psp.md`: keystone 0.9.2 once returned `(None, 0)` without an error for good MIPS code (1 test run; 0 of 20,000 calls when repeated): check the length of what it gives and ask again.
- `references/pipeline.md` (Checks): `git commit ...; echo $?; git log` in a background job ends with exit code 0 although the hook refused the commit: read `git log` before pushing or reporting it.
- `references/graphics.md` (Edit and re-import): lettering that fits the box of the picture can still lose its edge: the game cuts the label out by a table of its own. Find that table and test the ink against it (4 of 21 help labels were cut by 1-2 px, and no scene showed them).
- `references/emulator-qa.md` (Stress saves): a name placed at "right edge minus letters x fixed width" fits the original's half-width letters only; test the longest and the widest name on every panel.
- `references/emulator-qa.md` (Stress saves): writing the real width of a letter into an engine's glyph object broke another reader of that field (a word drawn 8 times too big in one window). Look at every kind of window after an engine change, not only the one it was for.
- `references/graphics.md` (Edit and re-import): contact sheets at 1x hide unclean clearing (dark dashes, a sliver of a stroke at a tab edge). Look at the original over the redraw at 8x or more for every box on a drawn background, not only at the labels a reviewer flags.
- `references/graphics.md` (Edit and re-import): stroking text twice with FreeType can leave a pinhole where the inner contour of "a" or "e" collapses; a third stroke of another width fills it.
- `references/pipeline.md` (Parallel agents): when shipped lines are re-fitted after the batches, write the new text back to the hand-ins too, or `batches.py check` on them fails later and a `merge --overwrite` brings the old text back.
- `scripts/qa_gate.py` (`read_verdicts`): `VERDICTS/.mtimes` is written without a lock or a rename, so two gate runs at once (a check beside `review.py`) can leave a cut row, and every later check dies with "not enough values to unpack". Move the file away: it is rebuilt from the verdict files. Fix: write to a temp file and `os.replace`, and skip rows without three columns.
- `references/emulator-qa.md` (Tours): a tour that skips unchanged events must log loads at the lowest loader routine. Ours watched the upper one; the tutorials call the lower one directly, so their redrawn pictures never made an event stale and old shots passed as current. Test: change a picture, and ask which events the check names.
- `references/platform-psp.md` (Textures): "0x80 is opaque" holds per texture, not per game. Take the opaque value from the original picture; new palette entries at 0x80 in a picture that uses 255 are half transparent and let the last picture show through (muddy letters that a render of the file never shows). A zoom tool that drops alpha hides it too.
- `references/emulator-qa.md` (Visual QA): lettering under about 12 px is "unreadable at sheet scale" for a reviewer, at every round. Give such labels sheets of their own at 8x; the verdict then tells a real blur (we had one) from a small picture.
- `references/graphics.md` (Survey): a survey by sheets of likely groups misses lettering painted into backgrounds (a blackboard, a clinic banner, shop signs: found only in phase 9). Cluster every unlisted texture into look-alike families and view them all before calling the survey done.
- `assets/release.py` (STEPS): a harness that re-runs the phase check needs `--force`, or the second run fails because the release files exist.
- `references/pipeline.md` (Release): even changing only GOPs with captions put about 28 MiB of re-encoded footage into xdelta. Keep the original movies in the xdelta target and run the renderer in the patch on the player's own ISO. Test the packaged patch from an empty directory.
- `references/platform-psp.md` (Movies): buffering both credits rolls as RGB in memory can exhaust a busy Windows machine. Decode into temporary files, memory-map the frames and limit concurrent encoders. All four movies here stayed byte-identical.
- `scripts/clean.py` (`is_emulator`): a firmware dump inside PPSSPP (`memstick/PSP/NAND`) isn't seen, only a `bios` or `firmware` name at the folder's top; worked around with a marker folder `tools/ppsspp/firmware/`.
