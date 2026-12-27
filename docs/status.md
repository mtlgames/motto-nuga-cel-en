# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 8. QA in the emulator is next (phases 0-7 done 2026-12-27). Last build: all text, graphics and movie text
  in English.
- **Done (phase 7, second review, 2026-12-28):** both Important findings and the three Minor ones are fixed. (1) The
  build logs each write where it makes it, with the dump's bytes and the bytes asked for (`eboot.Image.put` ->
  `ISO.elf-writes`; `iso9660.patch(log=)` -> `ISO.disc-writes`: file with padding, directory record, volume size).
  `verify.py` holds the disc to these logs, fails on overlapping writes and rebuilds each translated member around its
  intended leaves, so gaps and padding count. (2) The Japanese scan covers the whole ELF: `tools/elf_map.py` reads
  code, pictures, sounds and glyphs by their own format, and any other run must be in `tools/jp_known.tsv` with its
  offset, bytes and reason (88 are). (3) The prologue's captions are 19 px, long ones on two lines. (4) Tests decode
  every branch and `lui`/`addiu` pair around the hooks and the moved string. (5) `check.py` builds the image and reads
  it back; the hook runs it so when something staged goes into the image. A movie that passed is not decoded again
  while its inputs are the same (`movies.py check --fresh` does). Decoding one takes 2 minutes and about 3 GB of
  memory; with other jobs on the machine it can stop with a MemoryError, which says nothing about the movie: run again.
- **Done (phase 7 review, 2026-12-27):** the five Important findings are fixed. (1) Typed names are narrowed into the
  ward panel's ruler line (`engine.FIT`). (2) The prologue's captions and bubbles have hand-set frame ranges and follow
  the bubbles (`movies.py`, `SHOWN`); `movies.py check ISO` decodes the image's movies and fails on Japanese or the
  original. (3, 4) `tools/verify.py` reads the image back: write log, every leaf, every string at its place, Japanese
  scan with reasons (`tools/jp_known.tsv`); `check_phase7.py` runs it. (5) OpenCV is in `requirements.txt`, FFmpeg is
  documented, a fresh venv builds the same ISO.
- **Done (phase 7):** `docs/polish.md` is ticked. Name entry types Latin letters, two to a cell (`tools/name_entry.py`);
  long names on battle cards are drawn smaller; `tools/movies.py` re-encodes movies 0002-0005 with the English of
  `movies/`; the wording notes are applied; square brackets are linted. `tools/check_phase7.py` runs `check.py`, the
  build, `romdiff.py` against the dump, the movie check and the polish ticks. 297 scenes reached on the build. The debug
  scene `clear_save` never saved (its route answered No), so the gallery had not been seen until now.
- **Done (phase 6):** all 9,024 strings are in English, reviewed by codex batch by batch and then twice chapter by
  chapter (18 chapters, reports and verdicts in `work/qa/story/`, this machine only). 344 of the 424 textures of the
  survey are redrawn from `gfx/*.tsv`; 80 keep their Japanese with a reason (`gfx/kept.tsv`, D15). `PIC1.PNG` is redrawn
  by `tools/pic1.py`. The movies' text is translated with its times in `movies/`. `tools/check_phase6.py` proves all of
  this; `tools/check.py` now also runs the text lint, the width gate and the graphics check. A tour of the build found
  two faults that before/after sheets hid, both fixed: the EBOOT holds its own copy of 129 members, which the build now
  rewrites (`eboot.set_copies`, `docs/re/uni.md`), and 256-colour palettes are in the PS2's order (`tools/art2.py`),
  so every redraw got a second look with the right colours (`docs/notes/gfx-recolour.md`).
- **Done (phase 6 review, 2026-12-27):** the harness's review found gaps, all closed: `b037` and `b039` have their line
  reviews; all 18 chapters were reviewed again as they read now, each with nothing Critical or Important; the info menu
  says "Information"; the range icons are C, M, L, SP. `check_phase6.py` now also checks the batches, that every line
  was in a line review, that each story report judged today's text, and leftover strokes (`gfx.py edges`, which found
  and led to fixing two). Minor notes: `docs/notes/review-minors.md` (open ones are on the polish list).
