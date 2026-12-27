"""Read the English image back and hold it to the intended edits: python -X utf8 tools/verify.py [ISO]

- disc: every write the build logged as it made it (ISO.disc-writes: file with its padding, directory record, volume
  size) has the bytes it was given, on the dump's bytes; none overlap and no other byte differs from the dump;
- archives: the same members and leaves; a member with nothing to edit keeps its stored bytes, every leaf is the
  dump's leaf with the text and graphics edits and nothing else, the containers around them are the dump's with zeros
  in gaps and padding, and every redraw is in some leaf;
- ELF: the same for the writes in it (ISO.elf-writes, romdiff.py --writes); the member table matches the built
  archive headers and the ELF's own copies are the built members;
- text: every string of script/ is read at its own place on the built disc, tokens expanded, and counted per file;
- Japanese: a scan of the decoded text leaves, each kind of hit with its reason, and of the whole built ELF:
  a hit is inside code, a picture or the like (elf_map.py reads their extents from their own format) or stands in
  jp_known.tsv with its offset, its bytes and a reason.

The movies' pictures are movies.py check's."""
import bisect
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
import elf_map
import gfx
import iso9660
import name_entry
import pic1
import romdiff
import sfo
import stcm2l
import text
import uni

# A run of kana (829F-82F1, 8340-8396) and kanji (889F-9FFC, E040-EAA4): what jp_left.py --sjis --kanji-runs of the
# skill finds, in a hundredth of its time (tests/test_verify.py holds the two together).
RUN = re.compile(rb"(?:\x82[\x9f-\xf1]|\x83[\x40-\x96]|\x88[\x9f-\xfc]|[\x89-\x9f\xe0-\xe9][\x40-\x7e\x80-\xfc]"
                 rb"|\xea[\x40-\x7e\x80-\xa4])+")
KNOWN = Path(__file__).resolve().parent / "jp_known.tsv"
CHANGES = [re.escape(build.EBOOT), re.escape(build.SFO), re.escape(build.PIC1), r"/PSP_GAME/USRDIR/Data/\w+\.uni",
           r"/PSP_GAME/USRDIR/Data/Movie/000[2-5]\.pmf"]
UNPLAYED = {                # flow members no player sees (docs/re/text.md, text.py STORY), with why
    1: "the developer menu (battle select, map jump, portrait check)",
    599: "a sample script nothing loads, its lines filler",
    **{member: "drafts of the stories that nothing draws" for member in range(13, 19)},
}
SECTOR = 2048


# ---- the disc

def load_disc_writes(path):
    """[(offset, size, SHA-1 of the dump's bytes, SHA-1 of the new bytes, what)] as iso9660.patch() logged them."""
    lines = [line.split(None, 4) for line in path.read_text(encoding="utf-8").splitlines() if line[:1] != "#"]
    return [(int(at, 16), int(size, 16), was, new, what) for at, size, was, new, what in lines]


def check_writes(orig, new, writes):
    """The image is the dump with these writes and nothing else, each on the bytes and with the bytes it was logged
    with, none over another."""
    errors, end, last = [], 0, None

    def untouched(lo, hi):
        """Between two writes the image is the dump."""
        for at in range(lo, hi, 1 << 20):
            old, new_ = orig[at:min(at + (1 << 20), hi)], new[at:min(at + (1 << 20), hi)]
            if old != new_:
                first = next((i for i, (a, b) in enumerate(zip(old, new_)) if a != b), min(len(old), len(new_)))
                errors.append(f"{at + first:X}: differs from the dump, and nothing was written there")
                return

    for at, size, was, now, what in sorted(writes):
        if at < end:
            errors.append(f"{at:X}: {what} overlaps {last}")
        untouched(end, at)
        if at + size > end:
            end, last = at + size, what
        if iso9660.sha1(orig[at:at + size].ljust(size, b"\xff")) != was:
            errors.append(f"{at:X}: {what} was written over other bytes than the dump's")
        if iso9660.sha1(new[at:at + size]) != now:
            errors.append(f"{at:X}: {what} is not what the build wrote")
    untouched(end, len(orig))
    if len(new) != max(end, len(orig)):
        errors.append(f"the image is {len(new)} bytes, dump and writes end at {max(end, len(orig))}")
    return errors


