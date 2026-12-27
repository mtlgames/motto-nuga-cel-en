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
