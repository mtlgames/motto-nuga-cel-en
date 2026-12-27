# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 6. Translate is next (phases 0-5 done 2026-12-27). Last build: the English font and engine patches, no
  English text yet.
- **Done (phase 5):** `tools/engine.py` puts a proportional Latin font into the game's own font, expands long EBOOT
  strings from tokens and writes card names sideways (`docs/re/engine.md`, D10-D13). Marker and ruler builds toured:
  every box shows its id. Strings nothing draws are out of `script/` (D14). Every group of strings has a measured box
  with a shot in `docs/boxes.tsv`; `tools/fit.py` is the width gate and also measures English, in pixels. Every letter
  and sign was seen in the game's boxes (`viewer.py --tsv tools/debug/torture.tsv`). Smoke passes.
- **Done (earlier):** `tools/text.py` extracts every string to `script/` (9,024 entries, 180k characters) and writes it
  back byte-exact; `build.py` inserts any `en` in `script/` (`docs/re/text.md`). Repo and emulator wired; recon in `docs/re/`; debug tool (`docs/re/debug.md`):
  `tools/debug/regen.py` reaches 295 scenes from a cold boot (all 239 events, menus, battle, dungeon, save and load,
  staff roll, gallery) and leaves a state and shot for each (`work/states/`, `work/qa/scenes/`); about 15 minutes.
  `tools/debug/warp.py 5 N` warps to one event; `tools/debug/viewer.py` shows any string in the game's box.
  Identity build: `tools/build.py` takes every archive apart (`containers.py`: gzip, CLC2, CL3L; `stcm2l.py`),
  writes it back and keeps the EBOOT's member table in step (`eboot.py`); `--identity` gives the dump back. A probe
  with a re-signed EBOOT, moved and recompressed members and a grown event ran in PPSSPP.
- **Next (phase 6):** glossary (names, items, skills), then translation batches with `tools/fit.py` as the length
  check, reviews by codex (D7), and the graphics text of `docs/re/graphics*.tsv` beside them. Nothing wraps by itself:
  English lines need `#n`, within the lines and pixels of `docs/boxes.tsv`. No square brackets in text: they draw
  nothing.
- **Phase 7 list:** `docs/polish.md` (name entry needs Latin keys, long names on cards).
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
