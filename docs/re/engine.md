# Text engine

What draws the text, and what `tools/engine.py` changes. Addresses are RAM addresses of the decrypted EBOOT: file
offset in `work/re/EBOOT.ELF` + 0x8804000 - 0x54. Verified by disassembly and in PPSSPP unless marked.

## The font

The game brings its own font. `sceLibFont` is only a leftover name string: no import table lists it
(`tools/recon/imports.py`).

- `FF` font at file offset 0x399ED8: 1 bit per pixel, proportional records. u16 range count (93) at +4; at +0x14 the
  offset of the ranges (u16 first code, u16 end code, u32 first glyph), +0x18 the records (u8 width, u8 height, u16
  bytes, u32 bitmap offset), +0x1C the bitmaps. 7,119 glyphs up to 30x30: ASCII, half-width kana, cp932. The game
  adds the outline and caches 256 drawn glyphs. `tools/recon/fontsheet.py` draws a sheet.
- One-byte characters did not use it: they came from a 16x26 texture (`HalfFont`) at a fixed 14 units, which is the
  wide ASCII of the untouched game.
- Level-2 kanji (0x989F up, 3,390 glyphs, 407 KB of bitmaps) are in no string we keep. `engine.py` gives their
  records to the 〓 glyph and uses the bitmaps for its code and data, so the ELF does not grow. A leftover 〓 on screen
  means Japanese text that was not translated.

## Drawing a string

`TextSet(window name, string)` = 0x088A1B2C, 234 callers. It lays the string out once into objects (0x800 of 28 bytes
at 0x09E84E04); a window (64 of 0x120 bytes at 0x09E92E04) holds position, scale and line height. Windows are
laid out on a screen 640 units wide, so a unit is 0.75 pixels (measured: ten digits of the ruler build are 60, 75 and
82.5 pixels at scale 0.7, 0.8 and 0.9). A window's own scale, 0.7, holds until a string brings a `#Scale`. At scale 1 a
kanji moves the pen 26 units, a letter of the new font about 12; each step is rounded to a whole unit. `tools/debug/textlog.py` logs every call of a scene with caller, window and text (`--slots`: where the
objects are). `tools/recon/textwin.py` lists the windows from the code.

- Nothing wraps by itself: only `#n` breaks a line (verified with the ruler build: digits run on past every box).
- A string of a single byte is not drawn.
- Strings are built with `sprintf` (0x0880DAFC) into stack buffers of 128 to 4,096 bytes; the tokens below keep a long
  English string at 3 bytes there.

| Tag | Effect |
|---|---|
| `#n` | new line, `#LineH` units down or 32 x scale |
| `#Scale[f]`, `#Width[f]` | size; extra horizontal scale |
| `#Pos[x,y]`, `#X[n]`, `#Y[n]` | move the pen, in units |
| `#Color[n]` | palette entry 0-15 |
| `#Style[n]` | 0, 1, 2, 3: alignment; 1 is centred, the rest **guess** |
| `#LineH[n]` | line height |
| `#Speed[f]` | typing speed, 0 = at once |
| `#Effect[n]` | 0-4, not looked at |
| `#I[n]` | icon |
| `#Swap[0]`, `#Swap[1]` | the hero's names, 6 letters each (fields of 8 bytes, but name entry has three 2-byte cells per name) |
| `#Kn[a,b]` | expression of the portrait in slot a; draws nothing |

## What engine.py changes

