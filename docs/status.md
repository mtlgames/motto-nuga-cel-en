# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 2. Debug tool is next (phases 0-1 done 2026-12-27). Last build: unmodified copy of the ISO.
- **Done:** repo and emulator wired; recon in `docs/re/` (archives, STCM2L scripts, SDL/TLL tables, EBOOT strings,
  ART2 textures, movies, graphics survey of 297 rows). Tools: `tools/uni.py`, `tools/art2.py`, `tools/recon/`.
- **Next (phase 2):** the developer menu is still on the disc (`01_Minku_gz` member 1, `CL3L`: pick a battle, jump
  to the world map, event portrait check; labels via `tools/recon/elfscan.py` and `docs/re/text.md`). Find what
  starts it (EBOOT code that loads member 1, or swapping it in for the boot script), else write warps another way.
  Note `emu.py` has no Lua on PSP.
- **Later, from recon:** STCM2L offsets are absolute (relocate on repack); SDL fields are fixed width; the system
  font (`sceLibFont`) draws the text, so ASCII spacing is the phase-5 spike; prove a resized `.uni` member loads;
  movies 0002-0005 need their video re-encoded.
- **Open bugs:** none.
- **Not verified:** keyboard input in the PPSSPP window. The GUI runs the build, but an unattended session could not give it focus, so no key was sent. Its default key map is in `tools/emu-config/ppsspp-controls.ini`.
- **Waiting on the user:** (non-blocking) press a key in the PPSSPP window once: `tools/ppsspp/PPSSPPWindows64.exe build/nugacel_en.iso`; Start is Space by default.
