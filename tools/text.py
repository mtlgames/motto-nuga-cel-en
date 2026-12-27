"""Every player-visible string on the disc: extract it to script/*.json and write translations back (docs/re/text.md).

    python -X utf8 tools/text.py extract     write script/ from the dump; each entry's "en" is kept
    python -X utf8 tools/text.py stats       entries and characters per script file

catalog() reads the dump and says where every string sits. apply() takes {id: text} and gives the hooks
build.replacements() writes it back with. Feeding each entry its own jp back reproduces the dump byte for byte.

Codes in jp/en: the game's own (#n, #Speed[4.0], %s); [lf], [tab], [cr] for those control bytes; in the story files
#n is also their CRLF line break."""
import json
import re
import struct
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))
import build
import containers
import eboot
import eboot_text
import engine
import fontgen
import iso9660
import name_entry
import sfo
import stcm2l
import uni

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "script"
EVENT, FLOW, TABLES = "05_Event.uni", "01_Minku_gz.uni", "02_SD.uni"

SPEAKER = 0xD1
PORTRAIT = 0xCE   # slot, OriginChara record (9999 = nobody), expression; the plate shows that record's name
LEFT_SLOT = 0xFF000000   # window slot 0: the speaker stands left, the balloon right, with the page heart in its corner
RIGHT_SLOT = 0xFF000001  # slot 2 is the bar. A line's second parameter is the balloon: 0 oval, 1 thought cloud, 2 jagged
OPCODES = {0xCD: "dialogue", SPEAKER: "name", 0xD3: "choice", 0xF9: "tutorial"}
COMMENT = 0x0C   # the interpreter steps over it: its strings are the authors' notes (docs/re/text.md)
STORY = {(TABLES, 101): 101, (TABLES, 102): 102}   # member -> story file. FLOW 13-18 are drafts nothing draws
TLL_SKIP = range(373, 379)   # commas and comments of the list's source file that its converter took for strings
NEW_PARAGRAPH = ("　", "「", "『", "（")   # what the first line of a paragraph starts with in the hard-wrapped stories
# {table: {field offset in the record: field bytes, NUL included}}; the next used column bounds each field
SDL_FIELDS = {
    "OriginArea": {0: 32}, "OriginArmy": {0: 32, 36: 32}, "OriginChara": {0: 32},
    "OriginCostume": {0: 32, 32: 64}, "OriginDungeonPreset": {0: 32}, "OriginEvent": {0: 28},
    "OriginFacilities": {0: 32, 32: 64}, "OriginHeroRandName": {0: 7, 8: 7},   # name entry has 3 cells of 2 bytes
    "OriginItem": {0: 16, 16: 64, 176: 64}, "OriginItemRelease": {0: 256}, "OriginRandName": {0: 32}, "OriginRoulette": {0: 16},
    "OriginSkillAuto": {0: 16, 16: 128, 236: 128}, "OriginSkillBattle": {0: 16, 16: 136, 236: 128},
    "OriginWeapon": {0: 32},
}
SDL_UNSEEN = ("OriginClassified",)   # chances of finds: the game reads the numbers, never the labels (docs/re/text.md)
CODES = (("\r", "[cr]"), ("\n", "[lf]"), ("\t", "[tab]"))
CONVERSION = re.compile(rb"(%[-+0 ]*\d*(?:\.\d+)?l?[dsufxc])")


def dec(raw):
    text = raw.decode("cp932")
    for byte, code in CODES:
        text = text.replace(byte, code)
    return text


def enc(text):
    for byte, code in CODES:
        text = text.replace(code, byte)
    raw = text.encode("cp932")
    if 0 in raw:
        raise ValueError(f"NUL in {text!r}")
    return raw


# ---- STCM2L scripts: the string is the first data block of a few opcodes ----

def stcm_strings(script):
    """Yield (instruction index, opcode, raw string)."""
    for i, ins in enumerate(script.instructions):
        if not ins.is_call and ins.opcode in OPCODES and ins.blocks:
            data = ins.blocks[0].data
            raw = data.split(b"\0")[0]
            if raw and len(data) > 4:   # a lone word is a number parameter
                yield i, ins.opcode, raw


def stcm_write(leaf, texts):
    script = stcm2l.parse(leaf)
    for i, raw in texts.items():
        script.instructions[i].blocks[0].set_string(raw)
    return script.build()


