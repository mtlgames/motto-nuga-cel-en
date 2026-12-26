# Disc layout

| File (under /PSP_GAME) | Finding | State |
|---|---|---|
| SYSDIR/EBOOT.BIN | `~PSP` encrypted; `pyeboot.decrypt` gives a static ELF (text.md) | verified |
| SYSDIR/BOOT.BIN | zero filled, unused | verified (header), unused is a guess |
| USRDIR/Data/*.uni | archives (uni.md); text and textures | verified |
| USRDIR/Data/Movie/0001-0005.pmf | logo, opening, prologue, two staff rolls (graphics.md) | verified by decoding frames |
| USRDIR/Data/sound.bin | audio (voices) | guess |
| PARAM.SFO | TITLE `もっとＮＵＧＡ-ＣＥＬ!` (`tools/sfo.py`) | verified |
| ICON0.PNG, PIC1.PNG | XMB art; PIC1 carries a Japanese blurb | verified |
| SYSDIR/UPDATE/ | firmware updater, not game text | guess |

No earlier fan patch and no official English release found (web search, 2026-12-27). Official Latin spellings
seen on the disc: `NUGA-CEL`, `Nurture Garment Celebration` (logo), `ON THE WAY` (opening theme).

Screens seen (boot route): fiction disclaimer, title with logo and three graphic buttons, Load screen.
