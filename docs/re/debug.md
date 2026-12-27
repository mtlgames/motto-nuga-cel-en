# Debug tool: how scenes are reached

Addresses are for the dump in `rom.sha1`. All verified by the runs `tools/debug/regen.py` repeats.

| What | Where |
|---|---|
| load(category a0, number a1, ...) | EBOOT `0x08824E08`; category 5 = member of `05_Event.uni`, 1 = member of `01_Minku_gz.uni`. A new game asks for (5, 1) |
| main loop state | `0x0958E7E0`: `0x1F4` load the flow script (member 501, "MainScript"), `0x1FE` call its `main`, `0x208` wait |
| next event | `*0x0999EF3C` + `0x16A60` category, + `0x16A64` number |
| line being drawn | copy at `0x09FFF250` |
| live screens | object names in the heap above the EBOOT (`menu_state_window`, `btl_unit`, `MkCharacterStatusWin`) |

## Flow scripts (category 1)

500 boot and title, 501 main flow, 502 world map with its main menu, 503 day end, 504/505 meet a character,
548-550 briefings, 551 dungeon (black without a map: go through the world map instead), 553 game over, 599
tutorial question. 9, 10, 11 and 111 are resources, not flows.

## Events (category 5)

239 members, one script each. 63 (and its neighbours) runs on into the staff roll and the clear-data save, which
the gallery needs. 213 is the developers' costume and expression check.

## Text editing in RAM

The engine draws a dialogue line from the loaded script, so overwriting the line's data block (NUL padded, same
size) changes the box: `tools/debug/viewer.py`. `tools/debug/textlog.py` logs every string a scene draws, with its window.

`textlog.py --poke "*999ef3c+OFFSET=VALUE"` changes the running game's data (pointer at 0x999EF3C; verified in the
game): characters are records from +0x68, with HP at +0xC4 and most HP at +0xC8 (`+12c=5` hurts the first one, which
opens the clinic's menu); the building of area N is at +0x16868 + 20 x N (`+1687c=0` empties Minato, which opens the
list of buildings); money is at +0x54; the bag is a list of item numbers from +0x12BF8 (-1 = free) with their count at
+0x13B94. An `OriginItem` record holds its mixing recipe: the two ingredients at +0x54 and +0x58; with 0 at +0x5C it
also needs story flag 100 + [+0x68] (flags are bits from +0x17A54). The manual mixing tab lists an
item only when the bag completes an open recipe with it: with 101, 75 and 98 in the bag, 101 + 75 is open and 101 + 98
still locked.

More of the same data (offsets from `*0x999EF3C`, all hex; each poke seen in the game):

| Offset | What | Used for |
|---|---|---|
| 5C, 60 | month, day; the night visit comes when the script's calendar check says so (day 6 does) | scene `visit` |
| 68 + 124 x n | characters. In a record: +4 name, +C4/+C8 HP and most, +CC/+D0 fatigue left and most, +EC experience (63 = one short of a level) | hosts `clinic`, `level_up` |
| 13B98 + 68 x n | costumes: +0 name, +20 costume number. Another number while one is made starts the prize wheel | scene `craft_wheel` |
| 16560 + 18 x n | enemy armies: +0 flags (10 = attacks now), +8 and +C target ward, +10 and +14 attacker | scene `defend` |
| 16A40 | owner of ward 24; 2 makes its battle a White Tail story battle | scene `battle_army` |
| 16A6C | ward of the running battle or dungeon, 1 to 18; its dungeon is +48 of the ward table's record (`0x08845C70`) | hosts `ward_tag`, `dungeon_place` |
| 16B20 | enemy army on the card screen, 1 to 7; 6 has no name plate and 8 up becomes 6 (`0x088631C4`) | host `army_tag` |

`0x099AA010` is the formation screen's title: 0 Explore, 1 Invade, 2 Defend, 3 Showdown.

The bar of button help is drawn by `0x088549F8` from the count at `0x099A9D54`, button numbers at `0x099A9D98` and
label numbers at `0x099A9DD8` (words, one per entry, written anew by the screen each frame; label n is row n of the ELF's
table of u, v, w, h at file offset 0x3955C8, in RAM at `0x08B99574`). Host `help_bar` puts the rows of nine labels no scene
shows in the place of "Skill Details" (row 8).

In a character's record +F0 is the special move, +F4 and +F8 the battle skills, +104 the costume's skill. Skill n plays
member n of `11_Effect` (host `g_punch`: skill 12).

A dungeon's map is a grid of 27 words a row at `*0x99A4EC8` (0 = no way), the hero stands at column `0x99A4ED0`, row
`0x99A4ED4`; a cell is 37 x 30 px of the map. The camera follows a step only: hosts `sunshine_walk` and `station_walk` write
a way, put the hero on it and take the step.

## Phase 8 runs

All of these take `--iso`; give them the same image. Order: `regen.py --log` (states and strings), then side by side
`tour.py` (events), `swap.py` (tables), `stories.py`, `pictures.py` and `pictures.py --scenes` (labels). Then
`qa_sheets.py --iso ISO`, which refuses shots older than the image, `qa_gate.py init`, `todo`, `vqa.py`, and
`check_phase8.py`. The originals beside the menu sheets: `regen.py --work work/qa/jp --iso "rom/Motto Nuga Cel.iso"`.

A savestate keeps the textures and code of the image it was made on: after a build that changes a picture, run
`regen.py` before `pictures.py`, or the redrawn labels count as not seen.

## Developer menu

Member 1 of `01_Minku_gz.uni` (battle select, world map jump, portrait check). Swapping it in for member 501 loads
it but leaves a black screen; not needed, the load hook reaches everything.
