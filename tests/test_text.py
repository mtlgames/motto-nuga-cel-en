"""Extraction: every string's own Japanese written back gives the dump's bytes, a changed string is read back from
where it was written, and no Japanese is left anywhere the catalog does not reach. Skips without the dump."""
import collections
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import build
import containers
import eboot
import eboot_text
import iso9660
import sfo
import stcm2l
import text
import uni

pytestmark = pytest.mark.skipif(not build.ROM.is_file(), reason="needs the dump in rom/")
# kana that stays: (archive, members, why)
NOT_TEXT = (
    ("01_Minku_gz.uni", {1, 9}, "developer menus"),
    ("01_Minku_gz.uni", set(range(502, 554)), "debug labels of the flow scripts, texture data in a header"),
    ("01_Minku_gz.uni", set(range(13, 19)), "story drafts: the only story viewer takes 02_SD 101 and 102"),
    ("01_Minku_gz.uni", {599},"sample script nothing loads (guess)"),
    ("01_Minku_gz.uni", {10, 11}, "texture data in a script header"),
    ("01_Minku_gz.uni", {100}, "animation labels"),
    ("04_Model_gz.uni", None, "model data in script headers"),
    ("06_Taka_gz.uni", None, "animation labels"),
    ("10_dot_gz.uni", None, "animation labels of the battle sprites"),
    ("11_Effect_gz.uni", None, "texture names and effect labels"),
)
KANA = re.compile(rb"(?:\x82[\x9f-\xf1]|\x83[\x40-\x96]){2,}")


@pytest.fixture(scope="module")
def catalog():
    return text.catalog()


@pytest.fixture(scope="module")
def disc():
    """read(path) over the dump."""
    with open(build.ROM, "rb") as f:
        files = {path: (lba, size) for path, lba, size, _ in iso9660.listing(f)}

        def read(path):
            lba, size = files[path]
            f.seek(lba * 2048)
            return f.read(size)

        read.paths = list(files)
        yield read


def test_every_string_written_back_as_japanese_is_the_dump(catalog, disc):
    edit, patch_elf, patch_sfo = text.apply({e["id"]: e["jp"] for es in catalog.files.values() for e in es}, catalog)
    written = set()

    def seen(name, path, leaf):
        new = edit(name, path, leaf)
        if new is not None:
            written.add((name, path))
        return new

    out, _ = build.replacements(seen, patch_elf, patch_sfo)
    wanted = {(a, p) for places in catalog.where.values() for a, p, _ in places if a not in ("elf", "sfo")}
    assert written == wanted   # a writer that was never reached would pass the byte check below
    for path, data in out.items():
        assert data == disc(path), path


def test_script_matches_the_dump(catalog):
    """script/ is what extract writes, English aside."""
    for file, entries in catalog.files.items():
        stored = text.load(text.SCRIPT / file)
        assert [{**e, "en": ""} for e in stored] == entries, file
    assert {p.relative_to(text.SCRIPT).as_posix() for p in text.SCRIPT.rglob("*.json")} == set(catalog.files)


def test_longer_strings_are_read_back(catalog, disc):
    """One entry of each writer, grown where its format allows, lands where the catalog says."""
    pick = ["ev1:78", "story102:2", "tll:1", "OriginCostume:1:0", "name:2", "elf:372408", "sfo:title"]
    new = {i: "Longer than before #n and marked" for i in pick}
    new["story102:2"] = "　" + new["story102:2"]   # a paragraph's first line, so re-reading cuts it where it was
    new.update({"name:2": "Maya-marked", "OriginCostume:1:0": "Blazer", "elf:372408": "Save?", "sfo:title": "NUGA"})
    edit, patch_elf, patch_sfo = text.apply(new, catalog)
    archives = {name for i in pick for name, _, _ in catalog.where[i] if name.endswith(".uni")}
    for name in archives:
        for ident, blob in uni.split(disc(f"/PSP_GAME/USRDIR/Data/{name}")).items():
            if not any(a == name and p[0] == ident for i in pick for a, p, _ in catalog.where[i]):
                continue
            rebuilt = containers.repack(blob, lambda p, leaf: edit(name, p, leaf), (ident,))
            for path, leaf in containers.leaves(rebuilt, (ident,)):
                for i in pick:
                    for a, p, key in catalog.where[i]:
                        if (a, p) != (name, path):
                            continue
                        which = text.kind(name, path, leaf)
                        if which in ("event", "flow"):
                            got = stcm2l.parse(leaf).instructions[key].blocks[0].data.split(b"\0")[0].decode("cp932")
                        elif which == "tll":
                            got = text.tll_strings(leaf)[key].decode("cp932")
                        elif which == "sdl":
                            got = next(raw for _, r, o, _, raw in _all_fields(leaf) if (r, o) == key).decode("cp932")
                        else:
                            got = text.story_strings(leaf)[key]
                        assert got == new[i], (i, path)
    image = eboot.Image(eboot.decrypt(disc(build.EBOOT)))
    patch_elf(image)
    assert image.data[0x372408:0x372408 + 8] == b"Save?\0\0\0"
    assert sfo.read(patch_sfo(disc(build.SFO)))["TITLE"][4] == "NUGA"
    with pytest.raises(ValueError, match="needs relocating"):
        text.apply({"elf:372408": "x" * 40}, catalog)[1](eboot.Image(image.original))


def _all_fields(leaf):
    """sdl_strings, ASCII fields included."""
    name, count, stride = text.sdl_records(leaf)
    for r in range(count):
        for offset, width in text.SDL_FIELDS[name].items():
            at = 0x100 + r * stride + offset
            yield name, r, offset, width, leaf[at:at + width].split(b"\0")[0]


