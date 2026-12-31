# Motto Nuga-Cel! Nurture Garment Celebration: English translation v{VERSION}

Unofficial English fan translation of **Motto Nuga-Cel!** (PSP, Idea Factory, 2010, ULJM05654). This is a patch for
your own dump of the Japanese game. No pre-patched images are offered; please don't share patched ones.

## What you need

The Japanese disc image as an ISO:

```
{BASE}
MD5 fd0882b9599fc0f4bd1952c726fe26bf
```

Any other dump makes the patch fail. Check yours first (Windows: `certutil -hashfile "your.iso" SHA1`).

## Apply the patch

Apply `Motto_Nuga-Cel_EN_v{VERSION}.xdelta` to the original ISO with an xdelta patcher, for example
[Delta Patcher](https://github.com/marco-calautti/DeltaPatcher/releases), or with
[xdelta3](https://github.com/jmacd/xdelta-gpl/releases) on the command line:

```
xdelta3 -d -B 467271680 -s "Motto Nuga Cel.iso" Motto_Nuga-Cel_EN_v{VERSION}.xdelta "Motto Nuga Cel (English).iso"
```

The result should be:

```
{PATCHED}
```

If you already patched with v1.0 and your ISO has this SHA-1, you don't need to patch again.

## Play

- Tested in **PPSSPP** only. The game's executable is re-signed; it has not been tried on a PSP or Vita.
- Start from a cold boot. Don't load emulator savestates made with the Japanese game or an earlier build: they hold the
  old text and pictures. In-game saves made with the Japanese game are untested.

## What is translated

| Part | Status |
|---|---|
| Story, events, side stories, gallery stories | Translated |
| Menus, items, skills, system messages | Translated |
| Title screen, menu graphics, signs, sound effects, design sheets | Translated; the logo stays as it is |
| Opening, prologue and staff roll movies | English captions |
| Name entry | Latin letters first; the kana pages are still there |
| Voices and songs | Japanese audio |

## Known issues

- The name tags on the swimsuit sprites (a few pixels, part of the drawing) and some tiny signs and scribbled notes
  stay Japanese.
- Staff names in the credits are readings of the kanji, not checked against an official source (the well-known voice
  actors and companies are).

## Credits

Translation and hacking by minhnhattonthat, with extensive AI assistance (Claude by Anthropic; reviews by OpenAI
Codex). Corrections are welcome: https://github.com/mtlgames/motto-nuga-cel-en/issues

Fonts include Roboto Condensed, M PLUS Rounded 1c, Bangers and Patrick Hand under the SIL Open Font License 1.1.
Motto Nuga-Cel! is (c) 2010 IDEA FACTORY / Saki Hasemi / KEI. This project is not affiliated with them.
