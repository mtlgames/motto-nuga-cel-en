"""The width gate: every string is drawn in a measured box and its English fits.
usage: python -X utf8 tools/fit.py            the gate: skill's boxes.py (each group has a row and a shot), then pixels
       python -X utf8 tools/fit.py --groups   strings, widest Japanese line and most lines of each group, against its box

docs/boxes.tsv has one row per group (boxes.py's columns): group, "px", widest line in screen pixels, shot, note. The
note starts with lines=N (most lines the box shows) and scale=F (the scale the game draws at when the string has no
#Scale tag of its own: the window's 0.7, or what a list puts in front); digits=N where a %s is a number; under=N where
the lines below the first have less room. docs/re/engine.md explains the boxes."""
import bisect
import re
import subprocess
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))
import eboot_text
import engine
import text
from skill import SKILL

ROOT = Path(__file__).resolve().parents[1]
BOXES = ROOT / "docs" / "boxes.tsv"
PIXEL = 0.75       # screen pixels per unit: windows are laid out on a screen 640 units wide
KANJI = 26         # units the pen moves per fullwidth character at scale 1
ADVANCE = engine.advances()
TAG = re.compile(r"#(n|[A-Z][A-Za-z]*)(?:\[([^\]]*)\])?")
CONVERSION = re.compile(r"%([-+0 ]*)(\d*)(?:\.\d+)?l?([dsufxc])")
ALONE = re.compile(r"(?:^|(?<=\])|(?<=#n))%s(?=#|$)")
NUMBER, WORD = "88888", "Wwwwwwwwwwww"     # a printf value at its widest: five digits, a twelve letter name

# EBOOT strings lie in the order of the source files, so a group is a run of them: (first file offset, group).
# None: not drawn by the game's own text boxes.
SYSTEM = (
    (0x371AFC, None),                # the save's title and details, for the PSP's own menu
    (0x371E34, "save_message"), (0x371E6C, "save_slot"), (0x371F28, "save_message"), (0x373470, "save_slot"),
    (0x392720, None),
    (0x3929A8, "name_key"), (0x3931BC, "name_question"), (0x3932D8, "area_value"), (0x3932F8, "name_help"),
    (0x393308, "name_help_wide"), (0x393370, "area_value"), (0x393384, "speech"), (0x3933FC, "area_menu"), (0x3934AC, "area_help"),
    (0x393604, "shop_menu"), (0x393BD8, "area_money"), (0x393EF0, "answer"),
    (0x393FE8, "dungeon_menu"), (0x3940E8, "bar"), (0x394138, "bar_answer"), (0x39415C, "bar"),
    (0x394F74, "gallery_face"), (0x3951B0, "story"), (0x39520C, "bar"),
    (0x395860, "bar_answer"), (0x395900, "bar"), (0x3965F4, "formation_help"),
    (0x3966FC, "formation_menu"), (0x396754, "formation_help"), (0x396784, "formation_answer"),
    (0x396910, "card_stat"), (0x396A98, "bar"), (0x396B38, "heal_question"), (0x396BD8, "yes_no"),
    (0x396F2C, "next_level"), (0x3971F8, "recruit_menu"), (0x397278, "yes_no"), (0x3972F4, "recruit_menu"),
    (0x397368, "bar"), (0x39739C, "item_kind"), (0x397400, "item_line"), (0x397488, "item_kind"),
    (0x3974C4, "item_line"), (0x39769C, "yes_no"), (0x397878, "craft_recipe"),
    (0x397938, "bar"), (0x3979E8, "craft_value"), (0x397AE4, "craft_result"), (0x397CE8, "bar"),
    (0x477008, "battle_choice"), (0x4772C0, "card_hp"), (0x479350, "battle_menu"), (0x4793AC, "battle_help"),
    (0x4794F4, "card_stat"), (0x479BAC, "battle_title"), (0x479E14, "battle_help"), (0x479E94, "battle_title"),
    (0x479F30, "battle_choice"), (0x479F98, "battle_title"), (0x47A0EC, "battle_choice"), (0x47A12C, "battle_help"),
    (0x47A1AC, "battle_title"), (0x47A1C8, "battle_choice"), (0x47A1EC, "battle_title"), (0x47A208, "battle_choice"),
)

# Script boxes and table columns that share a box with others. "bar" is the message bar across the screen (0x0889E2A0):
# tutorials, dungeon and area events, level-ups, the day's end. A name in two boxes counts for the smaller one.
SHARED = {
    "xmb": None, "story-wrapped": "story", "tutorial": "bar", "OriginItemRelease.0": "bar", "OriginRoulette.0": "bar",
    "OriginArea.0": "area_owner", "OriginArmy.0": "area_owner", "OriginArmy.36": "area_owner",
    "OriginEvent.0": "area_menu", "OriginDungeonPreset.0": "area_value", "OriginFacilities.0": "area_value",
    "OriginChara.0": "character", "OriginRandName.0": "character", "OriginHeroRandName.0": "hero_name",
    "OriginHeroRandName.8": "hero_name", "OriginCostume.32": "board", "OriginItem.16": "board",
    "OriginSkillAuto.16": "board", "OriginSkillBattle.16": "board",
    "OriginCostume.0": "equipment", "OriginWeapon.0": "equipment",
}


def units(s, scale=1.0):
    """What the pen moves over plain text (no tags). The engine rounds the step of each letter, and cuts a kanji's."""
    total = 0
    for ch in s:
        raw = text.encode(ch)
        step = ADVANCE.get(int.from_bytes(raw, "big"))
        total += int(step * scale + 0.5) if step is not None else int((KANJI if len(raw) == 2 else 14) * scale)
    return total


