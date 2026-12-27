"""Read the English image back and hold it to the intended edits: python -X utf8 tools/verify.py [ISO]

- disc: the same files; no byte outside the replaced files, their directory records and the volume size differs from
  the dump (romdiff.py, with those as its writes); a sector's unused tail is zero;
- archives: the same members and leaves; a member with nothing to edit keeps its stored bytes, every leaf is the
  dump's leaf with the text and graphics edits and nothing else, and every redraw is in some leaf;
- ELF: no byte differs that no writer logged (ISO.writes, romdiff.py --writes); the member table matches the built
  archive headers and the ELF's own copies are the built members;
- text: every string of script/ is read at its own place on the built disc, tokens expanded, and counted per file;
- Japanese: jp_left.py's scan of the built ELF and of the decoded text leaves, every hit with its reason.

The movies' pictures are movies.py check's."""
import mmap
import re
import struct
import sys
from collections import Counter
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))
import build
import containers
import eboot
import eboot_text
import gfx
import iso9660
import name_entry
import pic1
import romdiff
import sfo
import skill
import stcm2l
import text
import uni

sys.path.append(str(Path(skill.SKILL) / "scripts"))
import jp_left

KNOWN = Path(__file__).resolve().parent / "jp_known.tsv"
CHANGES = [re.escape(build.EBOOT), re.escape(build.SFO), re.escape(build.PIC1), r"/PSP_GAME/USRDIR/Data/\w+\.uni",
           r"/PSP_GAME/USRDIR/Data/Movie/000[2-5]\.pmf"]
UNPLAYED = {                # flow members no player sees (docs/re/text.md, text.py STORY), with why
    1: "the developer menu (battle select, map jump, portrait check)",
    599: "a sample script nothing loads, its lines filler",
    **{member: "drafts of the stories that nothing draws" for member in range(13, 19)},
}
SECTOR = 2048
# name entry's level-2 kanji key is the Latin key (name_entry.py): {its label's slot: the slot it now shows}
LABEL = name_entry.KEYS + 4 - eboot.BASE      # file offset of the first key's label; a key's record is 32 bytes
REPLACED = {LABEL + 32 * name_entry.LEVEL2: LABEL + 32 * name_entry.TO_LATIN}


# ---- the disc

