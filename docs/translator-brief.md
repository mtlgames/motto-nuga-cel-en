# Translator brief - Motto Nuga-Cel! Nurture Garment Celebration (PSP, 2010)

You translate part of the Japanese script of Motto Nuga-Cel! into English for a fan patch. It is a comedy strategy
game about girls who fight for Tokyo's wards in costumes that give them power; cheeky, fourth-wall-breaking, warm.
Work only on the batches named in your dispatch, one at a time in the order given, each to a passing check before the
next. Do all translation yourself; do not dispatch subagents. Do not change anything in `tools/`, `script/`, `docs/`.
Read files over ~4 KB in parts (Read with offset/limit); a whole read of a big file may come back cut.

## Read first
1. `docs/style-reference.md` - character voices and approved example pairs. Match this voice; use the approved pairs.
2. `build/terms_<batch>.txt` - binding glossary rows for this batch. Then the Rulings, Style rules and "Lines that must
   match" parts of `glossary.md`.
3. `docs/synopsis.md` - who is who and the late reveals. Don't give a reveal away early.
4. `docs/notes/A.md` (events 1-24), `B.md` (25-75), `C.md` (75-205), `D.md` (205-239): the parts about your events.
   They explain jokes, puns, who is meant, and which reply belongs to which choice. Their English ideas are suggestions.

## Input: `work/tl/<batch>.tsv`
`id<TAB>speaker<TAB>box<TAB>limit<TAB>Japanese`. `ev7:103` is event 7, line 103. Lines are in story order: use neighbours
for context. `#n` is a line break in the box: translate the box as one utterance. Blank ids in the count are normal:
lines repeated elsewhere are filled in by the tool, so a gap in the numbers is a line you don't need. If a gap leaves
you without context, look in `work/tl/events_jp.txt` (`=== 0007.json`, then `id|speaker|text`).

## Output: `work/tl/<batch>.out.tsv`, written with your file-write tool (not a shell heredoc)
`id<TAB>English`, every input id once, same order. Write plain sentences: the tool breaks lines for you, evenly, so
don't put `#n` in dialogue unless a break must fall there. In lists and menus (one option per row) keep the same `#n`
rows as the Japanese.
- Codes at the start of the Japanese (`#Kn[1,4]`, `#Scale[..]`, `#Speed[..]`, `#Color[..]`): leave them out, the tool puts
  them back. A code in the MIDDLE of the text must stand in your English at the matching point (`#Kn[1,3]` changes a
  face there, `#Color[2]word#Color[0]` colours a word, `#Swap[0]` is the hero's name). Copy it exactly.
- `%s`, `%d` stay, in the same order.
- Letters allowed: ASCII without square brackets, braces, backslash, caret, backtick and vertical bar, plus ♪ ★ ☆ ♥ é ñ ü ö. Straight quotes, `...`, `--`.

## Length
A dialogue box is 232 pixels by 3 lines, about 33 letters a line; other boxes differ, the check knows them all. Write
the natural line first; if it is over, find a tighter way to say it. Don't drop meaning or abbreviate; if it can't be
done, report `LONG: id`.

## Validate
Run `python -X utf8 tools/batches.py check <batch>` from the repo root and fix every reported id until it prints OK. A
glossary report can be a false hit (リール as "reel", ルール as "rule"): use one of the allowed words, or rephrase.
Try a line with `python -X utf8 tools/batches.py fit "text" --id ev7:103`.

## Style
- Faithful: keep the information and order of ideas; adapt idiom, not meaning; add nothing, skip nothing. Adapt
  wordplay so the joke still lands (no translator notes).
- Keep the speaker audible. A line any speaker could have said is a mistake. わよ/だぜ/ですわ/だよぉ carry voice and must
  turn into English word choice and rhythm.
- One reply after a choice must fit the option the player picked; options are what the Master says or does, short.
- Nameplates come from the game: when the speaker is ルール, others may still say "Ruu-chan".
- Soldiers and strangers: no "he/she" if the Japanese doesn't tell; use "they" or rephrase.
- The script has mild fan service. Translate it at the strength it has, no stronger. Piyo's lines are always innocent.
- Source slips listed in the notes are not reproduced.
- Honorifics stay as in the Japanese (-san, -chan, -sama). Names and terms exactly as in the glossary.

## Consistency
Never edit `glossary.md`. For a recurring name or term not in it, pick a form, use it consistently, and report it.

## Report (reply with only this)
Files written and entry count; then any lines: `NEW TERM: jp -> en`, `UNSURE: id - note`, `LONG: id - note`.