- **Done (phase 6, second review, 2026-12-27):** its Important findings are fixed. (1) 2,386 entries translated outside
  the numbered batches got their line reviews (`batches.py rest`, `review.py pairs`); 654 are recorded repeats of a
  reviewed line; the gate and a test now count from the script. Chapters 13 and 18 were reviewed again. (2) The station
  boards and block flags are whole redrawn sign faces (`quad:` in `gfx.py`); a look at the waived edges also found and
  fixed strokes at "Victory", "Result" and a few tabs, and スカ (the miss effect), which had been listed as unreadable.
  (3) Experience, Shinjuku Station, Headquarters are full words; "Experience" was seen whole on the result cards (new
  scenes `battle_miss`, `battle_result`). Rulings D20-D22.
- **Done (phase 5):** `tools/engine.py` puts a proportional Latin font into the game's own font, expands long EBOOT
  strings from tokens and writes card names sideways (`docs/re/engine.md`, D10-D13). Marker and ruler builds toured:
  every box shows its id. Strings nothing draws are out of `script/` (D14). Every group of strings has a measured box
  with a shot in `docs/boxes.tsv`; `tools/fit.py` is the width gate and also measures English, in pixels. Every letter
  and sign was seen in the game's boxes (`viewer.py --tsv tools/debug/torture.tsv`). Smoke passes.
- **Done (earlier):** `tools/text.py` extracts every string to `script/` (9,024 entries, 180k characters) and writes it
  back byte-exact; `build.py` inserts any `en` in `script/` (`docs/re/text.md`). Repo and emulator wired; recon in `docs/re/`; debug tool (`docs/re/debug.md`):
  `tools/debug/regen.py` reaches 297 scenes from a cold boot (all 239 events, menus, battle, dungeon, save and load,
  staff roll, gallery) and leaves a state and shot for each (`work/states/`, `work/qa/scenes/`); about 15 minutes.
  `tools/debug/warp.py 5 N` warps to one event; `tools/debug/viewer.py` shows any string in the game's box.
  Identity build: `tools/build.py` takes every archive apart (`containers.py`: gzip, CLC2, CL3L; `stcm2l.py`),
  writes it back and keeps the EBOOT's member table in step (`eboot.py`); `--identity` gives the dump back. A probe
  with a re-signed EBOOT, moved and recompressed members and a grown event ran in PPSSPP.
- **Next (phase 8):** visual QA over tours of the scenes (`qa_gate.py`), and the looks `docs/polish.md` lists as "For
  phase 8": battle effects, roulette, story cut-ins, stat-up lettering. Set phase 8's `check` to the repo's manifest.
  After a text change run `batches.py fix`, `lint`, and re-review the chapter it touched
  (`batches.py chapters`, then `review.py story`, which writes the verdict itself), or `check_phase6.py` fails.
- **Open bugs:** none. (`check.py` and `check_phase6.py` crashed when started without a usable stdin; fixed 2026-12-27.)
- **Debug tool limits:** scenes with no heap name in `scenes.tsv` are proven by a non-blank shot only; no save
  editor yet (D9). Flow 551 (dungeon without a map) shows black and is not a scene.
- **Not verified:** keyboard input in the PPSSPP window. The GUI runs the build, but an unattended session could not
  give it focus, so no key was sent. Its default key map is in `tools/emu-config/ppsspp-controls.ini`. The re-signed
  EBOOT is proven in PPSSPP only, not on a PSP or Vita (say so in the release README).
- **Waiting on the user:** (non-blocking) press a key in the PPSSPP window once:
  `tools/ppsspp/PPSSPPWindows64.exe build/nugacel_en.iso`; Start is Space by default.
  (non-blocking) The name tags on the swimsuit sprites stay Japanese (D15): a few pixels, part of the drawing. Say so if
  they should be English. (non-blocking) Staff names in `movies/0004.tsv` are guessed readings of the kanji (D18);
  correct any you know.
