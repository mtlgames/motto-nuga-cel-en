"""tools/verify.py catches what it is there for: a byte the build never wrote, two writes over each other, a changed
member nothing edits, a slot left in Japanese and Japanese nobody knew of."""
import random
import re
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import build
import containers
import eboot
import eboot_text
import elf_map
import iso9660
import romdiff
import uni
import verify

GZ = bytes.fromhex("1f8b0808") + bytes(6) + b"x\0"
needs_dump = pytest.mark.skipif(not build.ROM.is_file(), reason="needs the dump in rom/")


# ---- archives

def archive(*plains):
    members = [p if p[:4] == b"CLC2" else containers.gzip_like(GZ, p) for p in plains]
    head = bytearray(uni.SECTOR * 20)
    struct.pack_into(f"<{2 * len(members)}H", head, 0, *(v for i in range(len(members)) for v in (i + 1, 1)))
    return bytes(head) + b"".join(m.ljust(uni.SECTOR, b"\0") for m in members)


def edit(_name, path, _leaf):
    return b"English" if path in ((1,), (1, 7)) else None


def translated(old):
    return uni.rebuild(old, {1: containers.repack(uni.split(old)[1], lambda p, leaf: edit("", p, leaf), (1,))})


def flipped(data, at):
    return data[:at] + bytes([data[at] ^ 0x41]) + data[at + 1:]


def test_an_archive_with_only_the_intended_edit_passes():
    old = archive(b"Japanese", b"untouched")
    assert not verify.check_archive("a.uni", old, translated(old), edit)[0]


def test_a_change_in_an_untouched_member_fails():
    old = archive(b"Japanese", b"untouched")
    new = archive(b"English", b"Untouched")
    assert verify.check_archive("a.uni", old, new, edit)[0] == ["a.uni member 2: changed, and nothing edits it"]


def test_an_edit_that_was_not_made_fails():
    old = archive(b"Japanese", b"untouched")
    assert verify.check_archive("a.uni", old, old, edit)[0]


def test_a_byte_around_the_leaves_of_a_translated_member_fails():
    """A CLC2 reader sees the children only: neither the gap between two nor the rest of the sector."""
    old = archive(containers.clc2_join([(7, b"Japanese!"), (8, b"untouched")]), b"untouched")
    new = translated(old)
    assert not verify.check_archive("a.uni", old, new, edit)[0]
    member = uni.SECTOR * 20
    gap = new.index(b"English") + len(b"English")
    for at in (member + uni.SECTOR - 1, gap):
        assert new[at] == 0
        assert verify.check_archive("a.uni", old, flipped(new, at), edit)[0] == [
            "a.uni member 1: headers, gaps or padding are not the intended ones"]


# ---- the disc

