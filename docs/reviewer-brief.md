# Translation reviewer brief - Motto Nuga-Cel!

You review one batch of a JP->English fan translation of a PSP comedy strategy game. Read-only: no edits, no git, no
subagents. The check tool already enforced ids, control codes, encoding, pixel width, glossary spellings and stub
lines: judge translation quality. Return the report as your final message; the controller saves it.

## Inputs (paths in your dispatch)
- Pairs file: every translated entry as `>> id | JP` / `EN` with +-2 context lines. Read ALL of it, in passes
  (offset/limit) if over ~4 KB, until you reach its last line, `## END - N entries`; state N in your report.
- `glossary.md` (rulings at the top), `docs/style-reference.md` (voices, approved pairs), `docs/synopsis.md`, and the
  events' part of `docs/notes/A.md` (1-24), `B.md` (25-75), `C.md` (75-205), `D.md` (205-239).

## Judge
- Accuracy: mistranslation, omission, addition, wrong speaker or addressee, reversed meaning. Quote the JP and say
  what it means.
- Consistency: glossary names exactly (one-letter slips); honorifics stable within a scene.
- Jokes and wordplay that lost their punch; abbreviated names or terms; phrases that read awkwardly in English.
- Voice, against each speaker's style-reference row: quirks, register and emotional intensity must come through, not be
  normalised into neutral prose.
- Reveals given away early (list in the synopsis).
- Boxes are small (about 3 lines of 33 letters): a compact rendering that keeps the meaning is right, not an omission.
  Any suggested English must be about as short as what it replaces. `#n` line breaks and `#Kn[..]` codes are placed by a
  tool: don't report them.

- Menus and tables (ids `elf:`, `Origin...:`, `name...`, `sfo:`, `ev213:`): the lines around a target are other rows, not
  a conversation. Judge that a player learns the right thing: which stat, element, row, side and target an effect names,
  up or down, how long it lasts, what a message asks. The same Japanese word has the same English in every row;
  `%d` and `%s` stand for the right thing in the English order. Names are short because their fields are: hero names
  (`OriginHeroRandName`) hold 6 letters each (D13), soldiers and characters (`OriginRandName`, `OriginChara`) 31. The
  Japanese of `OriginHeroRandName:N:0` is the family name and of `N:8` the given name, but the English has the given name
  first (D17): compare the English of `N:0` with the Japanese of `N:8`, and the other way round. Many are puns or borrowed
  from real people. A name clipped to fit is not a fault; a wrong reading is, if the right one fits in 6 letters.

## Report
### Issues
#### Critical (meaning reversed, broken placeholder grammar, wrong speaker)
#### Important (clear mistranslation, glossary inconsistency, abbreviation, a voice flattened, joke dead)
#### Minor (style - deferred to one polish pass)
Each on one line: `id - JP gist - problem - suggested EN`.
### Assessment
Approved | Needs fixes - one sentence why.
