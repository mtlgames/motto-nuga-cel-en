# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 1. Research and recon is next (phase 0, setup, done 2026-12-27). Last build: unmodified copy of the ISO, byte-identical by `cmp`.
- **Done:** repo wired (hooks, `rom.sha1`, build/check/smoke), PPSSPP headless self-check passed (boot and scripted input), title reached by `tools/routes/boot.txt`.
- **Next:** phase 1. Decrypt EBOOT.BIN (pyeboot is installed), work out the `.uni` archive header, `ART2`/`CLC2` image formats, event script control codes and pointers, the font, and survey graphics text. Starting points: `docs/re/disc.md`. Search for earlier patches and official English names.
- **Open bugs:** none.
- **Not verified:** keyboard input in the PPSSPP window. The GUI runs the build, but an unattended session could not give it focus, so no key was sent. Its default key map is in `tools/emu-config/ppsspp-controls.ini`.
- **Waiting on the user:** (non-blocking) press a key in the PPSSPP window once: `tools/ppsspp/PPSSPPWindows64.exe build/nugacel_en.iso`; Start is Space by default.
