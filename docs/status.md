# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 5. Engine spike and marker build is next (phases 0-4 done 2026-12-27). Last build: unmodified copy of
  the ISO.
- **Done:** `tools/text.py` extracts every string to `script/` (11,099 entries, 226k characters) and writes it back
  byte-exact; `build.py` already inserts any `en` in `script/` (`docs/re/text.md`). Repo and emulator wired; recon in `docs/re/`; debug tool (`docs/re/debug.md`):
  `tools/debug/regen.py` reaches 289 scenes from a cold boot (all 239 events, menus, battle, dungeon, save and load,
  staff roll, gallery) and leaves a state and shot for each (`work/states/`, `work/qa/scenes/`); about 15 minutes.
  `tools/debug/warp.py 5 N` warps to one event; `tools/debug/viewer.py` shows any string in the game's box.
  Identity build: `tools/build.py` takes every archive apart (`containers.py`: gzip, CLC2, CL3L; `stcm2l.py`),
  writes it back and keeps the EBOOT's member table in step (`eboot.py`); `--identity` gives the dump back. A probe
  with a re-signed EBOOT, moved and recompressed members and a grown event ran in PPSSPP.
- **Next (phase 5):** the system font (`sceLibFont`) draws the text and ASCII comes out wide, near fixed pitch
  (viewer shots): settle spacing, then a marker build over `text.catalog()` and measure every box
  (`docs/boxes.tsv`). Also in phase 5: EBOOT strings longer than their slot need relocating (`text.apply` refuses
  them), and the name-entry grid needs Latin rows (`docs/re/text.md`).
- **Later:** movies 0002-0005 need their video re-encoded; graphics redraws must
  write every copy of a texture (some sit in STCM2L data blocks of `CL3L` `main.DAT`).
- **Open bugs:** none.
- **Debug tool limits:** scenes with no heap name in `scenes.tsv` are proven by a non-blank shot only; no save
  editor yet (D9). Flow 551 (dungeon without a map) shows black and is not a scene.
- **Not verified:** keyboard input in the PPSSPP window. The GUI runs the build, but an unattended session could not
  give it focus, so no key was sent. Its default key map is in `tools/emu-config/ppsspp-controls.ini`. The re-signed
  EBOOT is proven in PPSSPP only, not on a PSP or Vita (say so in the release README).
- **Waiting on the user:** (non-blocking) press a key in the PPSSPP window once:
  `tools/ppsspp/PPSSPPWindows64.exe build/nugacel_en.iso`; Start is Space by default.