def disc_writes(orig, new, was, now):
    """The only bytes of the image that may differ, as romdiff.check takes its writes. was, now: listings."""
    def both(value):
        return struct.pack("<I", value) + struct.pack(">I", value)

    def original(lo, size):
        return orig[lo:lo + size] + b"\xff" * max(0, lo + size - max(lo, len(orig)))

    volume = 16 * SECTOR + 80
    writes = [(volume, orig[volume:volume + 8], both(len(new) // SECTOR), "volume-size")]
    for (path, lba, size, record), (_, new_lba, new_size, _) in zip(was, now):
        if not any(re.fullmatch(p, path) for p in CHANGES):
            continue
        writes.append((record + 2, orig[record + 2:record + 18], both(new_lba) + both(new_size), f"record {path}"))
        room = -(-new_size // SECTOR) * SECTOR
        if new_lba == lba:
            room = max(room, -(-size // SECTOR) * SECTOR)     # a shorter file leaves zeros behind it
        data = new[new_lba * SECTOR:new_lba * SECTOR + new_size]
        writes.append((new_lba * SECTOR, original(new_lba * SECTOR, room), data.ljust(room, b"\0"), f"file {path}"))
    return writes


def check_disc(orig, new, was, now):
    if [f[0] for f in was] != [f[0] for f in now]:
        return ["the files on the disc are not the dump's"]
    errors, _ = romdiff.check(orig, new, [], disc_writes(orig, new, was, now))
    return [f"disc: {e}" for e in errors]


# ---- archives

def check_archive(name, old, new, edit):
    """(errors, {member id: stored bytes} of the built archive, [(path, leaf)] of its leaves)."""
    errors, leaves = [], []
    a, b = (uni.table(d[:0xA000], 0xA000) for d in (old, new))
    if [i for i, _ in a] != [i for i, _ in b]:
        return [f"{name}: other members"], {}, leaves
    head = bytearray(old[:0xA000])
    for k, (_, sectors) in enumerate(b):
        struct.pack_into("<H", head, 4 * k + 2, sectors)
    if bytes(head) != new[:0xA000] or len(new) != 0xA000 + SECTOR * sum(n for _, n in b):
        errors.append(f"{name}: the header or the file's length is wrong")
    before, after = uni.split(old), uni.split(new)
    for ident, blob in before.items():
        expected, touched = [], False
        for path, leaf in containers.leaves(blob, (ident,)):
            edited = edit(name, path, leaf)
            if edited is not None and edited != leaf:
                leaf, touched = edited, True
            expected.append((path, leaf))
        got = after[ident]
        if not touched:
            if got != blob:
                errors.append(f"{name} member {ident}: changed, and nothing edits it")
            leaves += expected
            continue
        try:
            found = list(containers.leaves(got, (ident,)))     # gunzip fails on anything but zeros after the stream
        except Exception as error:
            errors.append(f"{name} member {ident}: does not open ({error})")
            continue
        leaves += found
        if [p for p, _ in found] != [p for p, _ in expected]:
            errors.append(f"{name} member {ident}: other leaves")
            continue
        if blob[:2] != b"\x1f\x8b" and blob[:3] != b"CLC" and blob[:3] != b"CL3":
            # a member that is one bare file fills its sectors, so zeros follow it
            expected = [(expected[0][0], expected[0][1].ljust(len(got), b"\0"))]
        errors += [f"{name} {p}: the leaf is not the intended one" for (p, leaf), (_, want) in zip(found, expected)
                   if leaf != want]
    return errors, after, leaves


# ---- strings

def expand(raw, elf, table):
    """The string the game draws for `raw`: its tokens replaced from the ELF's table."""
    def string(match):
        number = (match[0][1] - ord("0")) * 75 + match[0][2] - ord("0")
        address = struct.unpack_from("<I", elf, table + 4 * number)[0]
        at = address - eboot.BASE
        return elf[at:elf.index(b"\0", at)]
    return re.sub(rb"\x01[0-z][0-z]", string, raw)


def cstring(data, at):
    return data[at:data.index(b"\0", at)]


class Strings:
    """Reads the string of a catalog place off the built disc."""

    def __init__(self, leaves, elf, table, sfo_data):
        self.leaves, self.elf, self.table, self.sfo = leaves, elf, table, sfo_data
        self.cache, self.after = {}, {}

    def decoded(self, archive, path):
        if (archive, path) not in self.cache:
            leaf = self.leaves[archive, path]
            which = text.kind(archive, path, leaf)
            if which in ("event", "flow"):     # every block: text.stcm_strings passes over one as short as "No"
                found = {i: ins.blocks[0].data.split(b"\0")[0]
                         for i, ins in enumerate(stcm2l.parse(leaf).instructions) if ins.blocks}
            elif which == "tll":
                found = dict(enumerate(text.tll_strings(leaf)))
            else:
                name, count, stride = text.sdl_records(leaf)
                found = {(r, o): leaf[0x100 + r * stride + o:0x100 + r * stride + o + w].split(b"\0")[0]
                         for r in range(count) for o, w in text.SDL_FIELDS[name].items()}
            self.cache[archive, path] = found
        return self.cache[archive, path]

    def paragraph(self, leaf, path, want):
        """`want` if the story holds it, as whole lines, after the paragraph read before it. The English paragraphs
        do not open as the Japanese ones do, so the extractor's reader cannot tell them apart."""
        body = b"#n" + leaf.rstrip(b"\0").replace(b"\r\n", b"#n") + b"#n"
        found = re.compile(rb"#n(?:#PAGE)?" + re.escape(want) + rb"(?=#n)").search(body, self.after.get(path, 0))
        if not found:
            return b"(not in the story, or out of order)"
        self.after[path] = found.end()
        return want

    def at(self, archive, path, key, want):
        if archive == "sfo":
            return sfo.read(self.sfo)[key][4].encode("utf-8")
        if archive == "elf":
            off = key
            if off in eboot_text.MOVED:     # the code may read it from a longer copy
                lui, addiu = (struct.unpack_from("<I", self.elf, a - eboot.BASE)[0] for a in eboot_text.MOVED[off])
                low = addiu & 0xFFFF
                off = ((lui & 0xFFFF) << 16) + (low - 0x10000 if low & 0x8000 else low) - eboot.BASE
            return expand(cstring(self.elf, off), self.elf, self.table)
        if text.kind(archive, path, self.leaves[archive, path]) == "story":
            return self.paragraph(self.leaves[archive, path], path, want)
        return expand(self.decoded(archive, path)[key], self.elf, self.table)


def check_strings(cat, english, strings):
    """(errors, {script file: places read}): every translated entry stands at every place it came from."""
    errors, read = [], Counter()
    file_of = {e["id"]: file for file, entries in cat.files.items() for e in entries}
    missing = [i for i in file_of if not english.get(i)]
    errors += [f"{i}: no English" for i in missing]
    for ident, english_text in english.items():
        for archive, path, key in cat.where[ident]:
            shown = english_text
            if archive == "elf" and key in REPLACED:     # name_entry.py gives this key another key's label
                shown = english[f"elf:{REPLACED[key]:x}"]
            want = shown.encode("utf-8") if archive == "sfo" else text.encode(shown)
            try:
                got = strings.at(archive, path, key, want)
            except Exception as error:
                got = f"unreadable ({error})".encode()
            read[file_of[ident]] += 1
            if got != want:
                errors.append(f"{ident} at {archive} {path} {key}: the disc has {got[:60]!r}")
    for file, entries in cat.files.items():
        places = sum(len(cat.where[e["id"]]) for e in entries)
        if read[file] != places:
            errors.append(f"{file}: {read[file]} places written of {places}")
    return errors, read


# ---- Japanese left

def known_ranges():
    out = list(eboot_text.SKIP)
    for line in KNOWN.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            first, last, reason = line.split("\t")
            out.append((int(first, 16), int(last, 16) + 1, reason))
    return out


def japanese_in_elf(elf, known=None):
    """[(offset, run)] with no reason: in the text ranges any run of two or more Japanese characters, kanji alone
    too; elsewhere runs of four or more that read like text (the rest is numbers and pixels that happen to decode)."""
    known = known_ranges() if known is None else known
    out = []
    for a, b in jp_left.scan(elf, jp_left.sjis_char, 0, len(elf), 2):
        run = elf[a:b].decode("cp932", "replace")
        in_text = any(lo <= a < hi for lo, hi in eboot_text.RANGES)
        if not in_text and not (len(run) >= 4 and jp_left.KANA.search(run) and jp_left.text_like(run)):
            continue
        if not any(lo <= a < hi for lo, hi, _ in known):
            out.append((a, run))
    return out


def runs_of(data):
    return [data[a:b].decode("cp932", "replace") for a, b in jp_left.scan(data, jp_left.sjis_char, 0, len(data), 2)]


def japanese_in_leaf(archive, path, leaf):
    """(runs with no reason, Counter of reasons) of a decoded leaf of a text archive."""
    left, why = [], Counter()
    if leaf[:6] == b"STCM2L":
        for ins in stcm2l.parse(leaf).instructions:
            for block in ins.blocks:
                found = runs_of(block.data.split(b"\0")[0]) if len(block.data) > 4 else []
                if not found:
                    continue
                if not ins.is_call and ins.opcode == text.COMMENT:
                    why["authors' comments, stepped over by the interpreter"] += len(found)
                elif archive == text.FLOW and path[0] in UNPLAYED:
                    why[UNPLAYED[path[0]]] += len(found)
                else:
                    left += found
    elif leaf[:4] == b"SDL " and leaf[0x20:0x40].split(b"\0")[0].decode("ascii") in text.SDL_UNSEEN:
        why["labels of a table whose numbers alone are read"] += len(runs_of(leaf))
    elif leaf[:6] == b"TLL000":
        for i, raw in enumerate(text.tll_strings(leaf)):
            found = runs_of(raw)
            if found and i in text.TLL_SKIP:
                why["source-file commas and comments in the list"] += len(found)
            else:
                left += found
    elif leaf[:4] == b"SDL " or (archive == text.TABLES and (archive, path[0]) in text.STORY):
        left += runs_of(leaf)
    return left, why


# ---- all of it

def read_files(data, listing):
    return {path: data[lba * SECTOR:lba * SECTOR + size] for path, lba, size, _ in listing}


def verify(iso):
    with open(build.ROM, "rb") as f, open(iso, "rb") as g:
        orig = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        new = mmap.mmap(g.fileno(), 0, access=mmap.ACCESS_READ)
        was, now = iso9660.listing(f), iso9660.listing(g)
        errors = check_disc(orig, new, was, now)
        if errors and errors[0].startswith("the files"):
            return errors
        old_at = {p: (lba * SECTOR, size) for p, lba, size, _ in was}
        new_at = {p: (lba * SECTOR, size) for p, lba, size, _ in now}

        def old_file(path):
            at, size = old_at[path]
            return orig[at:at + size]

        def new_file(path):
            at, size = new_at[path]
            return new[at:at + size]

        cat, english = text.catalog(), text.english()
        edit, _, patch_sfo = text.apply(english, cat, english=True)
        draw, todo, done = gfx.editor()
        edit = build.both(edit, draw)
        original_elf, elf = (eboot.decrypt(data(build.EBOOT)) for data in (old_file, new_file))
        leaves, members, scanned = {}, {}, Counter()
        for path in sorted(p for p in old_at if p.endswith(".uni")):
            name = path.rsplit("/", 1)[1]
            data = new_file(path)
            found, after, inside = check_archive(name, old_file(path), data, edit)
            errors += found
            members[int(name[:2])] = after
            try:
                eboot.set_layout(elf, name, uni.table(data[:0xA000], 0xA000), uni.table(data[:0xA000], 0xA000))
            except ValueError as error:
                errors.append(f"ELF member table: {error}")
            for leaf_path, leaf in inside:
                if name in (text.EVENT, text.FLOW, text.TABLES):
                    leaves[name, leaf_path] = leaf
                    left, why = japanese_in_leaf(name, leaf_path, leaf)
                    errors += [f"Japanese in {name} {leaf_path}: {run}" for run in left]
                    scanned.update(why)
        if unseen := sorted(set(todo) - set(done)):
            errors.append(f"redraws in no archive: {unseen}")
        for _, number, ident, at in eboot.embedded(elf):
            stored = members[number][ident]
            stream = stored[:containers.gunzip(stored)[1]]
            if elf[at:at + len(stream)] != stream:
                errors.append(f"ELF copy of archive {number} member {ident} is not the built member")
        writes = build.writes_of(iso)
        if not writes.is_file():
            errors.append(f"no write log {writes}")
            return errors
        found, _ = romdiff.check(original_elf, elf, [], romdiff.load_writes(writes))
        errors += [f"ELF: {e}" for e in found]
        table = int(re.search(r"^# tokens ([0-9A-F]+)$", writes.read_text(encoding="utf-8"), re.M)[1], 16)
        if new_file(build.SFO) != patch_sfo(old_file(build.SFO)):
            errors.append("PARAM.SFO is not the intended one")
        if new_file(build.PIC1) != pic1.redraw(old_file(build.PIC1)):
            errors.append("PIC1.PNG is not the intended one")
        found, read = check_strings(cat, english, Strings(leaves, elf, table, new_file(build.SFO)))
        errors += found
        errors += [f"Japanese in the ELF at {at:x}: {run}" for at, run in japanese_in_elf(elf)]
        for file_group, count in sorted(Counter({re.sub(r"/.*", "/*", f): 0 for f in read}).items()):
            count = sum(n for f, n in read.items() if re.sub(r"/.*", "/*", f) == file_group)
            print(f"verify: {file_group}: {count} strings read at their places")
        print(f"verify: {len(done)} textures, Japanese kept with a reason: {dict(scanned)}")
    return errors


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    wrong = verify(Path(sys.argv[1]) if len(sys.argv) > 1 else build.OUT)
    for line in wrong[:80]:
        print(line)
    print(f"verify: {len(wrong)} problems")
    sys.exit(bool(wrong))
