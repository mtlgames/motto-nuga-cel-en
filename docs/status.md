# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 9. Version 1.1 (2026-12-31, D35): the v1.0 game, byte for byte, as a plain xdelta patch:
  https://github.com/mtlgames/motto-nuga-cel-en/releases/tag/v1.1 (zip SHA-1
  `5b80d98b0aa02565ba20e144aabea0840eece48c`). Version 1.0 (2026-12-28, D34) stays up beside it.
  The phase 9 check in `docs/status.json` still says 1.0 (its rules forbid editing a passed check): it would now write
  an xdelta zip under the v1.0 name, so run `release.py` with the new version instead.
- **Cleaned (2026-12-31, after v1.1):** `build/`, `work/disc/`, `tools/xdelta3/` and most of `work/` are gone. Before
  more work: `python tools/skill.py fetch_emu.py xdelta3`, unpack the disc (AGENTS.md, Paths), then `tools/build.py`
  (about 10 minutes, the movies are drawn again). `work/re/EBOOT.ELF` is the output of `tools/eboot.py` `decrypt`.
  The release zips stay in `release/`; QA records, reviews and hand-ins stay in `work/`. Without a build `qa_gate.py check` calls all 850 sheets stale.
  `tools/ppsspp/` stays: its `memstick/PSP/NAND` is a firmware dump that can't be downloaded again.
- **Done (phase 9):** seven agent playtesters on the release candidate, every report fixed or ruled in `docs/bugs.md`;
  a last graphics sweep (three more textures redrawn) and nine chapters reviewed again (`check_phase6.py` passed).
  Repeated the phase 8 runs (`work/qa/p9runs/`). All 850 sheets passed, including the blackboard. No scenes pending.
  The tested image, `build/nugacel_en.iso`, has SHA-1 `07aba134f341ce1a0be069520152b636847246b3` in both versions.
- **Next:** player reports (GitHub issues). A new release is again the owner's call.
- **Done (phase 8, 2026-12-28):** `tools/check_phase8.py` proves it: every event played line by line with each choice
  both ways (`tour.py`), every string of the tables shown in the game's own windows (`swap.py`; `cover.py` counts), both
  side stories read page by page, every redrawn label drawn by the game (`pictures.py --report`), choices and boxes
  centred (`centred.py`), 850 contact sheets each with a codex verdict, cold boot smoke. What it found and
  what was fixed: `docs/polish.md`, "Phase 8". How to redo the runs: `docs/re/debug.md`, "Phase 8 runs".
- **Trust in the gates:** two of them passed wrongly until the last day, both fixed. `tour.py` did not see the pictures
  that the lessons load, so changed ones never asked for a new tour (it logs at the lower loader now; all 239 events
  were played again). Lettering on 15 textures was half transparent, which no render of the file showed (`gfx.opaque`).
- **After a change:** text: `batches.py fix`, `lint`, then re-review the chapter it touched (`batches.py chapters`,
  `review.py story`, which writes the verdict itself), or `check_phase6.py` fails; pictures or engine: the runs of
  "Phase 8 runs" again, in that order. The sheets, verdicts, reviews and tours are in `work/` on this machine only.
- **Done (earlier):** all 9,024 strings in English, each in a line review, all 18 chapters story-reviewed as they read
  now (`check_phase6.py`); 347 of 429 textures redrawn, 82 kept with a reason (`gfx/kept.tsv`); movies 0002-0005 with
  English captions; the image is read back after each build (`verify.py`, `check_phase7.py`). How things work:
  `docs/re/README.md`; decisions: `docs/decisions.md`.
- **Open bugs:** none known.
- **Machine:** movie frames are backed by temporary files. Allow 6 GB of free space for a build.
  Emulator slots are shared with other projects, so a run can wait for one.
- **Debug tool limits:** scenes with no heap name in `scenes.tsv` are proven by a non-blank shot only; no save
  editor yet (D9). Flow 551 (dungeon without a map) shows black and is not a scene.
- **Not verified:** keyboard input in the PPSSPP window (an unattended session could not give it focus; default key map
  in `tools/emu-config/ppsspp-controls.ini`), and the re-signed EBOOT on a PSP or Vita.
- **Waiting on the user:** (non-blocking) press a key in the PPSSPP window once (build the ISO first):
  `tools/ppsspp/PPSSPPWindows64.exe build/nugacel_en.iso`; Start is Space by default.
  (non-blocking) The name tags on the swimsuit sprites stay Japanese (D15): a few pixels, part of the drawing. Say so if
  they should be English. (non-blocking) Staff names in `movies/0004.tsv` are guessed readings of the kanji (D18);
  correct any you know.
