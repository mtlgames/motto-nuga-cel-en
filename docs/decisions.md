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
| D22 | 2026-12-27 | Which lines need a line review | the numbered batches, every entry of the script | Every entry of the script (`batches.py unreviewed`), except lines without a word and exact repeats of a reviewed line with the same speaker, Japanese and English |
| D29 | 2026-12-28 | Stat names on the pictures of the status, battle and costume pages | ATK, DEF, MAG, RES, SPD; full words | Full words, narrow where the box is (D4; agent's call under D6). Only the round badges of the prize wheel (about 20 px) keep the short forms |
