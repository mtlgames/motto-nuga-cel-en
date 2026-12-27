# Text: encoding, control codes, where it lives, pointers

Encoding is plain Shift-JIS (cp932) everywhere (verified by decoding every source below). NUL terminated or
length prefixed. The font is the game's own, inside the EBOOT: see [engine.md](engine.md), which also lists the inline
tags. The plain story files add `#CG[id]`, `#PAGE` and `#END`; EBOOT strings have `%d`/`%s` conversions.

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

## Extractor (verified: `tests/test_text.py`)

`tools/text.py extract` writes `script/` (9,106 entries, 181k characters); `text.apply({id: text})` writes them
back through `build.replacements`. An entry can have several places (repeated names, the two table copies). `text.py` `catalog()` holds the places; the JSON only `id`, `jp`, `en` and what a translator needs.

| Files | Entries | id |
|---|---|---|
| `script/event/NNNN.json` (member N) | dialogue (with `speaker`), choices, tutorials | `evN:instruction` |
| `script/names.json` | each speaker name once, written to every name instruction | `name:n` |
| `script/flow.json` | the one player line of the flow scripts (member 502) | `flowN:instruction` |
| `script/story/101,102.json` | one paragraph each | `storyN:paragraph` |
| `script/tll.json`, `script/sdl/Origin*.json` | each string once per column (`max` = field bytes - 1) | first place |
| `script/system.json` | EBOOT slots (`max` = slot bytes - 1) | `elf:offset` |
| `script/title.json` | PARAM.SFO title | `sfo:title` |

Codes in `jp`/`en`: the game's own, plus `[lf]`, `[tab]`, `[cr]` for those control bytes. In story files `#n` is a
CRLF. Speaker of a dialogue line (verified on event 1 against the lines' content): the name instruction's first
parameter is a window slot, the dialogue's first parameter says which slot speaks.

### Story files (verified)

CRLF text, paragraphs open with `　「『（`; blank lines, `#CG[n]`, `#END` and `#PAGE` are kept in place (`#PAGE` can
have text after it on the same line). 101 and 102 are NUL padded to sectors.

What draws them (0x0884E374) shows 15 rows of a page and counts the row behind `#CG[n]`; what turns the page
(0x0884EC90) doesn't count it. So a page of 15 rows lost its last one, and a page the game broke itself had no picture.
English is longer: `text.lay_pages` breaks an overfull page between two paragraphs, 13 rows each, and gives every
part its `#CG[n]` (`tests/test_text.py`; played with `tools/debug/stories.py`).

### Not extracted, on purpose

- `01_Minku` members 13-18, 44k characters of story drafts: the one place that draws story text (`SyusetuTxtWin`,
  0x0884E374) reads the members its table names, `02_SD` 101 and 102; no script loads 13-18 and no loader call has
  those numbers as constants. **Guess** as far as a number computed at run time goes.
- Opcode 0x0C strings (166 in events): comments, the interpreter skips them ([engine.md](engine.md), verified).
- `OriginClassified`, 82 labels of a table of chances ("HP回復（％）"): the two functions that read the table
  (0x0885090C, 0x08850A34) take only the number at +0x40 (verified in the code).
- `tll:373`-`378`: commas and `/*374*/` comments of the list's source file.
- Developer strings: `01_Minku` members 1 and 9 (menus), debug labels of members 502-553, the sample script 599
  (**guess**: no 599 in the code or data, and its lines are filler: ご～にょごにょ, 合成できますＹＯ), effect labels in `11_Effect`, animation labels in `CO2R` members.
- EBOOT: `tools/eboot_text.py` `SKIP` (error messages, an effect key, digit glyphs) and `.wav` names (UTF-8). `SKIP`
  only steers the extractor: `tools/verify.py` still reports every run in there that `tools/jp_known.tsv` does not list.
- **Name-entry charsets** (EBOOT 0x392a48-0x3931bc, kanji grid from 0x383500): the game asks the player for the
  character's name on a kana/kanji grid. An English name needs Latin rows there: engine work for phase 5 or 7.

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
| 0xCE (206) | portrait: window slot, `OriginChara` record (9999 = nobody), expression. With no name set, the plate shows that record's name, so `text.py` takes the `speaker` from it | 0 |
| 0xD3 (211) | choice | 244 |
| 0x0C (12) | comment, never shown | 166 |
| 0xF9 (249) | tutorial text | 148 |

### SDL tables (verified: size = 0x100 + count * stride for every table)

Name `Origin*` at 0x20, u32 record count at 0x60, records from 0x100 with fixed stride
(e.g. `OriginCostume` 160 x 232: name at +0, description at +32). Field widths are in `tools/text.py` `SDL_FIELDS`,
each bounded by the next byte column any record uses (verified on disc; what the game copies them into is not yet);
a translation must fit the field. Members 0 and 1 are two copies whose numbers differ.

### TLL (verified)

`"TLL000\0\0", u32 count, u32 table offset (0x54), u32 first string offset`, then `count` u32 offsets from the
member start.

### EBOOT

`pyeboot.decrypt('EBOOT.BIN', out)` gives a static `ET_EXEC` ELF at 0x08804000 (verified), one segment, no
relocations. Strings: `python -X utf8 tools/recon/elfscan.py work/re/EBOOT.ELF work/re/eboot_jp.tsv`; player
text sits in three data ranges from 0x371a00 (`tools/eboot_text.py` `RANGES`, 260 strings, word aligned, some
behind pointer or float words). About a third have a 32-bit pointer word; the rest are **guess**: `lui`/`addiu`.
`text.apply(english=True)` writes a string in its own slot, or a token for it when it is longer (engine.md).
Free space: the NUL padding after each string (verified layout); growing the ELF means enlarging the segment
(`platform-psp.md`), not yet tried.
