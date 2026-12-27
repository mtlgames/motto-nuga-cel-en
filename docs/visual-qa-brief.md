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
- `table`: names, items, skills and messages put into the game's own window one after another, 2x. A tile is a part of the
  screen, so headings at its top edge ("Minato", "Build") are cut by the crop.
- `story`: pages of the gallery's side stories, 2x.
- `label`: lettering drawn into pictures, cut out of the game's screen, 2x or 3x. The caption is the picture's id. Judge the
  lettering in the middle of the tile; other things at the tile's edge are cut by the crop, not by the game. The `small`
  sheets show signs and the notes of the design sheets again at 8x: judge there whether such lettering can be read, not on
  the other sheets, where it is too small and a frame may still be dark.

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
  picture, a number or a description that isn't its own. Only fit, spelling and glyphs count there. A row of `Wwwww` stands
  for a number or a name the game puts in: ignore it, what it covers and where it pushes the text. The rest of the window
  belongs to another screen: on `bar` sheets the two answers Normal and Hard lie under a message of up to three lines, on
  `area_help` and `area_money` sheets the list of buildings or the price "500G" lies under the text; those messages have a bar of their own
  in the game, so such overlaps are ok, and so are text that is still typing (`name`), tiles between two texts
  (`bar_answer`) and "Guard" at the window's left rim (`battle_choice`). Text cut off at the edge of the screen is not;
- the page counter of the gallery ("1/16") touches the pointed end of its tag in the original too;
- the item "Alcohole" is misspelt on purpose, as the original's アコルール is;
- a page of a side story can end in the middle of a sentence: the original breaks its pages the same way;
- the name plate in events 238 (line 192, Rio) and 239 (line 143, Maria) names the wrong speaker in the original too;
- event 213 is the developers' costume check: most of its tiles have no balloon, and event 165 line 82 has none either.
  The original draws them the same way;
- the kana, kanji and digit pages of the name entry (`name_kana`, `name_kanji`, `name_digits`) keep their Japanese keys on
  purpose; only their title and button help are English;
- event 11 line 162 says "books" as the original does there; in side story 1 "your master-san" is a cat's owner, another
  word than the title Master;
- on a sideways battle card the name reads from top to bottom;
- enemy portraits and their lettering are mirrored by the game itself; some battle effects are drawn mirrored, tilted or
  half faded in. The game draws several copies of an effect over each other, and battle cards, damage numbers and the
  yellow count badge over effects and portraits: such overlaps are ok, wrong or cut letters inside one copy are not;
- a battle effect's word grows and flies: it may run past an edge of the screen or fade into the glare for a few frames;
- the skill names of the status page are printed over the faint labels "Costume Skill", "Unique Skill" and "Special Move"
  of its background, as in the original; the stars that fly over a menu when it opens, the name entry's blue cursor
  beside "First" and the upright yellow block behind the question "Is this your name?" (`name_confirm`, it covers the middle
  of the heading and the keys) are the game's own, seen the same in the original;
- the prize wheel's round badges and pointer have room for ATK, DEF, MAG, RES, SPD only, and the pointer's word lies over the
  wheel's numbers in the original too;
- direction signs, shop fronts and maps in the backgrounds: letters of a few pixels are as small as the Japanese was. Judge
  what can be read;
- the small black SELECT key in the tutorial pictures of the workshop is blurred in the original too;
- the name-entry screen puts two Latin letters in one cell;
- the save slot, date and money use wide digits: the game prints them so;
- Japanese that stays on purpose: the game's logo with もっと, and signs and graffiti painted into backgrounds and event
  pictures (listed in `gfx/kept.tsv`).

## Verdicts
Write your verdict file once you have read every sheet, one line per id in the chunk:
`id<TAB>ok|issue<TAB>what and where` (for an issue: which tile, which text, what is wrong).
Then return a short summary: counts, and the issues one per line.
