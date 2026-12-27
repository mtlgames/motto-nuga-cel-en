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
- [ ] `tll:372` ends in leaked source (`},[cr][cr][lf]/*373*/{`): drop it in the translation.