def group(entry):
    ident, box = entry["id"], entry["box"]
    if box == "system":
        return SYSTEM[bisect.bisect_right(SYSTEM, int(ident[4:], 16), key=lambda run: run[0]) - 1][1]
    if box == "dialogue":
        return "dialogue" + "_shout" * ("shout" in entry) + "_right" * (entry.get("balloon") == "right")
    if box == "tll":
        if "#Scale[1.0]" in entry["jp"]:
            return "speech"
        return "question" if int(ident[4:]) < 306 else "help"
    if box == "OriginFacilities.0" and int(ident.split(":")[1]) > 8:
        return "facility_name"       # can be built, so it stands in a list with a price; 1-8 are landmarks
    return SHARED.get(box, box)


def lines(string, scale=1.0, word=WORD):
    """Screen pixels of each piece of text drawn from one pen position: a new line, #Pos or #X starts another.
    Returns (widths, number of lines). `word` stands for a %s, but one alone between tags is a string of its own."""
    string = ALONE.sub("", string)
    string = CONVERSION.sub(lambda m: m[2].replace("0", "", 1) and "8" * int(m[2]) or
                            (word if m[3] == "s" else NUMBER), string).replace("%%", "%")
    out, count, width, at, stretch = [], 1, 0.0, 0, 1.0
    for m in [*TAG.finditer(string), None]:
        piece = string[at:m.start() if m else None]
        width += units(re.sub(r"\[(?:lf|cr|tab)\]", "", piece), scale * stretch) * PIXEL
        if m is None:
            break
        at, name, value = m.end(), m[1], m[2]
        if name == "n" or name in ("Pos", "X"):
            out.append(width)
            width, count = 0.0, count + (name == "n")
        elif name == "Scale":
            scale = float(value.rstrip("f"))
        elif name == "Width":
            stretch = float(value)
        elif name == "I":
            width += 32 * scale * PIXEL
        elif name == "Swap":
            width += units("W" * 6, scale * stretch) * PIXEL
    if string.endswith("#n"):
        count -= 1
    return out + [width], count


def boxes():
    """{group: (widest line, most lines, scale, what a %s stands for, widest line under the first)} from
    docs/boxes.tsv."""
    out = {}
    for row in BOXES.read_text(encoding="utf-8").splitlines():
        if row and not row.startswith("#"):
            name, _, width, _, note = row.split("\t")
            got = dict(re.findall(r"\b(lines|scale|digits|under)=([\d.]+)", note))
            word = "8" * int(got["digits"]) if "digits" in got else WORD
            out[name] = float(width), int(got["lines"]), float(got["scale"]), word, float(got.get("under", width))
    return out


def entries():
    for path in sorted(text.SCRIPT.rglob("*.json")):
        yield from text.load(path)


def too_big(string, box):
    """What is wrong with `string` in `box`, or None."""
    width, most, *how = box
    under = how.pop() if len(how) > 2 else width
    widths, count = lines(string, *how)
    if round(max(widths)) > width:      # boxes were read off the shots in whole pixels
        return f"{max(widths):.0f} px, the box has {width:.0f}"
    if under < width and "#n" in string:
        low = max(max(lines(row, *how)[0]) for row in string.split("#n")[1:])
        if round(low) > under:
            return f"{low:.0f} px under the first line, the box has {under:.0f} there"
    if count > most:
        return f"{count} lines, the box has {most}"
    return None


def show_groups():
    known, seen = boxes() if BOXES.is_file() else {}, {}
    for e in entries():
        if g := group(e):
            widths, count = lines(e["jp"], *known.get(g, (0, 0, 1.0))[2:4])
            row = seen.setdefault(g, [0, 0, 0, ""])
            row[0] += 1
            row[2] = max(row[2], count)
            if max(widths) > row[1]:
                row[1], row[3] = max(widths), e["id"]
    for g, (n, width, count, ident) in seen.items():
        box = known.get(g)
        verdict = "no box" if not box else "WIDER" if width > box[0] else "MORE LINES" if count > box[1] else "ok"
        print(f"{g:24} {n:5} strings  {width:4.0f} px ({ident})  {count} lines  box {box and box[:3]}  {verdict}")


def gate():
    listing = ROOT / "work" / "boxes_text.tsv"
    listing.parent.mkdir(exist_ok=True)
    known, bad, total, english, skipped = boxes(), 0, 0, 0, 0
    rows = []
    for e in entries():
        g = group(e)
        if g is None:
            skipped += 1
            continue
        total += 1
        plain = [TAG.sub(lambda m: "\\n" if m[1] == "n" else "", e[k]) for k in ("jp", "en")]
        rows.append("\t".join((e["id"], g, *plain)) + "\n")
        if e["en"]:
            english += 1
            if g in known and (why := too_big(e["en"], known[g])):
                bad += 1
                print(f"{e['id']} ({g}): {why}: {e['en']}")
    listing.write_text("".join(rows), encoding="utf-8", newline="\n")
    unused = sorted(set(known) - {r.split("\t")[1] for r in rows})
    if unused:
        print("rows of docs/boxes.tsv no string uses:", unused)
    code = subprocess.run([sys.executable, "-X", "utf8", str(Path(SKILL) / "scripts" / "boxes.py"), str(listing),
                           str(BOXES), "--root", str(ROOT)]).returncode
    print(f"{total} strings in {len(known)} boxes, {english} in English, {bad} too big "
          f"({skipped} drawn by the PSP's own menu are not counted)")
    return 1 if bad or code or unused else 0


if __name__ == "__main__":
    if sys.argv[1:] == ["--groups"]:
        show_groups()
    elif not sys.argv[1:]:
        sys.exit(gate())
    else:
        sys.exit(__doc__)
