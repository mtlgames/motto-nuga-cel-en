# Polish list

Engine and layout work to finish before phase 8 reviews final text. Tick a line only after seeing it in the game.

- [x] Name entry: the key pages (`あいうえお`, 英, 数, 記, 難) need Latin letters first, and typing must put one letter in
      each half of a cell (`tools/name_entry.py`: it opens on the Latin page, and 難 leads there).
- [x] Name entry's button help (`elf:3932f8`...): the first two labels have 28 px. They are not cramped.
- [x] Battle card names: long ones ran into the gauge. Names over `SPINE_ROOM` are drawn smaller (`engine.py`); "Thunder
      Fairy", "Momosaburo" and "Unit Gamma" seen on the cards.
- [x] Area menu: the longest dungeon name with ": explore" is 166 px of 179 (`fit.lines`); "Minato Tower Depot" seen.
- [x] Square brackets draw nothing (the story pages end in a stray `]`): `batches.py lint` rejects them outside codes.
- [x] `tll:372` ends in leaked source (`},[cr][cr][lf]/*373*/{`): dropped by `batches.py` (`LEAKED`).
- [x] Hero names: name entry asks for the given name first (D17); the confirm line and the ward panel's ruler print given
      name, then family name (the ruler had no space between them). `#Swap[0]`, one story line, shows the given name.
- [x] Movies 0002-0005: the video carries the English of `movies/` (`tools/movies.py`, D18). Opening, prologue and staff
      roll seen in the game.
- [x] Movie 0003 (voiced): speakers are in the header of `movies/0003.tsv`; every line has 1 s or more and at most 12
      letters a second.
- [x] Movie 0003, the burst bubble over the last two captions: no Japanese in the slide-ins or fades, no two captions
      at once, captions stay behind the see-through bubbles. Frames 1407-1456 decoded and the change seen in the game.
- [x] Ward panel: the widest names that can be typed are narrowed into the ruler line (`engine.FIT`); seen in the game.
- [x] Wording: the open notes of `docs/notes/review-minors.md` applied, their chapters story-reviewed again.
- [x] Formation screen: dungeon name and "Explore!" stay apart. Status screen: "Costume Skill" ran under the skill's
      name; narrowed.
- [x] Options board `11f618ff47`: "Min" and "Max" are whole.
- [x] Dates: day end, save slot and information panel read right.
- [x] Stat labels `3534f269a9`, `40b9d4c2bc`: "Defense", "Strength", "Experience" are whole.
- [x] Fix-Up at day end printed "Fix-UpCostume": `elf:39520c` ends in a space again, as the Japanese does.
- [x] Redrawn textures looked at in the game: menus, shop, workshop and its tutorial, battle, victory, defeat, miss,
      level-up, game over, save, load, options, gallery pages.

## Phase 8 (2026-12-28; the looks are in `tools/debug/picture_hosts.tsv` and `pictures.py --report` keeps the count)

- [x] Battle effects: the mirrored ones read the right way round, and nothing misses the two strokes that were cleared
      (`a407ca31f5`, `a9576ca743`): "SLAM", "STAB", "CRACK" and the others seen whole in host `effect`.
- [x] Roulette: "Start!!", "Stop!!", every stat and "1UP" to "3UP" (hosts `wheel`, `wheel_stop`).
- [x] Stat-up lettering `444d0cd86c`: all five stats stopped on, "MAG 1UP" (host `wheel_stop`).
- [x] Story cut-ins and pictures that events load: seen in the tour of all 239 events.
- [x] Button help: "Undress", "Attack", "Dress" and "Restore" lost the edge of their last letter, since the game cuts out
      less than the lettering's box. They fit now (`tests/test_help_bar.py`, host `help_bar`).
- [x] Information panel: the ace's name ran off the screen (six wide letters) or onto "Ace" (13 letters). It starts
      further right and is a little smaller (`name_entry.py`, scenes `stress_info`, `stress_ace`).
- [x] Battle item window: "Healing" stood 6 px right of centre between L and R (`tools/centred.py`).
- [x] Side stories: overfull pages lost their last row and left an empty page; they are broken between paragraphs now
      (`text.lay_pages`, every page of both stories read in the game).
- [x] Tutorial pictures, options board and four battle effects: new colours were half transparent, so letters looked
      muddy (`gfx.opaque`). Tabs, stat names and remains of kanji on them redrawn.
- [x] Name entry, numeral page: four keys showed 〓; they are ! ? & + now.
- [x] "Fatigue" clear of its gauge, gallery headings centred, "Battle Skill" inside its tab, army names without remains.
- [x] Design sheets: five titles (Nurse, Military, Bondage, Dress Shirt, Animal Suit) were a blur in their tiny frames;
      they stand larger without them now, and the "Wait" sign is bolder (`label/small_*` sheets show every small sign at 8x).

## Phase 9

- [x] Playtest reports resolved in `docs/bugs.md`. The nine affected chapters passed independent review again.
- [x] Clinic banner, shop sign and office blackboard redrawn. The first version of “Master” was too small to read
      vertically. The final version runs horizontally under the chalk umbrella.
- [x] Two labels on `label/small_02` looked unclear on the contact sheet. An independent reviewer read “Cap detail”
      and “Cowboy” from the original frames and 12x crops without being given the words (frames 040 and 044 of
      `work/qa/pictures/sheet/`, verdict `work/qa/verdicts/final9_details.tsv`).