def disc(files):
    """(image, listing) of a tiny ISO9660 disc with {name: bytes}, its files from sector 19 on."""
    def record(name, lba, size, flags):
        body = struct.pack("<BBIIIIB6xB", 0, 0, lba, 0, size, 0, 0, flags)
        body = bytearray(33 + len(name) + (len(name) + 1) % 2)
        body[0], body[25], body[32] = len(body), flags, len(name)
        body[2:10], body[10:18] = iso9660.both(lba), iso9660.both(size)
        body[33:33 + len(name)] = name
        return bytes(body)

    entries, sectors = record(b"\0", 18, 2048, 2), b""
    for name, data in files.items():
        entries += record(name.encode(), 19 + len(sectors) // 2048, len(data), 0)
        sectors += data.ljust(-(-len(data) // 2048) * 2048, b"\0")
    volume = bytearray(2048)
    volume[1:6], volume[156:190] = b"CD001", record(b"\0", 18, 2048, 2)
    volume[80:88] = iso9660.both(19 + len(sectors) // 2048)
    return bytes(16 * 2048) + bytes(volume) + bytes(2048) + entries.ljust(2048, b"\0") + sectors


@pytest.fixture
def patched(tmp_path, monkeypatch):
    """check(image=None) of a disc with one file grown past its sectors and one made shorter; the image; the writes."""
    monkeypatch.setattr(verify, "CHANGES", ["/GROWN", "/SHORT"])
    clean, out = tmp_path / "clean.iso", tmp_path / "out.iso"
    clean.write_bytes(disc({"GROWN": b"a" * 100, "SHORT": b"b" * 3000, "KEPT": b"c" * 100}))
    log = []
    iso9660.patch(str(clean), str(out), {"/GROWN": b"A" * 5000, "/SHORT": b"B" * 10}, log)
    lines = "".join(f"{at:X} {size:X} {was} {new} {by}\n" for at, size, was, new, by in log)
    (tmp_path / "log").write_text("# a comment\n" + lines, encoding="utf-8")
    writes = verify.load_disc_writes(tmp_path / "log")
    assert writes == log

    def check(image=None, writes=writes):
        built = tmp_path / "image.iso"
        built.write_bytes(out.read_bytes() if image is None else image)
        with open(clean, "rb") as f, open(built, "rb") as g:
            was, now = iso9660.listing(f), iso9660.listing(g)
        return verify.check_disc(clean.read_bytes(), built.read_bytes(), was, now, writes)

    return check, out.read_bytes(), writes


def test_the_logged_writes_and_nothing_else_pass(patched):
    check, image, writes = patched
    assert check() == []
    assert len(writes) == 5 and len(image) == 2048 * (19 + 4 + 3)


def test_any_byte_the_build_did_not_ask_for_fails(patched):
    check, image, _ = patched
    grown, short = image.index(b"A" * 5000), image.index(b"B" * 10)
    for what, at in (("padding of a moved file", len(image) - 1), ("cleared tail of a shorter file", short + 4095),
                     ("data of a file", grown + 7), ("a file nothing replaces", image.index(b"c" * 100)),
                     ("old place of a moved file", image.index(b"a" * 100)), ("volume size", 16 * 2048 + 80),
                     ("size in a directory record", image.index(b"GROWN") - 33 + 14), ("system area", 5)):
        assert check(flipped(image, at)), what
    assert check(image + b"\xff" * 2048), "sectors after the last file"


def test_disc_writes_over_each_other_or_over_other_bytes_fail(patched):
    check, image, writes = patched
    at, size, was, new, what = writes[0]
    clean = image[:at].ljust(at + size, b"\xff")
    second = (at + 1, 2, iso9660.sha1(clean[at + 1:at + 3]), iso9660.sha1(image[at + 1:at + 3]), "stray")
    assert any("stray overlaps file /GROWN" in e for e in check(writes=[*writes, second]))
    assert any("other bytes than the dump's" in e
               for e in check(writes=[(at, size, iso9660.sha1(b"other"), new, what), *writes[1:]]))


# ---- the ELF

def test_overlapping_elf_writes_stay_apart_and_fail(tmp_path):
    """XY at 1, then ZQ at 2: the finished bytes alone would show one harmless write of XZQ."""
    image = eboot.Image(b"abcdef")
    image.put(1, b"XY", "first")
    image.put(2, b"ZQ", "second")
    assert bytes(image.data) == b"aXZQef"
    log = tmp_path / "log"
    log.write_text(image.log(), encoding="utf-8")
    writes = romdiff.load_writes(log)
    assert writes == [(1, b"bc", b"XY", "first"), (2, b"cd", b"ZQ", "second")]
    errors = romdiff.check(image.original, bytes(image.data), [], writes)[0]
    assert any("second overlaps first" in e for e in errors) and any("overwritten later" in e for e in errors)


def test_an_elf_write_on_unexpected_bytes_or_past_the_end_fails():
    image = eboot.Image(b"abcdef")
    with pytest.raises(ValueError, match="expected bytes"):
        image.put(1, b"XY", "by", b"bd")
    with pytest.raises(ValueError, match="past the end"):
        image.put(5, b"XY", "by")
    assert not image.writes and image.data == b"abcdef"


def test_the_scan_finds_what_the_skills_scan_finds():
    try:
        import skill
    except SystemExit as error:
        pytest.skip(str(error))
    sys.path.append(str(Path(skill.SKILL) / "scripts"))
    import jp_left
    every = b"".join(bytes((a, b, a, b, 0)) for a in range(0x80, 0x100) for b in range(0x100))    # each pair, doubled
    for data in (every, random.Random(5654).randbytes(200_000)):
        assert verify.scan(data) == jp_left.scan(data, jp_left.sjis_char, 0, len(data), 2)


@pytest.fixture(scope="module")
def elves():
    """The dump's ELF, the same with every slot the extractor knows blanked as if translated, the errors of that."""
    with open(build.ROM, "rb") as f:
        lba, size = next((lba, size) for p, lba, size, _ in iso9660.listing(f) if p == build.EBOOT)
        f.seek(lba * 2048)
        elf = eboot.decrypt(f.read(size))
    english = bytearray(elf)
    for off, _, raw in eboot_text.slots(elf):
        english[off:off + len(raw)] = b"A" * len(raw)
    return elf, bytes(english), set(verify.japanese_in_elf(bytes(english), elf)[0])


def new_errors(elf, elves):
    original, _, before = elves
    return set(verify.japanese_in_elf(elf, original)[0]) - before


@needs_dump
def test_a_translated_slot_put_back_to_japanese_is_found(elves):
    original, english, _ = elves
    slots = list(eboot_text.slots(original))
    off, _, raw = slots[len(slots) // 2]
    found = new_errors(english[:off] + raw + english[off + len(raw):], elves)
    assert any(f"at {at:x}:" in e for at in range(off, off + len(raw)) for e in found), raw.decode("cp932")


@needs_dump
@pytest.mark.parametrize("at", [
    0x398710,       # zeros among the developer error messages
    0x393070,       # zeros between the name-entry pages
    0x3942B0,       # beside the developer list of endings
    0x371990,       # a disc path, far from any extracted range
    0x21F8DC,       # the name of a thread, before the first picture
    0x1000,         # over machine code
    0x36F000,       # over the character table
])
@pytest.mark.parametrize("run", ["日本語で", "東京"])
def test_new_japanese_is_found_wherever_it_stands(elves, at, run):
    raw = run.encode("cp932")
    english = elves[1]
    if at == 0x398710:
        assert not any(english[at:at + 8])
    found = new_errors(english[:at] + raw + english[at + len(raw):], elves)
    where = [int(m[1], 16) for e in found if (m := re.match(r"Japanese in the ELF at (\w+):", e))]
    assert any(at - 1 <= a < at + len(raw) for a in where), found      # - 1: a byte before it can shift the reading


@needs_dump
def test_a_known_run_with_other_bytes_or_gone_fails(elves):
    english = elves[1]
    at, (raw, _) = next((at, known) for at, known in verify.known_runs().items() if at == 0x398832)
    assert english[at:at + len(raw)] == raw
    longer = "番号はどこですか".encode("cp932")[:len(raw)]
    assert len(new_errors(english[:at] + longer + english[at + len(raw):], elves)) == 2      # new, and the known gone
    assert len(new_errors(english[:at] + b"A" * len(raw) + english[at + len(raw):], elves)) == 1


@needs_dump
def test_elf_formats_are_read_from_their_own_sizes(elves):
    elf = elves[0]
    kinds = {}
    for lo, hi, what in elf_map.spans(elf):
        assert lo < hi <= len(elf)
        kinds.setdefault(what, []).append((lo, hi))
    assert len(kinds["PNG pictures"]) == 5 and len(kinds["VAG sounds with their files' names"]) > 0
    assert kinds["Shift-JIS to Unicode table"] == [(elf_map.CHARMAP, 0x371958)]
    lo, hi = kinds["PNG pictures"][0]
    assert (lo, hi) not in {(a, b) for a, b, _ in elf_map.spans(flipped(elf, lo + 40))}      # its checksum fails
