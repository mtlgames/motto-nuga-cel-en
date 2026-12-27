"""The text engine patch, the box groups and the QA texts (tools/engine.py, fit.py, marker.py)."""
import struct
import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parents[1] / "tools"))
import build
import eboot
import eboot_text
import engine
import fit
import iso9660
import marker
import name_entry
import text

needs_dump = pytest.mark.skipif(not build.ROM.is_file(), reason="needs the dump in rom/")
# file ranges install() may write: font records, freed bitmaps, the HalfFont table, the places in the code (the text
# engine's five, then name entry's) and name entry's data
CODE = ((0x889B4E8, 2), (0x88A1B5C, 1), (0x88A285C, 1), (0x88A28D0, 7), (0x88A2A68, 2),
        (0x882D3BC, 2), (0x882D41C, 2), (0x882D548, 2), (0x882E14C, 2), (0x882E258, 2), (0x882E648, 2))
DATA = ((name_entry.PAGE_LATIN, 2 * 60), (name_entry.PAGE_KANA, name_entry.PAGE_LATIN - 4 - name_entry.PAGE_KANA),
        (engine.offset(name_entry.KEYS + 32 * name_entry.LEVEL2), 32), (name_entry.RULER, 36))


@pytest.fixture(scope="module")
def elf():
    with open(build.ROM, "rb") as f:
        lba, size = next((l, s) for p, l, s, _ in iso9660.listing(f) if p == build.EBOOT)
        f.seek(lba * 2048)
        return eboot.decrypt(f.read(size))


@needs_dump
def test_install_writes_only_where_it_may(elf):
    new, left = engine.install(elf, [b"one", b"two"])
    assert len(new) == len(elf) and left > 200_000
    pool = engine.Pool(bytearray(elf))
    allowed = [(engine.RECORDS, engine.RECORDS + 8 * engine.GLYPHS), (pool.at, pool.end),
               (engine.offset(engine.HALF_TABLE), engine.offset(engine.HALF_TABLE) + 256),
               *((engine.offset(a), engine.offset(a) + 4 * n) for a, n in CODE),
               *((a, a + n) for a, n in DATA)]
    masked_old, masked_new = bytearray(elf), bytearray(new)
    for a, b in allowed:
        assert masked_new[a:b] != masked_old[a:b]
        masked_old[a:b] = masked_new[a:b] = bytes(b - a)
    assert masked_old == masked_new


@needs_dump
def test_moved_string_is_what_the_code_points_at(elf):
    for off, (lui, addiu) in eboot_text.MOVED.items():
        new, _ = engine.install(elf, [], {off: b"longer than its slot"})
        hi, = struct.unpack_from("<H", new, engine.offset(lui))
        lo, = struct.unpack_from("<h", new, engine.offset(addiu))
        at = engine.offset((hi << 16) + lo)
        assert new[at:at + 21] == b"longer than its slot\0"
        assert new[off:off + 4] == elf[off:off + 4]


@needs_dump
def test_install_refuses_another_elf(elf):
    broken = bytearray(elf)
    broken[engine.offset(0x88A28D0)] ^= 1
    with pytest.raises(ValueError, match="expected bytes"):
        engine.install(bytes(broken))


@needs_dump
def test_japanese_that_stays_keeps_its_glyphs(elf):
    """The name-entry kana and full-width digits are drawn after the patch: their records and bitmaps must survive."""
    new, _ = engine.install(elf)
    for char in "あんア０９Ａｚ一人・。？　":
        code = int.from_bytes(char.encode("cp932"), "big")
        at = engine.RECORDS + 8 * engine.glyph_index(elf, code)
        assert new[at:at + 8] == elf[at:at + 8]
        size, off = struct.unpack_from("<HI", elf, at + 2)
        assert new[engine.BITMAPS + off:][:size] == elf[engine.BITMAPS + off:][:size]


def test_tokens_leave_conversions_outside():
    tokens = text.Tokens()
    assert tokens.fit(b"short", 7) == b"short"
    raw = tokens.fit(b"%s took a lot of damage: %3d points!", 31)
    first, second = engine.token(0), engine.token(1)
    assert raw == b"%s" + first + b"%3d" + second
    assert list(tokens.index) == [b" took a lot of damage: ", b" points!"]
    with pytest.raises(ValueError, match="even as tokens"):
        tokens.fit(b"%s and a long string", 4)


def test_letters_of_english_all_have_a_glyph():
    have = set(engine.advances())
    for char in "The quick brown fox, JUMPS! é ñ É ü ö ♥ — … ‘’ “” & @ % 0123456789":
        assert int.from_bytes(text.encode(char), "big") in have, char


def test_width_model():
    w = fit.units
    for scale, px in ((0.7, 60), (0.8, 75), (0.9, 82.5)):       # pitch of ten digits measured on ruler shots
        assert fit.lines("1234567890", scale) == ([px], 1)
    widths, count = fit.lines("#Speed[0]#Scale[0.5]Ab#nCd", 1.0)
    assert (widths, count) == ([w("Ab", 0.5) * 0.75, w("Cd", 0.5) * 0.75], 2)
    assert w("i" * 4, 0.5) == 4 * int(w("i") * 0.5 + 0.5)      # rounded letter by letter
    assert fit.lines("一二", 1.0)[0] == [2 * 26 * 0.75]
    assert fit.lines("%d", 1.0)[0] == [w("88888") * 0.75]
    assert fit.lines("%3d", 1.0)[0] == [w("888") * 0.75]
    assert fit.lines("%s#Pos[1,2]%s left", 1.0, "88")[0] == [0, w("88 left") * 0.75]      # a %s alone counts elsewhere
    assert fit.too_big("Abc", (10, 1, 1.0)) and not fit.too_big("Abc", (40, 1, 1.0))
    assert "lines" in fit.too_big("a#nb", (40, 1, 1.0))


def test_every_string_has_a_box():
    known, used = fit.boxes(), set()
    for e in fit.entries():
        if g := fit.group(e):
            assert g in known, e["id"]
            used.add(g)
        else:
            assert e["box"] == "xmb" or eboot_text.firmware(int(e["id"][4:], 16)), e["id"]
    assert used == set(known)


def test_marker_keeps_tags_and_names_its_string():
    entry = {"id": "ev57:72", "jp": "#Kn[1,4]おお怖！　そんな目で#n見ないで", "box": "dialogue"}
    got = marker.mark(entry)
    assert got.startswith("#Kn[1,4]57.72") and got.count("#n") == 1
    ruler = marker.mark(entry, ruler=True)
    assert fit.lines(ruler)[0][-1] > fit.lines(entry["jp"])[0][-1]