# ---- TLL: u32 count, u32 table offset, then NUL-terminated strings back to back ----

def tll_offsets(leaf):
    if leaf[:8] != b"TLL000\0\0":
        raise ValueError("not a TLL000 list")
    count, table = struct.unpack_from("<II", leaf, 8)
    return table, list(struct.unpack_from(f"<{count}I", leaf, table))


def tll_strings(leaf):
    return [leaf[o:leaf.index(b"\0", o)] for o in tll_offsets(leaf)[1]]


def tll_write(leaf, texts):
    table, offsets = tll_offsets(leaf)
    strings = tll_strings(leaf)
    for i, raw in texts.items():
        strings[i] = raw
    out = bytearray(leaf[:offsets[0]])
    for i, raw in enumerate(strings):
        struct.pack_into("<I", out, table + 4 * i, len(out))
        out += raw + b"\0"
    return bytes(out.ljust(len(leaf), b"\0"))


# ---- SDL tables: fixed-width fields in fixed-stride records ----

def sdl_records(leaf):
    name = leaf[0x20:0x40].split(b"\0")[0].decode("ascii")
    count = struct.unpack_from("<I", leaf, 0x60)[0]
    stride, rest = divmod(len(leaf) - 0x100, count)
    if rest:
        raise ValueError(f"{name}: {len(leaf)} bytes are not 0x100 + {count} records")
    return name, count, stride


def sdl_strings(leaf):
    """Yield (table, record, offset, field bytes, raw) for every text field holding something but ASCII."""
    name, count, stride = sdl_records(leaf)
    for r in range(count):
        for offset, width in SDL_FIELDS.get(name, {}).items():
            at = 0x100 + r * stride + offset
            raw = leaf[at:at + width].split(b"\0")[0]
            if not raw.isascii():
                yield name, r, offset, width, raw


def sdl_write(leaf, texts):
    """texts: {(record, offset): raw}."""
    name, _, stride = sdl_records(leaf)
    out = bytearray(leaf)
    for (r, offset), raw in texts.items():
        width = SDL_FIELDS[name][offset]
        if len(raw) >= width:
            raise ValueError(f"{name}:{r}:{offset}: {len(raw)} bytes, the field holds {width - 1}")
        at = 0x100 + r * stride + offset
        out[at:at + width] = raw.ljust(width, b"\0")
    return bytes(out)


# ---- story files: a whole member of CRLF text; the unit is a paragraph ----

def _story_parts(leaf):
    """(lines, [(first line, end line, #PAGE in front of the first line) of each paragraph], NUL padding)."""
    body = leaf.rstrip(b"\0")
    lines = body.split(b"\r\n")
    units, start, prefix = [], None, ""
    for i, line in enumerate(lines + [b""]):
        text = line.decode("cp932")
        page = "#PAGE" if text.startswith("#PAGE") else ""
        rest = text[len(page):]
        fixed = not rest.strip() or rest.strip().startswith("#")   # blank, #CG[n], #END, a bare #PAGE
        if start is not None and (fixed or page or text.startswith(NEW_PARAGRAPH)):
            units.append((start, i, prefix))
            start = None
        if start is None and not fixed:
            start, prefix = i, page
    return lines, units, leaf[len(body):]


def story_strings(leaf):
    lines, units, _ = _story_parts(leaf)
    out = []
    for a, b, prefix in units:
        parts = [line.decode("cp932") for line in lines[a:b]]
        parts[0] = parts[0][len(prefix):]
        if any("#n" in p or "\n" in p or "\r" in p for p in parts):
            raise ValueError(f"story line {a}: holds what stands for a line break")
        out.append("#n".join(parts))
    return out


def story_write(leaf, texts):
    """texts: {paragraph index: raw text with #n line breaks}."""
    lines, units, pad = _story_parts(leaf)
    for i in sorted(texts, reverse=True):
        a, b, prefix = units[i]
        lines[a:b] = (prefix.encode() + texts[i]).split(b"#n")
    body = b"\r\n".join(lines)
    return body + bytes(max(0, len(leaf) - len(body))) if pad else body


PAGE_ROWS = 13                         # rows of text on a page that is laid out here, under one empty row


