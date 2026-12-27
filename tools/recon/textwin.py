"""Which text window each EBOOT string is drawn in, read from the code: for every place that loads a string's address
(directly, or through a pointer table) the window names the same function loads, nearest first.
usage: python -X utf8 tools/recon/textwin.py [OUT.tsv]    id, windows (nearest first), functions, string
A list, not a proof: a function can hold several windows, and a string handed to another function shows none."""
import bisect
import collections
import re
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
sys.path.append(str(Path(__file__).resolve().parent))
import eboot_text
import xref

CREATE = (0x088A443C, 0x088A46E8, 0x088A494C, 0x088A1B2C)   # window calls: open, place, colour, TextSet; name in a0
NAME = re.compile(rb"[A-Za-z_][A-Za-z0-9_%]{2,30}\0")


def loads():
    """[(address of the instruction, value)] of lui pairs and of words of data that look like pointers."""
    out, hi = [], {}
    for a in range(xref.VA0, 0x08B80000, 4):
        w = xref.word(a)
        op, rs, rt, imm = w >> 26, (w >> 21) & 31, (w >> 16) & 31, w & 0xFFFF
        if op == 15:
            hi[rt] = imm << 16
        elif rs in hi and (op in (9, 13) or op == 35):
            out.append((a, hi[rs] | imm if op == 13 else hi[rs] + imm - (0x10000 if imm & 0x8000 else 0)))
    return out


def functions():
    """Sorted start addresses: every jal target."""
    starts = set()
    for a in range(xref.VA0, 0x08B80000, 4):
        w = xref.word(a)
        if w >> 26 == 3:
            starts.add(0x08800000 | ((w & 0x3FFFFFF) << 2))
    return sorted(starts)


def text_at(addr):
    o = xref.off(addr)
    if not 0 <= o < len(xref.e) - 40:
        return None
    m = NAME.match(xref.e, o)
    return m.group()[:-1].decode() if m else None


def main():
    code, starts = loads(), functions()
    fn = lambda a: starts[max(0, bisect.bisect_right(starts, a) - 1)]
    windows = set()        # names some window call gets
    for a, v in code:
        name = text_at(v)
        if name and any(xref.word(b) >> 26 == 3 and (0x08800000 | ((xref.word(b) & 0x3FFFFFF) << 2)) in CREATE
                        for b in range(a, a + 48, 4)):
            windows.add(name)
    near = collections.defaultdict(list)       # function -> [(address, window)]
    users = collections.defaultdict(list)      # value -> [address]
    for a, v in code:
        users[v].append(a)
        if text_at(v) in windows:
            near[fn(a)].append((a, text_at(v)))
    words = collections.defaultdict(list)      # pointer value -> [address of the word], data only
    for a in range(0x08B70000, xref.VA0 + xref.FSZ - 3, 4):
        words[xref.word(a)].append(a)
    rows = []
    for off, _, raw in eboot_text.slots(xref.e):
        at = xref.va(off)
        places = list(users[at])
        for table in words[at]:       # a pointer table: whoever loads an address up to 32 entries before the word
            places += [a for back in range(0, 128, 4) for a in users[table - back]]
        found, funcs = [], []
        for p in places:
            f = fn(p)
            funcs.append(f)
            found += [w for _, w in sorted((abs(a - p) + (0 if a > p else 64), w) for a, w in near[f])]
        rows.append((f"elf:{off:x}", " ".join(dict.fromkeys(found)) or "-",
                     " ".join(dict.fromkeys(f"{f:x}" for f in funcs)) or "-", raw.decode("cp932")))
    text = "".join("\t".join(r) + "\n" for r in rows)
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(text, encoding="utf-8", newline="\n")
        print(f"{len(rows)} strings, {sum(r[1] == '-' for r in rows)} without a window, {len(windows)} windows")
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
