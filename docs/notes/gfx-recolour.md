# Second look at the redraws (2026-12-27)

`tools/art2.py` read every 256-colour palette in the wrong order until now, so the rows in `gfx/*.tsv` were written
against pictures with wrong colours: noisy edges, white outlines that were really coloured, grounds that looked torn.
The decoder is fixed. The pictures are now what the game shows. Go through every texture of your groups again, with
`docs/graphics-brief.md` as the rules.

1. `python -X utf8 tools/gfx.py render <group>` writes sheets of original | English pairs to `work/gfx/out/<group>_N.png`.
   Look at every sheet, then at `render ID --zoom 3 [--crop x,y,w,h]` for every texture that isn't obviously right.
2. Compare each pair and fix the rows. What to look for:
   - **Colour**: letters, outline and glow must have the original's colours (example: セーブ is navy and ロード maroon, but
     our "Save" is dark green and "Load" is grey blue; 文字速度 is pink, our "Text Speed" is white). Take the numbers
     from the original with a small script (`gfx.load(gfx.raw_of(ID))`), or drop a `fill=`/`stroke=` that a style
     already gives.
   - **Ground**: tabs, tags, ribbons and title bars must be whole behind the letters: no bites out of the edge, no patch
     of another shade, no leftover strokes. With clean colours, tight `ink` or `col`/`row`/`copy` modes work better than
     before; prefer the one that leaves nothing to see at zoom 3.
   - **Size**: the English is often much smaller than the Japanese. Use the room the original used.
   - **Cells**: the game cuts by fixed rectangles close to the Japanese ink. Seen in the game: "Skill Details" lost its
     first letter and "Show Character" both ends (21586d7bc8), and "Explore!" ran under the dungeon name printed right
     of it (it must not be wider than 探索！ was; the same for 侵攻！ 防衛！ 決戦！). Keep every label within the ink box of
     its Japanese (narrow the letters: `minx=0.6`), except where the label is alone on its row or texture.
3. A texture that is right stays as it is. Don't touch rows of other groups.
4. `python -X utf8 tools/gfx.py check <group>` prints `graphics OK`; render the sheets once more and look at them.

Report in under 200 words: ids changed, ids you are not happy with and why, shortened labels. No pictures.