def lay_pages(member):
    """The story with each page that English made too long broken into pages of its own, between two paragraphs.

    The game would turn such a page itself after 15 line breaks (0x0884EC90), but it does not count the one behind
    `#CG[n]`, and what draws a page (0x0884E374) does: the last row was never drawn. The rest also had no #CG, which
    every page needs for its picture, and a page filled to the brim left an empty one before its #PAGE."""
    text, end, rest = member.partition(b"#END")
    pages = [new for page in text.split(b"#PAGE") for new in _break_page(page)]
    return (b"#PAGE".join(pages) + end + rest.rstrip(b"\0")).ljust(len(member), b"\0")


def _break_page(page):
    rows = page.split(b"\r\n")
    marks = [row for row in rows if row.startswith(b"#CG[")]
    if len(rows) - 1 - len(marks) < 15 and not any(row.strip() for row in rows[15:] if row not in marks):
        return [page]
    blocks = []                        # paragraphs, each with the empty rows behind it
    for row in b"\r\n".join(b"" if row in marks else row for row in rows).strip(b"\r\n").split(b"\r\n"):
        if not blocks or row.startswith((b"  ", b'"')):
            blocks.append([])
        blocks[-1].append(row)
    count = sum(map(len, blocks))
    parts = -(-count // PAGE_ROWS)
    while True:
        pages, share = [[]], count / parts
        for block in blocks:
            full = len(pages[-1]) + len(block) > PAGE_ROWS
            if pages[-1] and (full or len(pages[-1]) + len(block) / 2 > share):
                pages.append([])
            pages[-1] += block
        if len(pages) <= parts or parts > count:
            break
        parts += 1
    mark = marks[-1] + b"\r\n" if marks else b""
    first = b"" if rows[0].strip() else b"\r\n"
    return [(b"\r\n" if n else first) + b"\r\n".join(lines).rstrip(b"\r\n") + b"\r\n" + mark
            for n, lines in enumerate(pages)]


# ---- where the strings are ----

def kind(name, path, leaf):
    if (name, path[0]) in STORY and len(path) == 1:
        return "story"
    if leaf[:6] == b"STCM2L":
        if name == EVENT:
            return "event"
        if name == FLOW and 502 <= path[0] <= 553:
            return "flow"
    if name == TABLES:
        if leaf[:6] == b"TLL000":
            return "tll"
        if leaf[:4] == b"SDL " and path[0] in (0, 1):
            return "sdl"
    return None


def sources():
    """Yield (archive, path, kind, leaf) of every leaf holding text, then the ELF and PARAM.SFO as
    ("elf"/"sfo", (), kind, bytes)."""
    wanted = {EVENT: None, FLOW: set(range(502, 554)), TABLES: {m for _, m in STORY} | {0, 1, 18}}
    with open(build.ROM, "rb") as f:
        files = {path: (lba, size) for path, lba, size, _ in iso9660.listing(f)}

        def read(path):
            lba, size = files[path]
            f.seek(lba * 2048)
            return f.read(size)

        for name, ids in wanted.items():
            for ident, blob in uni.split(read(f"/PSP_GAME/USRDIR/Data/{name}")).items():
                if ids is None or ident in ids:
                    for path, leaf in containers.leaves(blob, (ident,)):
                        if which := kind(name, path, leaf):
                            yield name, path, which, leaf
        yield "elf", (), "elf", eboot.decrypt(read(build.EBOOT))
        yield "sfo", (), "sfo", read(build.SFO)


class Catalog:
    """files: {script file: [entry]}; where: {entry id: [(archive, path, key)]}, one or more places per entry."""

    def __init__(self):
        self.files, self.where, self._seen = {}, {}, {}

    def add(self, file, ident, place, jp, group=None, **fields):
        """A new entry, or one more place for the entry already made for `group`."""
        if group is not None and (file, group) in self._seen:
            ident = self._seen[file, group]
        else:
            if group is not None:
                self._seen[file, group] = ident
            if ident in self.where:
                raise ValueError(f"two entries with id {ident}")
            self.files.setdefault(file, []).append({"id": ident, "jp": jp, "en": "", **fields})
            self.where[ident] = []
        self.where[ident].append(place)


def catalog():
    cat = Catalog()
    names = {}

    def name_entry(place, jp):
        ident = names.setdefault(jp, f"name:{len(names)}")
        cat.add("names.json", ident, place, jp, group=jp, box="name")

    sdl = {}   # (table, record, offset) -> [(path, raw, width)] over the two copies of the tables
    for name, path, which, leaf in sources():
        place = lambda key, name=name, path=path: (name, path, key)
        if which in ("event", "flow"):
            script, speakers = stcm2l.parse(leaf), {}   # speakers: {window slot: who a name or portrait last put there}
            at = 0
            for i, opcode, raw in stcm_strings(script):
                for ins in script.instructions[at:i]:
                    if ins.opcode == PORTRAIT and not ins.is_call and len(ins.params) > 1:
                        speakers[ins.params[0][0]] = ins.params[1][0] & 0xFFFFFF   # named after the loop
                at = i
                slot = script.instructions[i].params[0][0] if script.instructions[i].params else None
                if opcode == SPEAKER:
                    speakers[slot] = dec(raw)
                    name_entry(place(i), dec(raw))
                elif which == "event":
                    cat.add(f"event/{path[0]:04d}.json", f"ev{path[0]}:{i}", place(i), dec(raw), box=OPCODES[opcode],
                            **({"speaker": speakers.get(slot, "")} if opcode == 0xCD else {}),
                            **({"balloon": "right"} if opcode == 0xCD and slot == LEFT_SLOT else {}),
                            **({"shout": True} if opcode == 0xCD and slot in (LEFT_SLOT, RIGHT_SLOT)
                               and script.instructions[i].params[1][0] & 0xFFFFFF else {}))
                else:   # 599 is an unreachable sample
                    cat.add("flow.json", f"flow{path[0]}:{i}", place(i), dec(raw), box=OPCODES[opcode])
        elif which == "tll":
            for i, raw in enumerate(tll_strings(leaf)):
                if raw and i not in TLL_SKIP:
                    cat.add("tll.json", f"tll:{i}", place(i), dec(raw), group=raw, box="tll")
        elif which == "sdl":
            for table, record, offset, width, raw in sdl_strings(leaf):
                sdl.setdefault((table, record, offset), []).append((path, raw, width))
        elif which == "story":
            story = STORY[name, path[0]]
            for i, text in enumerate(story_strings(leaf)):
                cat.add(f"story/{story}.json", f"story{story}:{i}", place(i), text, box="story-wrapped")
        elif which == "elf":
            for off, size, raw in eboot_text.slots(leaf):
                room = eboot_text.MOVED_ROOM if off in eboot_text.MOVED else size - 1
                cat.add("system.json", f"elf:{off:x}", ("elf", (), off), dec(raw), box="system", max=room)
        else:
            cat.add("title.json", "sfo:title", ("sfo", (), "TITLE"), sfo.read(leaf)["TITLE"][4], box="xmb", max=127)
    for (table, record, offset), copies in sdl.items():
        for path, raw, width in copies:
            cat.add(f"sdl/{table}.json", f"{table}:{record}:{offset}", (TABLES, path, (record, offset)), dec(raw),
                    group=(offset, raw), box=f"{table}.{offset}", max=width - 1)
    people = {record: dec(copies[0][1]) for (table, record, offset), copies in sdl.items() if table == "OriginChara"}
    for entries in cat.files.values():
        for e in entries:
            if isinstance(e.get("speaker"), int):
                e["speaker"] = people.get(e["speaker"], "")
    return cat


# ---- writing back ----

WRITERS = {"event": stcm_write, "flow": stcm_write, "tll": tll_write, "sdl": sdl_write, "story": story_write}


class Tokens:
    """Strings too long for their field: the field gets 3-byte tokens the text engine expands (engine.py)."""

    def __init__(self):
        self.index = {}   # raw string -> token number

    def fit(self, raw, limit):
        """`raw` if it fits in `limit` bytes, else tokens for it. printf conversions stay outside the tokens, since
        the game formats the field before it draws it."""
        if len(raw) <= limit:
            return raw
        out = b""
        for part in CONVERSION.split(raw):
            if len(part) > 3 and not CONVERSION.fullmatch(part):
                part = engine.token(self.index.setdefault(part.replace(b"%%", b"%"), len(self.index)))
            out += part
        if len(out) > limit:
            raise ValueError(f"{len(out)} bytes even as tokens, the field holds {limit}: {raw!r}")
        return out


def encode(text):
    """English to the bytes of the patched font."""
    for code, char in fontgen.LENT.items():
        text = text.replace(char, chr(code))
    return enc(text.replace("—", "―"))


def apply(texts, cat=None, english=False):
    """(edit, patch_elf, patch_sfo) writing {entry id: text} into every place each entry came from: edit() and
    patch_sfo() return the new bytes, patch_elf() writes into an eboot.Image. `english` also installs the English text
    engine, which lets a string outgrow its field."""
    cat = cat or catalog()
    tokens, code = Tokens(), encode if english else enc
    places = {}
    for ident, text in texts.items():
        for archive, path, key in cat.where[ident]:
            places.setdefault((archive, path), {})[key] = text

    def edit(name, path, leaf):
        todo = places.get((name, path))
        if not todo:
            return None
        which = kind(name, path, leaf)
        raw = {k: code(t) for k, t in todo.items()}
        if which == "sdl" and english:
            table = sdl_records(leaf)[0]
            raw = {k: tokens.fit(r, SDL_FIELDS[table][k[1]] - 1) for k, r in raw.items()}
        new = WRITERS[which](leaf, raw)
        return lay_pages(new) if which == "story" and english else new

    def patch_elf(image):
        slots = {off: (size, raw) for off, size, raw in eboot_text.slots(image.original)}
        moved = {}
        for off, text in places.get(("elf", ()), {}).items():
            if english and off in name_entry.REPLACED:   # name_entry.install() writes this label's whole record
                continue
            size, old = slots[off]
            raw = code(text)
            if english and off in eboot_text.MOVED and size <= len(raw) <= eboot_text.MOVED_ROOM:
                moved[off] = raw
                continue
            if english and not eboot_text.firmware(off):
                raw = tokens.fit(raw, size - 1)
            if len(raw) >= size:
                raise ValueError(f"elf:{off:x}: {len(raw)} bytes, the slot holds {size - 1}: needs relocating")
            room = max(len(raw), len(old)) + 1
            image.put(off, raw.ljust(room, b"\0"), "text", old.ljust(room, b"\0"))
        if english:
            for off, (old, new) in eboot_text.PLACED.items():
                raw = tokens.fit(new, len(old))
                image.put(off, raw.ljust(len(old) + 1, b"\0"), "engine-patch", old + b"\0")
            engine.install(image, list(tokens.index), moved)

    def patch_sfo(data):
        for key, text in places.get(("sfo", ()), {}).items():
            data = sfo.set_str(data, key, text)
        return data

    return edit, patch_elf, patch_sfo


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))["entries"]


