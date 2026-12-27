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

## For phase 8 (not reached yet; seen on the render sheets only)

Phase 8 has to see every graphics row in the game. These need a route the scene list does not have:

- Battle effects: are the mirrored ones the right way round, and does anything miss the two cleared strokes
  `a407ca31f5`, `a9576ca743`? (The headless runs of a skill showed no effect animation.)
- Roulette, story cut-ins.
- Stat-up lettering `444d0cd86c` (が is cleared, so it should read "ATK UP 5").
