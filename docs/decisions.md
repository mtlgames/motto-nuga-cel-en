# Decisions

The user's rulings on scope, style and trade-offs, newest last. Read before asking the user anything; if a later
decision replaces one, mark the old one "replaced by D<n>" instead of deleting it. Binding term spellings live in
`glossary.md`; this file holds the why.

D1-D8 are the owner's standing answers from the harness prompt.

| # | Date | Question | Options offered | Decision and reason |
|---|---|---|---|---|
| D1 | 2026-12-27 | Honorifics and name order | keep (-san), drop; JP or Western order | Keep honorifics; Western order (given name first) |
| D2 | 2026-12-27 | Romanization source for names | official art, earlier patch, Hepburn | Official English names where they exist, else an earlier fan patch, else Hepburn without macrons |
| D3 | 2026-12-27 | Credits | stay Japanese, translate | English |
| D4 | 2026-12-27 | Abbreviations | engine work first (default), abbreviate | Default: engine work first |
| D5 | 2026-12-27 | Graphics text left in Japanese | none (default), list | Translate all of it (titles, menus, banners, cards); keep the original logo only if it has no official English version |
| D6 | 2026-12-27 | Specs and plans | need approval, pre-approved | Pre-approved; pass every checkpoint without asking |
| D7 | 2026-12-27 | Review agent | claude, codex, opencode, antigravity | codex |
| D8 | 2026-12-27 | Publishing | - | Commit and push to main; never `gh release create`, never change repo visibility. The run ends at a verified release zip |
| D9 | 2026-12-27 | Debug tool: save editor | write one now, or later if needed | Later, if phase 8 needs it (agent's call under D6): warps and routes reach every scene, saves are encrypted by the firmware, and stress values can be poked into RAM before an in-game save. Game-written saves are tested (`save_done`, `load_done`, `clear_save`, gallery) |
| D10 | 2026-12-27 | Font for the text | the game's wide ASCII, a tiny font, a condensed proportional face | Roboto Condensed (OFL), drawn at the kanji's height with a proportional pen (agent's call under D6): about 2 letters in the room of one kanji, so full names and terms fit without abbreviating (D4). `docs/fonts.md` |
| D11 | 2026-12-27 | Names on battle cards, written downwards | letters stacked upright, letters turned sideways, abbreviate | Turned sideways, read top to bottom (agent's call under D6): 8-9 letters fit the strip, stacked ones 4 |
| D12 | 2026-12-27 | Room for new code, letters and long strings | grow the EBOOT, reuse bitmaps of level-2 kanji | Reuse them (agent's call under D6): no kept string draws them, and the ELF keeps its size. A 〓 on screen now means leftover Japanese |
| D13 | 2026-12-27 | Hero names the game makes up | up to 6 letters per name, enlarge the fields | 6 letters per name (agent's call under D6): name entry reads them back in three two-byte cells per name |
| D14 | 2026-12-27 | Strings the game never shows (event comments, story drafts, find-chance labels, list source remarks) | translate, leave out | Left out of `script/` (agent's call under D6); the proof for each is in `docs/re/text.md` |
| D15 | 2026-12-27 | Graphics text that stays Japanese | redraw all, keep some | Kept (agent's call under D6), listed with reasons in `gfx/kept.tsv`: name tags of a few pixels on costumes (part of the drawing), notes on design sheets nobody can read, distant street signs, the logo word もっと (D5), and textures with only English or digits |
| D16 | 2026-12-27 | Sound effects drawn as kana | romanize, English sound words, leave | English sound words in a comic face (agent's call under D6). Effects whose kana are drawn mirrored get mirrored English: the game flips them for the other side |
| D17 | 2026-12-27 | Order of a hero's two name fields | family name first as in the data, given name first | Given name first (D1): the first field holds the given name, and the name entry plates read First, Last |
| D18 | 2026-12-27 | Movies 0002-0005 | leave, subtitle over the Japanese, redraw the captions | Redraw (D3): times, Japanese and English are in `movies/`; the re-encode is phase 7 work (`docs/polish.md`). Staff names are Hepburn readings, unchecked except the known voice actors |
| D19 | 2026-12-27 | 疲労 "recovers" | literal, reworded | Fatigue is "reduced" or "eased" everywhere: "restores fatigue" reads as adding it |
| D20 | 2026-12-27 | Station signs and maps in the backgrounds | redraw everything, redraw what can be read, leave | Every line big enough to read is English on a whole, redrawn sign face; arrows, line colours and the rows of a few pixels nobody can read stay as drawn (agent's call under D6). Extends D15 |
| D21 | 2026-12-27 | Labels the review found shortened | keep short forms, full words | Full words (D4): Experience, Shinjuku Station, Headquarters, Block 1-5. "Experience" is drawn narrow because the game cuts it at x 128 (seen on the result cards) |
| D23 | 2026-12-27 | Name entry | Latin first with the kana kept, Latin only | Opens on the Latin page and stays there; 6 letters a name; the kana pages stay (agent's call under D6). The level-2 kanji key leads to the Latin page: its bitmaps hold the English (D12) |
| D24 | 2026-12-27 | In-game looks no scene reaches (effect art, roulette, cut-ins, stat-up popup) | hold phase 7, leave to phase 8 | Listed in `docs/polish.md` for phase 8, which must see every graphics row in the game anyway (agent's call, unattended run) |
| D25 | 2026-12-28 | Lines in speech balloons | break at the box, break by the balloon's shape | By the shape (agent's call under D6): the rim of a round balloon leaves 228 px on the right-hand side, a jagged or cloud balloon 222 px, and less on its first line. Limits and shots: `docs/boxes.tsv` |
| D26 | 2026-12-28 | Labels in small hand-drawn frames on the gallery's design sheets | tiny letters inside the frame, drop the frame | Two-line names (Shrine Maiden, School Swimsuit, Sailor Uniform, Dress Shirt, Animal Suit) are drawn larger without the frame, since inside it they could not be read; so are Nurse, Military and Bondage, whose frames are the smallest; the other one-word names keep it (agent's call under D6) |
| D27 | 2026-12-28 | Main menu entry 終了 | "Quit", "End Day" | "End Day" (agent's call under D6): it ends the day ("This will end the day."), and "Quit" reads as leaving the game. The help bar's 終了 stays "Quit" |
| D28 | 2026-12-28 | Name of the ace on the information panel | narrow letters, smaller letters, cut long names | Smaller (scale 0.8) and further right, so that all 224 allies and six wide typed letters fit whole (D4; agent's call under D6): `tools/name_entry.py` |
| D30 | 2026-12-28 | Release version and what the gate re-runs | 1.0, 0.9 | Version 1.0; `docs/status.json` runs `release.py --version 1.0 --force`, since the harness re-runs it over an existing zip (agent's call under D6) |
| D31 | 2026-12-28 | Signs the last sweep found (clinic banner, "DINER" shop sign, office blackboard) | redraw, keep | Redrawn (D5, D20); two textures of a few unreadable strokes are in `gfx/kept.tsv`. "DINER" because "RESTAURANT" cannot be read at that size |
| D32 | 2026-12-28 | Uneven letter spacing in the side story reader | enlarge the window and re-page both stories, leave | Left (agent's call under D6): the pages read correctly at native size; `docs/bugs.md` |
| D22 | 2026-12-27 | Which lines need a line review | the numbered batches, every entry of the script | Every entry of the script (`batches.py unreviewed`), except lines without a word and exact repeats of a reviewed line with the same speaker, Japanese and English |
| D29 | 2026-12-28 | Stat names on the pictures of the status, battle and costume pages | ATK, DEF, MAG, RES, SPD; full words | Full words, narrow where the box is (D4; agent's call under D6). Only the round badges of the prize wheel (about 20 px) keep the short forms |
| D33 | 2026-12-28 | How to ship the captions in D18 (replaced by D35) | whole-image xdelta, local movie rendering | Render on the player's machine (agent's call under D6). A whole-image patch carried 38.8 MiB including re-encoded footage. The .pyz contains an audited xdelta with unchanged movies, the caption renderer, fonts and text. The release check runs the patch on a clean dump and compares the entire result with the tested ISO. |
| D34 | 2026-12-28 | Publishing v1.0 (ends D8) | - | The user asked to publish: repo public, GitHub release v1.0 with the verified zip, then clean the disk |
| D35 | 2026-12-31 | Patch format (replaces D33) | .pyz that draws the captions on the player's PC, whole-image xdelta | The owner's ruling: one plain xdelta that any xdelta patcher applies, with the captioned, re-encoded movies inside, published as v1.1. It carries 38.8 MB of its own, 28.2 MB of it movie footage; the owner was told and approved. `MAX_CARRY_MB` is 40 in this repo for that reason only. The game is the v1.0 image byte for byte, so no new tour or review |
