"""Which strings some QA run has shown: turns the logs of the runs into what the skill's textcover.py reads.
usage: python -X utf8 tools/cover.py [--groups]

Writes work/qa/cover/strings.tsv (id, key) and work/qa/cover/<source>/log.txt ("TEXT key" lines), then runs textcover.py
with docs/text_unshown.tsv; exit 1 while a string is neither shown nor waived. A key is a hash of the id and its
English, so a line changed since it was shown counts as unseen. Sources:
- tour     work/qa/tour/ev/NNN/lines.tsv: the lines of the event scripts (tools/tour.py);
- scenes   work/qa/scenes/_run/NAME/text.tsv: menus and flow scripts (regen.py --log). A string counts where the game
           drew it whole, between tags, in a window its group belongs to (tools/debug/windows.tsv);
- stories  work/qa/stories/N/lines.txt: the pages of the gallery's side stories (tools/debug/stories.py);
- swap     work/qa/swap/HOST/log.txt: tables shown in the game's windows (tools/debug/swap.py).
--groups lists the strings still unseen, counted by text group."""
import ast
import collections
import functools
import re
import subprocess
import sys
import zlib
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))
import fit
import text
from skill import SKILL

ROOT = Path(__file__).resolve().parents[1]
QA = ROOT / "work" / "qa"
CONVERSION = re.compile(rb"%([-+0 ]*)(\d*)(?:\.\d+)?l?([dsufxc])")
BLANK = rb"\x81\x40"            # the fullwidth space the game puts between two strings of a list
FRONT, EDGE = rb"(?:^|(?<=\])|(?<=#n)|(?<=\x81\x40)|(?<=[\s0-9]))", rb"(?=#|$|\x81\x40|\x82[\x4f-\x58]|[\s0-9])"


@functools.cache
def entries():
    return list(fit.entries())


def key(entry):
    return zlib.crc32(f"{entry['id']}\t{entry['en']}".encode())


def pattern(string):
    """Regex (bytes) of a string as drawn: a conversion stands for what printf made of it."""
    out, at = b"", 0
    raw = text.encode(string)
    for m in CONVERSION.finditer(raw):
        out += re.escape(raw[at:m.start()].replace(b"%%", b"%"))
        out += rb"[^#]*?" if m[3] == b"s" else rb"(?:[-+ 0-9]|\x82[\x4f-\x58]|\x81[\x40\x7b\x7c])+?"
        at = m.end()
    return out + re.escape(raw[at:].replace(b"%%", b"%"))


def sample(string):
    """The string with its conversions filled in at their widest."""
    raw = CONVERSION.sub(lambda m: fit.WORD.encode() if m[3] == b"s" else b"8" * int(m[2] or 5), text.encode(string))
    return raw.replace(b"%%", b"%")


class Finder:
    """Finds the strings of some text groups inside what a window was given."""

    def __init__(self, groups, language="en"):
        self.found = collections.defaultdict(list)      # pattern -> entries (doubles in a table look the same)
        for e in entries():
            if fit.group(e) in groups and e[language].strip():
                self.found[pattern(e[language])].append(e)
        # a string that ends in a line break needs no edge after it
        self.rules = [(re.compile(FRONT + p + (b"" if p.endswith(re.escape(b"#n")) else EDGE), re.S), es)
                      for p, es in self.found.items()]

    def ids(self, raw):
        return [e for rule, es in self.rules if rule.search(raw) for e in es]


def tour_log(folder=QA / "tour" / "ev"):
    known = {e["id"]: e for e in entries()}
    for lines in sorted(folder.glob("*/lines.tsv")):
        for row in lines.read_text(encoding="utf-8").splitlines():
            number = row.split("\t")[0]
            if e := known.get(f"ev{int(lines.parent.name)}:{number}"):
                yield e


def scene_log(folder=QA / "scenes" / "_run"):
    windows = collections.defaultdict(set)
    for row in (ROOT / "tools" / "debug" / "windows.tsv").read_text(encoding="utf-8").splitlines():
        if row and row[0] != "#":
            caller, window, groups = row.split("\t")
            windows[caller, window] |= set(groups.split(","))
    finders, done, unknown = {}, {}, {}
    for log in sorted(folder.glob("*/text.tsv")):
        for row in log.read_text(encoding="utf-8").splitlines():
            _, caller, window, shown = row.split("\t", 3)
            window = re.sub(r"\d+$", "", window)
            groups = frozenset(windows.get((caller, window), ()))
            if not groups:
                if re.search("[A-Za-z]{3}", re.sub(r"#[A-Z][A-Za-z]*\[[^\]]*\]|\\\w+", "", shown)):
                    unknown[caller, window] = f"{log.parent.name} {shown[:110]}"
                continue
            raw = ast.literal_eval(shown).encode("cp932", "replace")
            if (groups, raw) not in done:
                if groups not in finders:
                    finders[groups] = Finder(groups)
                done[groups, raw] = finders[groups].ids(raw)
            yield from done[groups, raw]
    if unknown:
        print("windows without a row in tools/debug/windows.tsv:",
              *(f"{' '.join(k)}  {v}" for k, v in sorted(unknown.items())), sep="\n  ")


def story_log(folder=QA / "stories"):
    """A paragraph of a side story counts when each of its lines was drawn: a page can end inside it."""
    bare = lambda line: re.sub(r"#[A-Z][A-Za-z]*\[[^\]]*\]", "", line).strip()
    drawn = {bare(line) for p in folder.glob("*/lines.txt") for line in p.read_text(encoding="utf-8").splitlines()}
    for e in entries():
        if fit.group(e) == "story":
            lines = text.encode(e["en"]).decode("cp932").split("#n")
            if all(bare(line) in drawn for line in lines if bare(line)):
                yield e


def main():
    out = QA / "cover"
    out.mkdir(parents=True, exist_ok=True)
    listed = [e for e in entries() if fit.group(e)]
    (out / "strings.tsv").write_text("".join(f"{e['id']}\t{key(e):x}\n" for e in listed), encoding="utf-8")
    seen = set()
    for name, source in (("tour", tour_log()), ("scenes", scene_log()), ("stories", story_log())):
        keys = {key(e) for e in source}
        seen |= keys
        (out / name).mkdir(exist_ok=True)
        (out / name / "log.txt").write_text("".join(f"TEXT {k:x}\n" for k in sorted(keys)), encoding="utf-8")
    (out / "swap").mkdir(exist_ok=True)
    swapped = "".join(p.read_text(encoding="utf-8") for p in sorted((QA / "swap").glob("*/log.txt")))
    (out / "swap" / "log.txt").write_text(swapped, encoding="utf-8")
    seen |= {int(row.split()[1], 16) for row in swapped.splitlines()}
    if "--groups" in sys.argv:
        total = collections.Counter(fit.group(e) for e in listed)
        left = collections.defaultdict(list)
        for e in listed:
            if key(e) not in seen:
                left[fit.group(e)].append(e["id"])
        for g, ids in sorted(left.items(), key=lambda row: -len(row[1])):
            print(f"{g:22} {len(ids):5} of {total[g]:5}  {' '.join(ids[:6])}")
        return 0
    return subprocess.run([sys.executable, "-X", "utf8", str(Path(SKILL) / "scripts" / "textcover.py"), str(out),
                           str(out / "strings.tsv"), "--waive", str(ROOT / "docs" / "text_unshown.tsv")],
                          stdin=subprocess.DEVNULL).returncode


if __name__ == "__main__":
    sys.exit(main())
