# Motto Nuga-Cel! Nurture Garment Celebration: English translation

Unofficial English fan translation of **Motto Nuga-Cel! Nurture Garment Celebration** (PSP, Idea Factory, 2010,
ULJM05654): the source text and tools that build the patch.

**Just want to play?** Get the patch from [Releases](../../releases) and apply the `.xdelta` to your own Japanese
disc image with an xdelta patcher such as [Delta Patcher](https://github.com/marco-calautti/DeltaPatcher/releases).
Start from a cold boot in PPSSPP. Savestates made with a different build can bring back old text and graphics.

Use a dump of the Japanese PSP disc ULJM05654 (`Motto Nuga Cel.iso`, 467,271,680 bytes).

| Check | Original ISO |
|---|---|
| CRC32 | `9BD544F2` |
| MD5 | `fd0882b9599fc0f4bd1952c726fe26bf` |
| SHA-1 | `2738ad10d26639ecb631b3c750788bec58500083` |

**Found a bug?** [Report it](../../issues/new/choose): untranslated text, typos, overflow, crashes. Attaching a savestate
helps most.

| ![Title screen](docs/screenshots/01-title.png) | ![Dialogue](docs/screenshots/02-dialogue.png) |
|---|---|
| ![Battle](docs/screenshots/03-battle.png) | ![Shop](docs/screenshots/04-shop.png) |

## Translation status

| Part | Status |
|---|---|
| Story, events, side stories, gallery stories | Translated |
| Menus, items, skills, system messages | Translated |
| Title screen, menu graphics, signs, sound effects, design sheets | Translated; the logo stays as it is |
| Opening, prologue and staff roll movies | English captions |
| Name entry | Latin letters first; the kana pages are still there |
| Voices and songs | Japanese audio |

Known issues: the name tags on the swimsuit sprites and some tiny signs and notes stay Japanese; staff names in the
credits are unchecked readings. The patch has been tested in PPSSPP only: the re-signed executable has not been tried
on a PSP or Vita. See [Issues](../../issues).

## What's here

| Path | What it is |
|---|---|
| `script/` | Every text block: original Japanese and English. Translation fixes go here. |
| `gfx/`, `movies/` | English for the text drawn in pictures and movies. |
| `glossary.md` | Binding names, terms and style rules. |
| `tools/` | Python build chain: extract, insert, lint, QA, release. |
| `tests/` | pytest suite (ROM-dependent tests skip when the ROM is absent). |
| `docs/re/` | Reverse-engineering notes. |
| `docs/decisions.md`, `docs/status.md`, `docs/status.json` | Rulings with their reasons; current progress and open bugs; each phase's check and whether it passed. |
| `docs/fonts.md` | Fonts used and their licences. |
| `AGENTS.md` | Instructions for coding agents (`CLAUDE.md` points to it). |
| `.codex/agents/`, `.opencode/agents/` | Subagent types (translator, reviewer, visual QA, playtester, graphics) for Codex and opencode; Claude Code gets them from the plugin. |

## Build your own patched ISO

Needs Python 3.12+, [FFmpeg](https://ffmpeg.org/download.html) with libx264 as `ffmpeg` on your PATH, and your own
dump of the Japanese game.

```sh
git clone https://github.com/mtlgames/motto-nuga-cel-en
cd motto-nuga-cel-en
# copy your dump to: rom/Motto Nuga Cel.iso
#   (467,271,680 bytes, SHA-1 2738ad10d26639ecb631b3c750788bec58500083; the build refuses any other dump, see rom.sha1)
pip install -r requirements.txt
python -X utf8 tools/build.py                          # -> build/nugacel_en.iso
python -X utf8 tools/check.py                          # tests, text lint, then the built ISO read back
```

## Support

If you enjoy this translation, you can support my work on Ko-fi:

[![Support me on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/minhnhattonthat)

## Licence

Tools and English translation: MIT. The original Japanese text in `script/` is Idea Factory's and is included only so
the translation can be checked against it. Motto Nuga-Cel! is (c) 2010 IDEA FACTORY / Saki Hasemi / KEI; this project is
not affiliated with them. Do not share patched ISOs.

The translation was made with extensive AI assistance (Claude by Anthropic). Corrections are very welcome.
