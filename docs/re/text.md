# Text: encoding, control codes, where it lives, pointers

Encoding is plain Shift-JIS (cp932) everywhere (verified by decoding every source below). NUL terminated or
length prefixed. The font is the PSP system font through `sceLibFont` (verified: EBOOT imports; no font file or
PGF on the disc), so there is no in-game glyph table to extend.

## Inline tags (seen in the strings; arguments not yet proven on screen)

`#n` line break, `#Scale[x]`, `#Speed[x]`, `#Color[n]`, `#Style[n]`, `#I[n]` (icon?), `#Kn[a,b]`, `#X[n]` (x offset),
`#CG[id]` (in the plain story files). EBOOT also has `%d`/`%s` format strings.

## Sources

| Source | Text | Size | Pointer / length format |
|---|---|---|---|
| `05_Event.uni` | event scripts, STCM2L | 6,570 strings, 126k chars | see below |
| `01_Minku` members 14-18 | long story text (5 identical copies), CRLF, starts with a speaker line | 38k chars each | none (whole blob) |
| `01_Minku` member 13 | the same kind of blob, shorter | 6k chars | none |
| `02_SD` member 101 | world/lore entries, CRLF | 17k chars | none |
| `02_SD` member 102 | side stories with `#CG[n]` | 8k chars | none |
| `02_SD` member 18 | `TLL000` string list (help and tips) | 379 strings, 15k chars | u32 offsets |
| `02_SD` members 0 and 1 | `SDL` data tables (names, descriptions) | ~22k chars | fixed-width fields |
| `SYSDIR/EBOOT.BIN` | system, save, battle and menu messages | ~225 strings, 5k chars | NUL slots; absolute pointers |
| `01_Minku` `CL3L` members | developer menu (member 1), script-list labels, a sample (599) | ~1k chars | not player text (**guess**) |

All verified by decoding. Which of the duplicated copies the game reads is unproven: translate every copy.

### STCM2L (verified: all 239 scripts walk to their export table with no desync)

`"STCM2L " + build date`, u32 export offset at 0x20, `CODE_START_` marker (12 bytes), then instructions:
`u32 is_call, u32 opcode_or_target, u32 nparams, u32 length`, `nparams` x 3 u32, then data blocks
`u32 type, u32 words, u32 one, u32 bytes, bytes[...]` (`words * 4 == bytes`). Parameters below the
`0xff000000` range are **absolute offsets** from the STCM2L start (to data blocks or instructions), so a longer
line means moving everything after it and fixing those offsets, call targets and the export table.
`tools/stcm2l.py` does that (verified: all 340 scripts on the disc rebuild byte-identical and keep every reference
when every block grows; a grown event runs in PPSSPP). Two cases the event scripts hardly show: a jump may point
at the end of the code, and some instructions (effect scripts) have 12 zero bytes between the parameters and the
first data block. The parser refuses non-zero bytes it cannot name, since an offset there would not move.

| Opcode | Meaning (from its strings) | Strings |
|---|---|---|
| 0xCD (205) | dialogue line | 5287 |
| 0xD1 (209) | speaker name | 737 |
| 0xD3 (211) | choice | 244 |
| 0x0C (12) | notice (affection change, tutorial start) | 154 |
| 0xF9 (249) | tutorial text | 148 |

### SDL tables (verified: size = 0x100 + count * stride for every table)

Name `Origin*` at 0x20, u32 record count at 0x60, records from 0x100 with fixed stride
(e.g. `OriginCostume` 160 x 232: name at +0, description at +32). Field widths are to be measured in phase 4;
a translation must fit the field.

### TLL (verified)

`"TLL000\0\0", u32 count, u32 table offset (0x54), u32 first string offset`, then `count` u32 offsets from the
member start.

### EBOOT

`pyeboot.decrypt('EBOOT.BIN', out)` gives a static `ET_EXEC` ELF at 0x08804000 (verified), one segment, no
relocations. Strings: `python -X utf8 tools/recon/elfscan.py work/re/EBOOT.ELF work/re/eboot_jp.tsv`; player
text sits from file offset 0x372000. 65 of 225 have a 32-bit pointer word; the rest are **guess**: `lui`/`addiu`.
Free space: the NUL padding after each string (verified layout); growing the ELF means enlarging the segment
(`platform-psp.md`), not yet tried.
