# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 3. Identity build is next (phases 0-2 done 2026-12-27). Last build: unmodified copy of the ISO.
- **Done:** repo and emulator wired; recon in `docs/re/`; debug tool (`docs/re/debug.md`):
  `tools/debug/regen.py` reaches 289 scenes from a cold boot (all 239 events, menus, battle, dungeon, save and load,
  staff roll, gallery) and leaves a state and shot for each (`work/states/`, `work/qa/scenes/`); about 15 minutes.
  `tools/debug/warp.py 5 N` warps to one event; `tools/debug/viewer.py` shows any string in the game's box.
  Tools: `tools/uni.py` (now rebuilds an archive), `tools/art2.py`, `tools/recon/`.
- **Next (phase 3):** unpack and repack with no edits must give a byte-identical ISO, as a test:
  `uni.rebuild` with every member re-supplied, CLC2 and STCM2L writers, `iso9660.patch`, EBOOT re-sign.
- **Later, from recon:** STCM2L offsets are absolute (relocate on repack); SDL fields are fixed width; the system
  font (`sceLibFont`) draws the text and ASCII comes out wide, near fixed pitch (viewer shots), so spacing is the
  phase-5 spike; prove a resized `.uni` member loads (the swapped developer menu did load); movies 0002-0005 need
  their video re-encoded.
- **Open bugs:** none.
- **Debug tool limits:** scenes with no heap name in `scenes.tsv` are proven by a non-blank shot only; no save
  editor yet (D9). Flow 551 (dungeon without a map) shows black and is not a scene.
- **Not verified:** keyboard input in the PPSSPP window. The GUI runs the build, but an unattended session could not give it focus, so no key was sent. Its default key map is in `tools/emu-config/ppsspp-controls.ini`.
- **Waiting on the user:** (non-blocking) press a key in the PPSSPP window once: `tools/ppsspp/PPSSPPWindows64.exe build/nugacel_en.iso`; Start is Space by default.
