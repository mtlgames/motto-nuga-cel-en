# Disc layout and first look at the data (phase 0 notes)

| File (under /PSP_GAME) | Finding | State |
|---|---|---|
| SYSDIR/BOOT.BIN | All zeros at the start and no Shift-JIS runs: no plain ELF there, decrypt EBOOT.BIN | verified for the header (hex dump); the rest a guess |
| USRDIR/Data/05_Event.uni | Event dialogue in plain Shift-JIS, `#n` = line break; ~4,500 runs, ~119k characters by regex | verified by decoding; `#Kn[1,9999]` and other `#` codes not worked out |
| USRDIR/Data/02_SD.uni | Plain Shift-JIS, ~2,000 runs (item, skill and debug names among them) | verified by decoding |
| USRDIR/Data/01_Minku_gz.uni | 118 gzip members, Shift-JIS text inside, incl. debug-menu-like strings (イベント立ちえチェック "event portrait check") | text verified; reachable debug menu is a guess |
| USRDIR/Data/*_gz.uni | Header table of u16 pairs, first gzip member at 0xA000, aligned members. Payload magics `ART2` (images?), `CLC2` (models/palettes?), `CO2R` | offsets verified; meanings a guess |
| USRDIR/Data/Movie/*.pmf | 5 movies; the opening (skippable with Start) shows Japanese song credits | verified on screen |
| SYSDIR/UPDATE/ | Firmware updater, not game text | guess |

Screens seen (boot route): fiction disclaimer (Japanese), title with logo and three graphic buttons, Load screen with
text box and graphic button labels.
