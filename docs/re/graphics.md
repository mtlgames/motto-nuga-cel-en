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

## Redrawing

`gfx/<group>.tsv` holds one row per label (texture, box, how the Japanese is cleared, English, style); the format is in
the docstring of `tools/gfx.py`, the working rules in `docs/graphics-brief.md`. `tools/build.py` redraws from the
original at build time and puts the result into every copy, also those inside STCM2L data blocks.
`tools/gfx.py check` proves every texture of the two lists is redrawn or has a reason in `gfx/kept.tsv`;
`tools/gfx.py render GROUP` makes before/after sheets: look at them zoomed. `tools/gfx.py edges` lists every box whose
edge cuts original ink, which is a leftover stroke or art that touches the lettering. All of them were looked at
(two real faults: the range discs of `f07292deed`, 本 on `af66d144ac`); the ones that are art are in
`graphics_edges_ok.tsv`, and a new one fails the command until it is looked at and accepted. It does not see a separate
stroke that touches no box: only the sheets show that.

Survey corrections found while redrawing: `89f25ebba7` is ミューテル, `580994fa59` マリア, `5281279f7b` most likely アン.
Several sound effects are drawn mirrored (`mirror=1` in `gfx/sfx.tsv`): flipped, `df6b4ff5cf` reads ド, `7594f50290` ガ,
`85627a3056` ぱし, `1d966141ce` ズバ. `a407ca31f5` and `a9576ca743` are loose strokes of ズ, cleared: check in battle.

The first survey missed lettering inside backgrounds. A last sweep in phase 9 viewed every texture it had not listed
(5,506, clustered to look-alike families) and added five: three redrawn, two kept. A banner over a sky gradient is
cleared with `ramp:` (docstring of `tools/gfx.py`).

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
