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

## Developer menu

Member 1 of `01_Minku_gz.uni` (battle select, world map jump, portrait check). Swapping it in for member 501 loads
it but leaves a black screen; not needed, the load hook reaches everything.
