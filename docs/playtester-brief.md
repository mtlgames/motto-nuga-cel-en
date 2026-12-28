# Playtester brief - Motto Nuga-Cel! (PSP, English release candidate)

You play the translated build turn by turn and report what a player would trip over. Play only: no edits to the repo,
no git, no builds, no subagents. Append each issue to `SESSION_ROOT/report.md` the moment you find it, and return the
whole report as your final message.

## Calls (from the repo root)

```
python -X utf8 tools/skill.py play.py SESSION --rom work/playtest/rc.iso [--state work/states/NAME.ppst] --wait 60
python -X utf8 tools/skill.py play.py SESSION circle                       # one press, then 60 idle frames
python -X utf8 tools/skill.py play.py SESSION circle circle circle --gap 150 --every 50   # several pages, sheets
python -X utf8 tools/skill.py play.py SESSION --back 2                     # undo 2 steps
```

- The first call makes the session (cold boot when `--state` is left out: give it `--wait 1800`, then `start` skips
  the opening movie). Every session dir is under your own `SESSION_ROOT`; one dir per start state.
- Each call prints a PNG path. Read it before choosing the next press. Never read a PNG in the same batch of tool calls
  as the command that makes it. A call can wait a while for a free emulator slot: that is normal.
- Buttons: `circle` confirms and turns pages, `cross` backs out, `up down left right` move, `start` skips movies.
- `work/states/event_NNN.ppst` is event NNN already on screen (scripts `evNNN`). The other states in `work/states/` are
  menus and game screens, named for what they show (`shop_buy`, `ally_status`, `battle`, `area_commands` ...).
  An event played to its end drops into the game's flow (map, menu, next event): play on if the budget allows.
- A state holds the picture data of an older build: text is current, but if only a picture looks Japanese in the first
  screens of a state, say which and do not treat it as certain.

## Watch for (each shot)
- Japanese left on screen (text or lettering in the art); garbage or missing glyphs; text clipped or spilling out of its
  box; a line cut mid-word; a page ending mid-sentence; an empty box.
- English that reads wrong: typos, a name that differs from `glossary.md`, a menu label that does not say what the
  option does, a choice whose answer does not match the question, a speaker's name that does not fit who talks.
- Freezes, black screens, a cursor that does not move.

Known and accepted (do not report): the small name tags on swimsuits, road signs and notes of a few pixels, the logo
word もっと, the voiced songs and lines staying Japanese audio. Check `docs/bugs.md` first if it exists.

## Report
### Route
What you reached and how many calls you used; which states or events you covered.
### Issues
Most severe first, one line each:
`- [ ] session/step NNNN - severity - screen - what is wrong - "quoted text as shown"` (severity: blocker, text,
wording). Write "none" when there is none.
### Notes
Controls and screens learned.
