# Fonts

Every font or glyph sheet the build reads ends up inside the released patch, so its licence must allow that. One row
per file; a font with no known licence doesn't go into a release.

| File | Source (URL, version) | Licence | Redistributable in a patch | Used for | Changes made |
|---|---|---|---|---|---|
| `fonts/latin.png`, `latin.tsv` | Roboto Condensed, `ofl/robotocondensed/RobotoCondensed[wght].ttf` of https://github.com/google/fonts, SHA-1 2a958d2469548d05a0205295107ca63deeba0a32 | OFL 1.1 (`fonts/RobotoCondensed-OFL.txt`) | yes, as rendered glyphs | all text | rendered to 1 bit by `tools/fontgen.py RobotoCondensed.ttf --size 27 --weight 600` |
| `fonts/spine.png`, `spine.tsv` | the same file | OFL 1.1 | yes, as rendered glyphs | names down the side of the battle cards | the same letters turned by 90 degrees |
