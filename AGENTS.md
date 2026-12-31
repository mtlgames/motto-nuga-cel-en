# Motto Nuga-Cel! Nurture Garment Celebration (PSP, ULJM05654) English translation

Skill: translate-retro-game (Claude Code: plugin, enabled in .claude/settings.json; other agents: SKILL.md in the folder `python tools/skill.py` prints; `python tools/skill.py <script.py> ...` runs one of its scripts). Read it before ROM, text or QA work.

## Commands (run from repo root)
- Fresh clone: `git config core.hooksPath tools/hooks`, `pip install -r requirements.txt`, FFmpeg with libx264 on PATH (the build re-encodes movies), then `python tools/skill.py fetch_emu.py <ppsspp|ppsspp-headless|xdelta3>`
- Build:    `python -X utf8 tools/build.py`        -> build/nugacel_en.iso (checks the dump against `rom.sha1` first); `--identity` proves a no-edit build equals the dump
- Check:    `python -X utf8 tools/check.py`  (tests, text lint, width gate, graphics; then builds the ISO and reads it back: `verify.py`, `movies.py check`). `--quick` skips the image; the pre-commit hook skips it when nothing staged goes into it
- Text:     change lines with `python -X utf8 tools/batches.py fix FILE.tsv --since none` (id, new English; breaks lines and checks them), then `lint`; compare a reviewer's suggestion with the whole old line first
- Graphics: rows in `gfx/<group>.tsv` (format: docstring of `tools/gfx.py`), then `gfx.py check`, `gfx.py edges` (leftover strokes) and `gfx.py render GROUP` (before/after sheets in `work/gfx/out/`; look at them). Movie text: `movies/`
- Review:   `python -X utf8 tools/review.py story|batch|pairs ...` (`batches.py rest NAME` writes pairs of lines no review covers; codex; `story` writes the verdict and the hash of the text it judged, never write one by hand); phase 6 gate: `python -X utf8 tools/check_phase6.py`
- Smoke:    `python tools/skill.py emu.py build/nugacel_en.iso --out work/qa/smoke --route tools/routes/boot.txt --smoke`
- Fit:      `python -X utf8 tools/fit.py`  (width gate: every string's box in `docs/boxes.tsv`, English measured in pixels; `--groups` lists the groups)
- QA text:  `python -X utf8 tools/marker.py marker|ruler OUT.tsv`, then `build.py --text OUT.tsv --out ISO` (ids or digits in every box)
- QA:       `python -X utf8 tools/check_phase8.py` (gate: smoke, every line, string and label seen in the game, centring, verdicts); how to redo the runs behind it: `docs/re/debug.md`, "Phase 8 runs"
- Scenes:   `python -X utf8 tools/debug/regen.py [--only REGEX]` (debug tool; `warp.py`, `viewer.py` and `textlog.py`, which logs a scene's strings, beside it)
- Release:  `python -X utf8 tools/release.py --version X.Y [--force]` (rebuild, make the xdelta zip and verify it, D35. Never publish without the user)
- Clean:    `python tools/skill.py clean.py .` (lists rebuildable/downloadable files; `--yes` deletes; not `tools/clean.py`, which also deletes records the gates read)

## Paths
- Original ISO: `rom/Motto Nuga Cel.iso` (gitignored; SHA-1 in `rom.sha1`, checked by `tools/check_rom.py`). Unpacked disc: `work/disc/` (`python -X utf8 tools/iso9660.py x "rom/Motto Nuga Cel.iso" work/disc`).
- Emulators: GUI in `tools/ppsspp/` (v2.0.2, https://github.com/hrydgard/ppsspp/releases/download/v2.0.2/PPSSPP-v2.0.2-Windows-x64.zip; gitignored; key map in `tools/emu-config/`); headless QA fork qa-4, one per machine in `%LOCALAPPDATA%\translate-retro-game\ppsspp-headless\`. No Lua on PSP.
- Savestates: `work/states/`. Proof shots: `work/qa/shots/`; `docs/screenshots/` holds only the 4 project-page images.
- Glossary: `glossary.md`. RE notes index: `docs/re/README.md`. Fonts and their licences: `docs/fonts.md`.

## Rulings
- Edit source files (.py .lua .asm .tbl .json) only with the file-edit tool; scripts here read and analyse, never `.replace()` and write back.
- Subagents: dispatch the agent types (translator, reviewer, visual-qa, playtester, graphics) shipped by the plugin as `translate-retro-game:<type>` (Claude Code), `.codex/agents/` (Codex) or `.opencode/agents/` (opencode), never general-purpose: their short tool list cuts each agent's start-up context from ~43k to ~9k tokens.
- The user's decisions, with the options and reasons: `docs/decisions.md`. Read it before asking the user anything; add each new ruling there the same session.
- Player bug reports: GitHub issues (`gh issue list --label bug`). Copy the attached save into `work/states/`, reproduce in the emulator, fix, commit with `Fixes #N`, and update `docs/status.md`.
- Scanning the `.uni` archives: thousands of gzip members per file; decompress in bounded slices (never `b[off:]`) and one process per archive.

## Status
`docs/status.md`: done, next, open bugs. `docs/status.json`: each phase's check and whether it passed (rules inside); flip `passes` only after its check exits 0. Update both at the end of every session.
