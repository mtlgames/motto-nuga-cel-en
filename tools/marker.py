"""Text for the QA builds of phase 5: python -X utf8 tools/marker.py marker|ruler OUT.tsv   (build.py --text OUT.tsv)

marker  every string becomes its own short id plus filler as wide as the Japanese line it stands for, so each box shows
        which string it draws and anything still Japanese is text the extractor missed
ruler   every line becomes digits (each 12 or 13 units wide: 1234567890...) well past the Japanese width, so a shot
        shows where a box ends
Tags, printf conversions, leading fullwidth blanks and line counts stay as they are. An id is the entry's id cut short: 57.72 = ev57:72, T12 = tll:12, E3932e0 = elf:3932e0,
Co1-32 = OriginCostume:1:32 (SHORT has the tables), N3 = name:3, s101.4 = story101:4."""
import json
import re
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))
import eboot_text
import text
from fit import entries, units

KEEP = re.compile(r"(#n|#[A-Z][A-Za-z]*\[[^\]]*\]|%[-+0 ]*\d*(?:\.\d+)?l?[dsufxc]|%%|\[lf\]|\[tab\]|\[cr\]|　+)")
FILLER = "the quick brown fox jumps over the lazy dog and runs away from a vexed judge "
SHORT = {"OriginArea": "Ar", "OriginArmy": "Am", "OriginChara": "Ch", "OriginCostume": "Co",
         "OriginDungeonPreset": "Du", "OriginEvent": "Ev", "OriginFacilities": "Fa", "OriginHeroRandName": "H",
         "OriginItem": "It", "OriginItemRelease": "Ir", "OriginRandName": "Rn", "OriginRoulette": "Ro",
         "OriginSkillAuto": "Sa", "OriginSkillBattle": "Sb", "OriginWeapon": "We"}


def short_id(ident):
    head, _, rest = ident.partition(":")
    if head in SHORT:
        record, offset = rest.split(":")
        return f"{SHORT[head]}{record}" + {"0": "", "8": "b"}.get(offset, f"-{offset}")
    if head.startswith("ev"):
        return f"{head[2:]}.{rest}"
    return {"elf": "E", "tll": "T", "name": "N", "sfo": "S"}.get(head, head.replace("story", "s") + ".") + rest


def fill(label, width, ruler):
    if ruler:
        width = width * 3 // 2 + 60
        label, source = "", "1234567890" * 40
    else:
        source = " " + FILLER * 8
    out = label
    for ch in source:
        if units(out + ch) > width:
            break
        out += ch
    return out.rstrip()


def mark(entry, ruler=False):
    label, parts = short_id(entry["id"]), []
    for part in KEEP.split(entry["jp"]):
        if not part or KEEP.fullmatch(part):
            parts.append(part)
        else:
            parts.append(fill(label, units(part), ruler))
            label = ""        # once per string; later pieces are filler only
    # save-file texts and names are read by code that knows no tokens: they must fit their bytes
    if entry["id"].startswith(("OriginChara:", "OriginHeroRandName:")) or (
            entry["id"].startswith("elf:") and eboot_text.firmware(int(entry["id"][4:], 16))):
        over = lambda: len(text.encode("".join(parts))) - entry["max"]
        for i in reversed(range(len(parts))):
            if over() > 0 and not KEEP.fullmatch(parts[i]):
                parts[i] = parts[i][:max(0, len(parts[i]) - over())]
    return "".join(parts)


if __name__ == "__main__":
    mode, out = sys.argv[1:]
    if mode not in ("marker", "ruler"):
        sys.exit(__doc__)
    rows = [f"{e['id']}\t{mark(e, mode == 'ruler')}\n" for e in entries() if e["id"] != "sfo:title"]
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text("".join(rows), encoding="utf-8", newline="\n")
    print(f"{len(rows)} strings in {out}")
