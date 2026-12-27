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

## Report
### Issues
#### Critical (meaning reversed, broken placeholder grammar, wrong speaker)
#### Important (clear mistranslation, glossary inconsistency, abbreviation, a voice flattened, joke dead)
#### Minor (style - deferred to one polish pass)
Each on one line: `id - JP gist - problem - suggested EN`.
### Assessment
Approved | Needs fixes - one sentence why.