def english():
    """{id: en} of every translated entry in script/."""
    return {e["id"]: e["en"] for p in sorted(SCRIPT.rglob("*.json")) for e in load(p) if e.get("en")}


def extract(cat=None):
    """Write script/. English already there stays with its id, as long as the Japanese is still the same."""
    cat = cat or catalog()
    old = {e["id"]: e for p in SCRIPT.rglob("*.json") for e in load(p)}
    lost = [i for i, e in old.items() if e.get("en") and (i not in cat.where)]
    if lost:
        sys.exit(f"these translated ids are gone from the catalog, nothing written: {lost[:8]}")
    for file, entries in cat.files.items():
        for e in entries:
            if was := old.get(e["id"]):
                if was.get("en") and was["jp"] != e["jp"]:
                    sys.exit(f"{e['id']}: the Japanese changed under an English line, nothing written")
                e["en"] = was.get("en", "")
    for file, entries in cat.files.items():
        path = SCRIPT / file
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"entries": entries}, ensure_ascii=False, indent=1) + "\n",
                        encoding="utf-8", newline="\n")


def stats(cat):
    total = chars = 0
    groups = {}
    for file, entries in cat.files.items():
        group = re.sub(r"/.*", "/*", file)
        n, c = groups.get(group, (0, 0))
        groups[group] = n + len(entries), c + sum(len(e["jp"]) for e in entries)
    for group, (n, c) in groups.items():
        print(f"{group:20} {n:6} entries {c:7} chars")
        total, chars = total + n, chars + c
    print(f"{'total':20} {total:6} entries {chars:7} chars")


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command not in ("extract", "stats"):
        sys.exit(__doc__)
    build.check_rom.check()
    found = catalog()
    if command == "extract":
        extract(found)
    stats(found)
