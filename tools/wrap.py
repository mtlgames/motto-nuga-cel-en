"""English as a translator types it -> English as script/ stores it: codes the Japanese opens with put back, lines
broken to the box. batches.py runs every line through finish() before it checks or stores it.

    python -X utf8 tools/wrap.py ID "text"      how that entry's English comes out, with the pixels of each line

A translator writes plain sentences. `#n` in the text forces a break; what is still too wide is broken further, with
lines of about the same length, so that no line ends up with a lone word."""
import re
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))
import fit

CODE = r"#(?:n|[A-Z][A-Za-z]*(?:\[[^\]]*\])?)|\[(?:lf|cr|tab)\]"
LEAD = re.compile(rf"(?:{CODE.replace('n|', '', 1)})+")   # codes before the first letter; a line break is no lead
ROW = re.compile(r"#X\[-20\]")   # tutorials move the pen at the start of every row
FLOWS = {"dialogue", "dialogue_right", "dialogue_shout", "dialogue_shout_right", "bar", "speech", "story", "help",
         "board", "area_help", "OriginFacilities.32", "save_message", "shop_text", "formation_help"}   # groups whose text is prose: the others hold rows that must stay rows
_boxes = None


def box_of(entry):
    """(group, box) of an entry, box None when the game's own text boxes do not draw it."""
    global _boxes
    if _boxes is None:
        _boxes = fit.boxes()
    group = fit.group(entry)
    return group, _boxes.get(group)


def pixels(line, box):
    return max(fit.lines(line, *box[2:4])[0])


def flow(text, box, first=True):
    """Break one stretch of text into as few lines as fit the box, as even as they come. `first`: it opens the box,
    whose lines below can have less room."""
    words = text.split(" ")
    width = [[0] * (len(words) + 1) for _ in words]
    under = box[4] if len(box) > 4 else box[0]
    top = box[0] if first else under

    def wide(i, j):
        if not width[i][j]:
            width[i][j] = pixels(" ".join(words[i:j]), box) or 0.01
        return width[i][j]

    greedy, at = 1, 0
    for j in range(1, len(words) + 1):
        if wide(at, j) > (under if at else top) and j - 1 > at:
            greedy, at = greedy + 1, j - 1
    if greedy == 1:
        return text
    # paragraphs of a story fill their lines; only the last two are evened out by the cost of a short last line
    prose = greedy > 4
    best = {0: (0.0, None)}
    layers = [best]
    for _ in range(greedy):
        now = {}
        for i, (cost, _) in layers[-1].items():
            limit = under if i else top
            for j in range(i + 1, len(words) + 1):
                w = wide(i, j)
                if w > limit and j > i + 1:
                    break
                slack = limit - w
                if prose and j == len(words):
                    slack = max(0, limit * 0.25 - w)
                c = cost + slack * slack + (1e9 if w > limit else 0)
                if j not in now or c < now[j][0]:
                    now[j] = (c, i)
        layers.append(now)
    out, j = [], len(words)
    for layer in range(greedy, 0, -1):
        i = layers[layer][j][1]
        out.append(" ".join(words[i:j]))
        j = i
    return "#n".join(reversed(out))


def finish(entry, en):
    """The stored form of `en`. Applying it twice changes nothing."""
    jp = entry["jp"]
    if not en.strip():
        return en
    group, box = box_of(entry)
    en = en.replace("\\n", "#n")
    rows = ROW.match(jp)
    if rows:
        en = ROW.sub("", en)
    lead = LEAD.match(ROW.sub("", jp) if rows else jp)
    if lead and not re.match(CODE, en) and not all(c in en for c in re.findall(CODE, lead[0])):
        en = lead[0] + en
    if re.sub(CODE, "", jp).startswith("　") and not re.sub(CODE, "", en).startswith(" "):
        at = re.match(rf"(?:{CODE})*", en).end()   # an indented paragraph of a story, a heading moved off the edge
        en = f"{en[:at]}  {en[at:]}"
    if box and group in FLOWS:
        en = "#n".join(flow(part, box, not k) if pixels(part, box) > box[4 if k else 0] else part
                       for k, part in enumerate(en.split("#n")))
    if rows:
        en = "#n".join(rows[0] + part for part in en.split("#n"))
    return en


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    wanted = next((e for e in fit.entries() if e["id"] == sys.argv[1]), None) or sys.exit(f"no entry {sys.argv[1]}")
    done, (name, room) = finish(wanted, sys.argv[2]), box_of(wanted)
    print(done)
    for row in done.split("#n") if room else []:
        print(f"{pixels(row, room):5.0f} px of {room[0]:.0f}  {row}")
    print(f"{name}: {room and fit.too_big(done, room) or 'fits'}")