def check_disc(orig, new, was, now, writes):
    """was, now: listings of the dump and the image; writes: load_disc_writes()."""
    if [f[0] for f in was] != [f[0] for f in now]:
        return ["the files on the disc are not the dump's"]
    errors = check_writes(orig, new, writes)
    place = {what: (at, size) for at, size, _, _, what in writes}
    expected = {"volume-size": (16 * SECTOR + 80, 8)}
    for old, (path, lba, size, record) in zip(was, now):
        if f"file {path}" not in place:
            if old != (path, lba, size, record):
                errors.append(f"{path}: moved or resized, and nothing replaces it")
            continue
        if not any(re.fullmatch(p, path) for p in CHANGES):
            errors.append(f"{path}: replaced, and it is not a file the build changes")
        sectors = -(-size // SECTOR)
        if lba == old[1]:
            sectors = max(sectors, -(-old[2] // SECTOR))      # a shorter file leaves zeros behind it
        expected[f"file {path}"], expected[f"record {path}"] = (lba * SECTOR, sectors * SECTOR), (record + 2, 16)
    if len(place) != len(writes) or place != expected:
        errors.append("the writes are not one per replaced file, its directory record and the volume size")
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
        bare = blob[:2] != b"\x1f\x8b" and blob[:3] != b"CLC" and blob[:3] != b"CL3"
        if bare:     # a member that is one file fills its sectors, so zeros follow it
            expected = [(expected[0][0], expected[0][1].ljust(len(got), b"\0"))]
        errors += [f"{name} {p}: the leaf is not the intended one" for (p, leaf), (_, want) in zip(found, expected)
                   if leaf != want]
        # what lies around the leaves, which their readers never look at: the dump's own containers rebuilt around the
        # intended leaves, then zeros to the end of the last sector
        intended = iter(expected)
        whole = containers.repack(blob, lambda _path, _leaf: next(intended)[1], (ident,))
        if got != whole.ljust(-(-len(whole) // SECTOR) * SECTOR, b"\0"):
            errors.append(f"{name} member {ident}: headers, gaps or padding are not the intended ones")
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
            if archive == "elf" and key in name_entry.REPLACED:     # this key shows another key's label
                shown = english[f"elf:{name_entry.REPLACED[key]:x}"]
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

def scan(data):
    """[(start, end)] of the runs of two or more Japanese characters."""
    return [m.span() for m in RUN.finditer(data) if m.end() - m.start() >= 4]


def known_runs():
    """{offset: (bytes, reason)} of jp_known.tsv."""
    out = {}
    for line in KNOWN.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            at, raw, shown, reason = line.split("\t")
            raw = bytes.fromhex(raw)
            if raw.decode("cp932", "replace") != shown or not reason.strip():
                raise ValueError(f"{KNOWN.name}: the text of {at} is not its bytes, or it has no reason")
            out[int(at, 16)] = raw, reason
    return out


def unexplained(elf, original, spans):
    """[(start, end)] of the runs of two or more Japanese characters, kanji alone too, that no format accounts for.
    A run counts as code, a picture or a sound only where it lies whole inside one and its bytes are the dump's own;
    the build writes the member copies (verify() compares them with the archives) and glyphs, so those may differ."""
    starts, out = [lo for lo, _, _ in spans], []
    for a, b in scan(elf):
        k = bisect.bisect_right(starts, a) - 1
        if k >= 0 and b <= spans[k][1] and (spans[k][2] in elf_map.REWRITTEN or elf[a:b] == original[a:b]):
            continue
        out.append((a, b))
    return out


def japanese_in_elf(elf, original, stubs=()):
    """(errors, runs kept for a reason): every run outside the known formats must stand in jp_known.tsv, at that
    offset with those bytes; `stubs` are the spans (start, end) of the code the build adds."""
    known, errors, met = known_runs(), [], set()
    spans = sorted(elf_map.spans(elf) + [(lo, hi, elf_map.STUB) for lo, hi in stubs])
    for a, b in unexplained(elf, original, spans):
        if a in known and known[a][0] == elf[a:b]:
            met.add(a)
        else:
            errors.append(f"Japanese in the ELF at {a:x}: {elf[a:b].decode('cp932', 'replace')}")
    errors += [f"{KNOWN.name}: {at:X} is not in the ELF any more" for at in sorted(set(known) - met)]
    return errors, len(met)


def runs_of(data):
    return [data[a:b].decode("cp932", "replace") for a, b in scan(data)]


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
    elif archive == text.FLOW and path[0] in UNPLAYED:
        why[UNPLAYED[path[0]]] += len(runs_of(leaf))
    elif leaf[4:8] == b"CO2R":
        why["the authors' labels of animations"] += len(runs_of(leaf))
    elif leaf[:4] != b"ART2":       # pixels; gfx.py has the pictures with text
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
        elf_log, disc_log = build.logs_of(iso)
        if missing := [str(log) for log in (elf_log, disc_log) if not log.is_file()]:
            return [f"no write log {', '.join(missing)}: tools/build.py leaves it beside the image"]
        errors = check_disc(orig, new, was, now, load_disc_writes(disc_log))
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
                eboot.set_layout(eboot.Image(elf), name,uni.table(data[:0xA000], 0xA000), uni.table(data[:0xA000], 0xA000))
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
        if len(elf) != len(original_elf):
            errors.append("ELF: not as long as the dump's")
        found, _ = romdiff.check(original_elf, elf, [], romdiff.load_writes(elf_log))
        errors += [f"ELF: {e}" for e in found]
        notes = [line.split()[1:] for line in elf_log.read_text(encoding="utf-8").splitlines() if line[:1] == "#"]
        table = next(int(at, 16) for what, at, *_ in notes if what == "tokens")
        stubs = [(int(note[1], 16), int(note[2], 16)) for note in notes if note[0] == "stub"]
        if new_file(build.SFO) != patch_sfo(old_file(build.SFO)):
            errors.append("PARAM.SFO is not the intended one")
        if new_file(build.PIC1) != pic1.redraw(old_file(build.PIC1)):
            errors.append("PIC1.PNG is not the intended one")
        found, read = check_strings(cat, english, Strings(leaves, elf, table, new_file(build.SFO)))
        errors += found
        found, kept = japanese_in_elf(elf, original_elf, stubs)
        errors += found
        scanned[f"in the ELF, each in {KNOWN.name}"] = kept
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