1. **Letters.** `fonts/latin.png` replaces glyphs 0x20-0x7E and the cp932 codes of — … ‘ ’ “ ”; one-byte letters go
   down the two-byte path (0x088A285C, 0x088A28D0) and move the pen by their own width (hook at 0x088A2A68). A letter
   types at twice the speed of a kanji. é ñ É ü ö ♥ sit on `` \ ^ ` | { } `` (`fontgen.LENT`).
   `[` and `]` alone still draw nothing: the story pages end in a stray `]` that the original hides the same way.
2. **Tokens.** Byte 1 and two digits (base 75 from `0`) stand for a string kept in the freed bitmaps. `text.apply`
   puts one in every EBOOT slot and table field its English does not fit. The entry of `TextSet` expands them (hook at
   0x088A1B5C, buffer of 4,096 bytes). Fields that other code reads hold plain bytes: `OriginChara` names (31 bytes,
   the card splitter below), `OriginHeroRandName` (6), and the texts of `eboot_text.FIRMWARE`, which the PSP's save
   menu shows.
3. **Sideways names.** Battle cards write names downwards, one kanji per line (0x0889B43C). For a name in letters the
   splitter now emits byte 2 and the letter; the expansion turns that into a glyph of `fonts/spine.png`, turned by 90
   degrees, with its width as the line height.
4. **Moved strings.** A string the PSP's save menu shows cannot be a token (the firmware reads it). When its English is
   longer than its slot, the code that loads its address (`lui`/`addiu` of `eboot_text.MOVED`) is pointed at a copy in
   the freed bitmaps, at most 63 bytes. One so far: 0x392768.

## Name entry (`tools/name_entry.py`)

Six two-byte cells at 0x99A3E90, three per name, cursor halfword at 0x99A3E88, page halfword at 0x99A3EBC (0 kana, 1
kanji, 2 Latin, 3 digits), joined name at 0x99A3EA0. Writer 0x882D3AC, inline delete 0x882D548, joiner 0x882E14C(first
cell, last cell). The patch puts one-byte letters into half cells (6 letters a name), deletes one letter at a time,
opens and stays on the Latin page. `#Swap[0]` is cells 0-2, which now hold the given name (D17). The ward panel's ruler
format is at file offset 0x393DD0; byte 3 before its two names (`engine.FIT`) becomes `#Width[f]`, 1.00 or less, so
that any typed pair fits the 103 px line (verified: `@@@@@@ MMMMMM` and six Ws twice). The ace on the information panel (0x883D998)
starts at 394 - 14 x letters in the original; it now starts at 380 - 12 x letters at scale 0.8, which keeps every ally's
name and six Ms between the label and the screen's edge. A character's experience is at work + 0x154 + 0x124 x n (work = `*0x999EF3C`).

A sideways name whose line heights pass `SPINE_ROOM` gets `#Scale` and the small `#LineH` table (`EXPAND`).

## Scripts

Opcodes go through a table of handlers in RAM (0x099A40BC, filled by 193 calls of 0x08842134). An opcode without a
handler falls to the built-in cases (0-16, jump table 0x08A23C18). 0x0C has no handler and its built-in case only steps to
the next instruction (0x088406EC): it is a comment, so its strings are never shown.

## Boxes

`docs/boxes.tsv` has one row per box, measured on the ruler build (`tools/marker.py ruler`), where every line is digits
until past the edge. `tools/fit.py` knows which box each string is drawn in and checks the English against it.
A dialogue line (opcode 0xCD) says in parameter 0 where it goes: 0 the left speaker, whose balloon is on the right, 1 the
right speaker with the balloon on the left, 2 the bar across the screen. Parameter 1 is the balloon's shape: 0 oval, 1
thought cloud, 2 jagged. The rim leaves each shape another width, so `text.py` marks lines in clouds and jagged balloons
`shout` and `docs/boxes.tsv` has a row for each: `dialogue`, `dialogue_right`, `dialogue_shout`, `dialogue_shout_right`.

## The rest of the ELF's data

`tools/elf_map.py` reads these from their own headers and sizes (**verified**: each PNG's checksums hold, every VAG size
ends on the next object, the character table's 6,900-odd rows agree with Shift-JIS but one):

| File offset | What |
|---|---|
| 0x54-0xCACF8 | machine code (`.text`, `.sceStub.text`) |
| 0xCD0A0-0x21F420 | gzip streams of 129 archive members, then their table ([uni.md](uni.md)) |
| 0x220BEC-0x27CDBB | five PNG pictures: three save icons, two 480x272 ([graphics.md](graphics.md): no text but the logo) |
| 0x286AD4-0x36AAE4 | `VAGp` sounds, 48-byte header with the source file's name in UTF-8 (定音.wav), then samples |
| 0x36ACE0-0x371958 | Shift-JIS to Unicode, u16 pairs |
| 0x399ED8-0x476D9A | the font (above) |

Outside them 88 runs of bytes read as Japanese: name entry's kana, developer messages, numbers. `tools/jp_known.tsv`
lists each with its offset, bytes and reason, and `tools/verify.py` fails on any other.
