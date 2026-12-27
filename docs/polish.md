# Polish list

Engine and layout work to finish before phase 8 reviews final text. Tick a line only after seeing it in the game.

- [ ] Name entry: the key pages (`あいうえお`, 英, 数, 記, 難) need Latin letters first, and typing must put one letter in
      each half of a cell. The game keeps six two-byte cells at 0x99A3E90 (three per name) and prints each with `%c%c`
      (0x0882DFxx); two letters in a cell already display and save (the random names do it).
- [ ] Battle card names: 8-9 letters fit the 49 px strip, longer ones run into the gauge. Shorten the step or the
      `#Scale` for long names in `engine.py`'s splitter.
- [ ] Name entry's button help (`elf:3932f8`...): the first two labels have 28 px. Move them in the format string if
      "OK" and "Back" look cramped.
- [ ] Area menu: a dungeon's name and the suffix `elf:3933fc` (を探索) are printed as one row of 179 px. Check the longest
      dungeon name with its English suffix there; `tools/fit.py` measures the two apart.
- [ ] Square brackets draw nothing (the story pages end in a stray `]`): lint English text for `[` and `]` outside the
      control codes.
- [x] `tll:372` ends in leaked source (`},[cr][cr][lf]/*373*/{`): dropped by `batches.py` (`LEAKED`).
- [ ] Hero names: name entry must ask for the given name first (D17), and the ward owner line `elf:393244` (`%s %s`)
      must print given name, then family name.
- [ ] Movies 0002-0005: re-encode the video with the English of `movies/` in place of the Japanese (D18). Keep the packs
      and PES headers and put re-encoded H.264 access units of at most the old size in them (skill
      `platform-psp.md`); sibling repos did this in `weiss-schwarz-portable-second-turn-en/tools/pmf.py` and
      `seitokai-no-ichizon-lv-2-portable-en/tools/opmovie.py`. Frame-check the caption times first: they were read at
      2 frames a second.
- [ ] Movie 0003 (voiced): name the speaker of every line in `movies/0003.tsv` (the voices and cuts decide, not the
      place column) before the encode. At least 1 second a line, about 15 letters a second.
- [ ] Wording: apply the open notes of `docs/notes/review-minors.md` in one round, then `batches.py chapters` and
      `review.py story` on the chapters they touch.
- [ ] Battle effects in the game: are the mirrored ones the right way round, and does anything miss the two cleared
      strokes `a407ca31f5`, `a9576ca743`?
- [ ] Redrawn textures were looked at in the game on the main menu, party, shop, system, dungeon and formation screens
      only. Look at the rest too: battle results, roulette, crafting, gallery pages, story cut-ins, tutorial pages.
- [ ] Formation screen: the dungeon name is printed right of "Explore!" at a fixed place; check that the two stay apart
      with the longest name. Status screen: the "Costume Skill" / "Unique Skill" marks lie under the skill names.
- [ ] Options board `11f618ff47`: "Min" and "Max" reach 2-4 px past the Japanese; check that the game doesn't cut them.
- [ ] Dates: 年 and 月 became `/` and 日 was cleared in the calendar textures. Check the date line in the ward map, the
      summary panel and the save screen.
- [ ] Stat labels `3534f269a9`, `40b9d4c2bc`: long words may be cut by the game's own rectangle ("Defense", "Strength").
      "Experience" was, and is fixed (scene `battle_result`).
- [ ] Stat-up lettering `444d0cd86c`: が is cleared, so it should read "ATK UP 5".