def test_no_japanese_is_left_outside_the_catalog(catalog, disc):
    """Every extracted string replaced by "@", then every script, table and container on the disc scanned."""
    edit, _, _ = text.apply({i: "@" for i in catalog.where}, catalog)
    left = collections.defaultdict(list)
    for disc_path in disc.paths:
        if not disc_path.endswith(".uni"):
            continue
        name = disc_path.rsplit("/", 1)[1]
        for ident, blob in uni.split(disc(disc_path)).items():
            if any(a == name and (ids is None or ident in ids) for a, ids, _ in NOT_TEXT) and not any(
                    a == name and p[0] == ident for places in catalog.where.values() for a, p, _ in places):
                continue
            for path, leaf in containers.leaves(blob, (ident,)):
                if leaf[:4] == b"ART2" or leaf[:4] == b"SDL " and text.sdl_records(leaf)[0] in text.SDL_UNSEEN:
                    continue
                new = edit(name, path, leaf)
                leaf = leaf if new is None else new
                if leaf[:6] == b"STCM2L":
                    script = stcm2l.parse(leaf)
                    parts = [script.head] + [
                        b.data for ins in script.instructions for b in ins.blocks
                        if b.data[:4] != b"ART2" and (ins.is_call or ins.opcode != text.COMMENT)]
                else:
                    parts = [leaf]
                if any(a == name and (ids is None or ident in ids) for a, ids, _ in NOT_TEXT):
                    continue
                left[name, ident] += [m.group().decode("cp932", "replace") for d in parts for m in KANA.finditer(d)]
    assert {k: v[:5] for k, v in left.items() if v} == {}


def test_event_strings_of_every_opcode_are_in_the_catalog(catalog, disc):
    """A Japanese string block under an opcode the extractor does not know would be left behind."""
    unknown = collections.Counter()
    for ident, blob in uni.split(disc("/PSP_GAME/USRDIR/Data/05_Event.uni")).items():
        for path, leaf in containers.leaves(blob, (ident,)):
            for ins in stcm2l.parse(leaf).instructions:
                for k, block in enumerate(ins.blocks):
                    raw = block.data.split(b"\0")[0]
                    if not raw or raw.isascii() or block.data[-1]:
                        continue
                    if k or ins.is_call or ins.opcode not in (*text.OPCODES, text.COMMENT):
                        unknown[ins.opcode, k] += 1
    assert not unknown


def test_eboot_holds_no_other_japanese(disc):
    elf = bytearray(eboot.decrypt(disc(build.EBOOT)))
    for off, _, raw in eboot_text.slots(bytes(elf)):
        elf[off:off + len(raw)] = bytes(len(raw))
    for start, end, _ in eboot_text.SKIP:
        elf[start:end] = bytes(end - start)
    assert [hex(m.start()) for m in re.finditer(rb"(?:\x82[\x9f-\xf1]){3,}|(?:\x83[\x40-\x96]){3,}", elf)] == []


def test_codes_roundtrip():
    raw = "a\nb\tc\r#nあ".encode("cp932")
    assert text.dec(raw) == "a[lf]b[tab]c[cr]#nあ"
    assert text.enc(text.dec(raw)) == raw
    pages = "題\r\n\r\n#PAGE「一」\r\n二\r\n#END\r\n".encode("cp932").ljust(64, b"\0")
    assert text.story_strings(pages) == ["題", "「一」#n二"]
    assert text.story_write(pages, {i: s.encode("cp932") for i, s in enumerate(text.story_strings(pages))}) == pages


def test_a_long_story_page_is_broken_between_paragraphs():
    long = b"".join(b"  paragraph %d\r\nits second row\r\n" % n for n in range(8))
    story = b"\r\n" + long + b"#CG[3]\r\n#PAGE\r\n  next\r\n#CG[4]\r\n#END\r\n"
    pages = text.lay_pages(story + bytes(8)).rstrip(b"\0").split(b"#PAGE")
    assert len(pages) == 3 and pages[2] == b"\r\n  next\r\n#CG[4]\r\n#END\r\n"
    assert all(page.startswith(b"\r\n  paragraph") and page.endswith(b"\r\n#CG[3]\r\n") for page in pages[:2])
    assert b"".join(page[2:-8] for page in pages[:2]) == long
    short = b"title\r\n#CG[3]\r\n" + b"  line\r\n" * 13 + b"#PAGE\r\n  next\r\n#CG[3]\r\n#END\r\n"
    assert text.lay_pages(short) == short


def test_every_story_page_is_drawn_whole():
    """Fifteen rows are drawn, the page turns by #PAGE alone, and each page names its picture and opens with an empty row."""
    wanted = {e["id"]: e["en"] for path in (text.ROOT / "script/story").glob("*.json")
              for e in json.loads(path.read_text(encoding="utf-8"))["entries"]}
    for name, path, which, leaf in text.sources():
        if which != "story":
            continue
        texts = {i: text.encode(wanted[f"story{path[0]}:{i}"]) for i in range(len(text.story_strings(leaf)))}
        body = text.lay_pages(text.story_write(leaf, texts)).split(b"#END")[0]
        for n, page in enumerate(body.split(b"#PAGE")):
            rows = page.split(b"\r\n")
            text_rows = [r for r, row in enumerate(rows) if row.strip() and not row.startswith(b"#CG[")]
            assert page.count(b"#CG[") == 1 and text_rows and text_rows[-1] < 15, (path, n)
            assert len(rows) - 2 < 15 and (n == 0 or page.startswith(b"\r\n")), (path, n)
