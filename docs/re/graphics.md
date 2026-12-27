# Japanese drawn as graphics (survey)

D5: redraw all of it; the `もっと NUGA-CEL!` logo stays (no official English version of the title).

Lists: one row per texture, `archive  id  Japanese  note`; `id` = first 10 hex digits of the ART2's md5.
`work/art/<archive>/<id>.png` and `index.tsv` (where each copy sits) come from
`python -X utf8 tools/recon/art_sheets.py NAME.uni`. The rows were read off contact sheets by review agents, so
readings marked uncertain, and small signs, need a zoomed look before redrawing.

| List | Covers |
|---|---|
| [graphics_ui.tsv](graphics_ui.tsv) | 201 UI, battle, menu, map and effect textures (`01_Minku`, `06_Taka`, `07_Fuzzy`, `11_Effect`, `13_memory`) |
| [graphics_cg.tsv](graphics_cg.tsv) | CG and sprite textures with lettering (`03_cg`, `08_cg_stand`) |

The first sweep did not open `CL3L` archives (`01_Minku` members). Their 12 `.ar2` images were added in phase 3
(verified: every `ART2` leaf and STCM2L data block on the disc compared against the sweep): a dungeon name list
and the Japanese game over lettering carry text.

Notes by kind:

- **Menu atlases** (`01_Minku`, repeated in `07_Fuzzy`): button labels, window headers, menu items.
- **Name lists:** wards, factions, dungeons (also as text in the SDL tables: keep one spelling in `glossary.md`).
- **Tutorial screenshots** (`03_cg`): retake them from the English build instead of lettering over them.
- **Sprite name tags** (`08_cg_stand`, `3-B マヤ` on swimsuits, about 55 sprites): small, same tag per character.
- **Design sheets and costume sheets** (`03_cg`, gallery): handwritten names and まえ/うしろ labels.
- **Placeholder portraits** 一般兵 (soldier + weapon) in `03_cg`.
- **Sound effects** (`11_Effect`): kana and single kanji (斬 水 火 脱).
- **Font:** `01_Minku cdb5f6b07a` is a half-width kana/Latin charset (**guess**: debug text).

## Outside ART2

| Item | Japanese | Plan |
|---|---|---|
| `PIC1.PNG` | the intro blurb | redraw |
| `Movie/0002.pmf` | opening: theme song credits, character name captions | re-encode the video (credits in English, D3) |
| `Movie/0003.pmf` | voiced prologue with burned-in captions (52 s) | re-encode with English captions |
| `Movie/0004.pmf`, `0005.pmf` | ending staff rolls (100 s each) | re-encode with English credits (D3) |
| EBOOT PNGs (save icons, 480x272 art) | none: logo only | keep |
| `ICON0.PNG`, `Movie/0001.pmf` | none | keep |

`10_dot` (battle sprite animations, `CO2R`) was not rendered: **guess**, no lettering. Check battles in the
marker-build tour.
