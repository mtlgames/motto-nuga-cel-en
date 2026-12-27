"""The text engine patch, the box groups and the QA texts (tools/engine.py, fit.py, marker.py)."""
import struct
import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parents[1] / "tools"))
import build
import eboot
import eboot_text
import elf_map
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
        (0x882D3BC, 2), (0x882D41C, 2), (0x882D548, 2), (0x882E14C, 2), (0x882E258, 2), (0x882E648, 2),
        (0x883D9E4, 2), (0x883D9F0, 2))
DATA = ((name_entry.ACE, 36),(name_entry.PAGE_LATIN, 2 * 60), (name_entry.PAGE_KANA, name_entry.PAGE_LATIN - 4 - name_entry.PAGE_KANA),
        (engine.offset(name_entry.KEYS + 32 * name_entry.LEVEL2), 32), (name_entry.RULER, 36), (name_entry.FORMAL, 28))


@pytest.fixture(scope="module")
def elf():
    with open(build.ROM, "rb") as f:
        lba, size = next((l, s) for p, l, s, _ in iso9660.listing(f) if p == build.EBOOT)
        f.seek(lba * 2048)
        return eboot.decrypt(f.read(size))


def install(elf, strings=(), moved=None):
    """(the patched ELF, its eboot.Image, pool bytes left)"""
    image = eboot.Image(elf)
    left = engine.install(image, strings, moved)
    return bytes(image.data), image, left


@needs_dump
def test_install_writes_only_where_it_may(elf):
    new, image, left = install(elf, [b"one", b"two"])
    assert len(new) == len(elf) and left > 200_000
    pool = engine.Pool(elf)
    allowed = [(engine.RECORDS, engine.RECORDS + 8 * engine.GLYPHS), (pool.start, pool.end),
               (engine.offset(engine.HALF_TABLE), engine.offset(engine.HALF_TABLE) + 256),
               *((engine.offset(a), engine.offset(a) + 4 * n) for a, n in CODE),
               *((a, a + n) for a, n in DATA)]
    spans = sorted((at, at + len(raw)) for at, _, raw, _ in image.writes)
    assert all(any(a <= lo and hi <= b for a, b in allowed) for lo, hi in spans)
    assert all(hi <= lo for (_, hi), (lo, _) in zip(spans, spans[1:]))      # no write over another
    masked_old, masked_new = bytearray(elf), bytearray(new)
    for a, b in allowed:
        assert masked_new[a:b] != masked_old[a:b]
        masked_old[a:b] = masked_new[a:b] = bytes(b - a)
    assert masked_old == masked_new


@needs_dump
def test_moved_string_is_what_the_code_points_at(elf):
    for off, (lui, addiu) in eboot_text.MOVED.items():
        new, _, _ = install(elf, [], {off: b"longer than its slot"})
        hi, = struct.unpack_from("<H", new, engine.offset(lui))
        lo, = struct.unpack_from("<h", new, engine.offset(addiu))
        at = engine.offset((hi << 16) + lo)
        assert new[at:at + 21] == b"longer than its slot\0"
        assert new[off:off + 4] == elf[off:off + 4]


def words(elf, lo, hi):
    return list(enumerate(struct.unpack_from(f"<{(hi - lo) // 4}I", elf, lo)))


def jumps(elf, lo, hi):
    """[(address, target)] of the branches and jumps in the code at file offsets lo-hi: j, jal, b*, bc1*, bv*."""
    out = []
    for i, word in words(elf, lo, hi):
        address, top = lo + 4 * i + engine.BASE, word >> 26
        if top in (2, 3):
            out.append((address, address + 4 & 0xF0000000 | (word & 0x3FFFFFF) << 2))
        elif top in (1, 4, 5, 6, 7, 20, 21, 22, 23) or top in (17, 18) and word >> 21 & 31 == 8:
            step = word & 0xFFFF
            out.append((address, address + 4 + 4 * (step - 0x10000 if step & 0x8000 else step)))
    return out


