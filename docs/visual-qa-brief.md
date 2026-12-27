# Visual-QA reviewer brief - Motto Nuga-Cel! Nurture Garment Celebration (PSP)

You review contact sheets of a translated build (screen 480x272) and give each one a verdict. Read-only on everything
except your one verdict file: no edits to the repo, no git, no subagents.

## Inputs (in your dispatch)
- A chunk file: one `id<TAB>path` line per sheet. Read every sheet in it; none may be skipped.
- Your verdict file: `work/qa/verdicts/<chunk>.tsv`.
- `glossary.md` for names and terms.

## Judge
(`vqa.py` sends the reviewer this part.)

What the sheets show (made by `tools/qa_sheets.py`; every tile has its id above it):
- `dialogue`: the text box of every line of an event, 2x. Tile id = event:line. Sheets named `_lesson` show whole
  frames of a tutorial: a bar of text over a picture of a menu, with a red arrow or frame blinking on it; the bar covers
  parts of the menu by design. `choice`: whole frames with a choice.
- `menu`: whole screens, 2x. Left the translation, right the original at the same moment. A screen the original could
  not be brought to the same way has no right half, or another one (it says the save is missing): judge the left half.
- `table`: names, items, skills and messages put into the game's own window one after another, 2x.
- `story`: pages of the gallery's side stories, 2x.
- `label`: lettering drawn into pictures, cut out of the game's screen, 2x or 3x. The caption is the picture's id. Judge the
  lettering in the middle of the tile; other things at the tile's edge are cut by the crop, not by the game.

Read each sheet whole, every tile. Where something looks wrong on a menu sheet, look at the original's half: if it shows
the same thing, it is the game's own behaviour: `ok`, with a note.

An `issue` is any of:
- Japanese still visible (other than the kept signs below);
- text overflowing a box, clipped by a frame, running off screen, or drawn over other text, a number or an icon;
- text off-centre where the original centres it;
- wrong or missing glyphs, stray pixels across letters or left over from the Japanese lettering;
- a word split mid-line, a line missing, an empty box where text belongs;
- two choices joined on one line;
- a name that differs from the glossary; a misspelt word.

A defect that repeats across lines or sheets is an `issue` on every sheet it shows on. "Looks systematic", "minor" or
"nit" is never a reason for `ok`. Name the tile and the text in the note.

Standing non-bugs, `ok`:
- a box mid-fade, a map or scene still loading, a screen shown while its text is typing out on `menu` sheets
  (the original's half shows the same);
- anything identical in the original's half of the sheet;
- the letters are spaced a little unevenly at small sizes: the engine places them on whole pixels;
- lines are broken by width, so a last line of one or two words is accepted here;
- the pink heart is the blinking "press a button" cursor; it hangs over the lower right rim of the balloon by design;
- a speaker's portrait covered by the text box, and a tile whose background is black;
- `table` sheets fill every row of a window with unrelated strings, repeat the last ones, and may pair a name with a
  picture, a number or a description that isn't its own. Only fit, spelling and glyphs count there;
- a page of a side story can end in the middle of a sentence: the original breaks its pages the same way;
- the name plate in events 238 (line 192, Rio) and 239 (line 143, Maria) names the wrong speaker in the original too;
- on a sideways battle card the name reads from top to bottom;
- enemy portraits and their lettering are mirrored by the game itself; some battle effects are drawn mirrored, tilted or
  half faded in. The game draws several copies of an effect over each other, and battle cards, damage numbers and the
  yellow count badge over effects and portraits: such overlaps are ok, wrong or cut letters inside one copy are not;
- the small black SELECT key in the tutorial pictures of the workshop is blurred in the original too;
- the name-entry screen puts two Latin letters in one cell;
- the save slot, date and money use wide digits: the game prints them so;
- Japanese that stays on purpose: the game's logo with もっと, and signs and graffiti painted into backgrounds and event
  pictures (listed in `gfx/kept.tsv`).

## Verdicts
Write your verdict file once you have read every sheet, one line per id in the chunk:
`id<TAB>ok|issue<TAB>what and where` (for an issue: which tile, which text, what is wrong).
Then return a short summary: counts, and the issues one per line.