def readers(elf, lo, hi, first, last):
    """Places that hold an address in first..last: words anywhere, and a lui whose register gets the low half within
    the next 32 instructions (addiu, ori, or a load or store through it)."""
    out = [4 * i for i, word in words(elf, 0, len(elf) & ~3) if first <= word <= last]
    code = [word for _, word in words(elf, lo, hi)]
    for i, word in enumerate(code):
        if word >> 26 != 15:
            continue
        register, high = word >> 16 & 31, (word & 0xFFFF) << 16
        for j in range(i + 1, min(i + 33, len(code))):
            top, low = code[j] >> 26, code[j] & 0xFFFF
            if top == 15 and code[j] >> 16 & 31 == register:
                break
            if code[j] >> 21 & 31 == register and (top in (9, 13) or top >= 32):
                if first <= high + (low if top == 13 or low < 0x8000 else low - 0x10000) <= last:
                    out.append(lo + 4 * i)
    return out


@pytest.fixture(scope="module")
def code_span(elf):
    return min(elf_map.code(elf))      # .text; the other executable section holds only the system's stubs


@needs_dump
def test_no_branch_lands_inside_a_hook(elf, code_span):
    """A jump into the middle of replaced instructions would run half a hook, from the original code or the new."""
    lo, hi = code_span
    new, image, _ = install(elf)
    spans = [(at, at + len(raw)) for at, _, raw, _ in image.writes if lo <= at < hi]
    assert len(spans) == len(CODE)
    assert len(jumps(elf, lo, hi)) > 10_000                  # the decoder does see the game's branches
    joined = []
    for a, b in sorted(spans):             # a hook written word by word is one hook
        if joined and a == joined[-1][1]:
            joined[-1][1] = b
        else:
            joined.append([a, b])
    for which, start, stop in ((elf, lo, hi), (new, lo, hi), *((new, *stub) for stub in image.stubs)):
        for source, target in jumps(which, start, stop):
            for a, b in joined:
                if a <= source - engine.BASE < b:        # a hook's own loop
                    continue
                assert not a < target - engine.BASE < b, f"{source:x} jumps to {target:x}, inside a hook"
    for a, b in joined:      # nor does a jump table name one
        assert not [at for at, word in words(elf, hi, len(elf) & ~3) if a < word - engine.BASE < b]


@needs_dump
def test_a_moved_string_leaves_no_reader_behind(elf, code_span):
    for off, (lui, _) in eboot_text.MOVED.items():
        size = next(size for at, size, _ in eboot_text.slots(elf) if at == off)
        slot = off + engine.BASE, off + engine.BASE + size - 1
        assert readers(elf, *code_span, *slot) == [engine.offset(lui)]      # the scan sees the one that is known
        new, _, _ = install(elf, [], {off: b"longer than its slot"})
        assert readers(new, *code_span, *slot) == []


@needs_dump
def test_install_refuses_another_elf(elf):
    broken = bytearray(elf)
    broken[engine.offset(0x88A28D0)] ^= 1
    with pytest.raises(ValueError, match="expected bytes"):
        install(bytes(broken))


@needs_dump
def test_japanese_that_stays_keeps_its_glyphs(elf):
    """The name-entry kana and full-width digits are drawn after the patch: their records and bitmaps must survive."""
    new, _, _ = install(elf)
    for char in "あんア０９Ａｚ一人・。？　":
        code = int.from_bytes(char.encode("cp932"), "big")
        at = engine.RECORDS + 8 * engine.glyph_index(elf, code)
        assert new[at:at + 8] == elf[at:at + 8]
        size, off = struct.unpack_from("<HI", elf, at + 2)
        assert new[engine.BITMAPS + off:][:size] == elf[engine.BITMAPS + off:][:size]


@needs_dump
def test_every_key_of_the_name_entry_has_a_glyph(elf):
    """A key whose kanji the engine freed would show 〓."""
    new, _, _ = install(elf)
    geta = new[engine.RECORDS + 8 * engine.glyph_index(elf, engine.GETA):][:8]
    for page, keys in ((name_entry.PAGE_KANA, 50), (name_entry.PAGE_LATIN, 56), (name_entry.FORMAL - 60, 44)):
        codes = struct.unpack_from(f">{keys}H", new, page)
        assert 0 not in codes
        assert [c for c in codes if new[engine.RECORDS + 8 * engine.glyph_index(elf, c):][:8] == geta] == []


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
