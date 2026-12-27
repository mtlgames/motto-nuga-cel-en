"""tools/verify.py catches what it is there for: a changed member nothing edits, a byte outside the writes, a slot
left in Japanese."""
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
import iso9660
import uni

try:
    import verify
except SystemExit as error:       # the skill, whose jp_left.py it scans with, is not installed
    pytest.skip(str(error), allow_module_level=True)

GZ = bytes.fromhex("1f8b0808") + bytes(6) + b"x\0"


def archive(*plains):
    members = [containers.gzip_like(GZ, p) for p in plains]
    head = bytearray(uni.SECTOR * 20)
    struct.pack_into(f"<{2 * len(members)}H", head, 0, *(v for i in range(len(members)) for v in (i + 1, 1)))
    return bytes(head) + b"".join(m.ljust(uni.SECTOR, b"\0") for m in members)


def edit(_name, path, leaf):
    return b"English" if path[0] == 1 else None


def test_an_archive_with_only_the_intended_edit_passes():
    old = archive(b"Japanese", b"untouched")
    new = uni.rebuild(old, {1: containers.repack(uni.split(old)[1], lambda p, leaf: edit("", (1,), leaf), (1,))})
    assert not verify.check_archive("a.uni", old, new, edit)[0]


def test_a_change_in_an_untouched_member_fails():
    old = archive(b"Japanese", b"untouched")
    new = archive(b"English", b"Untouched")
    assert verify.check_archive("a.uni", old, new, edit)[0] == ["a.uni member 2: changed, and nothing edits it"]


def test_an_edit_that_was_not_made_fails():
    old = archive(b"Japanese", b"untouched")
    assert verify.check_archive("a.uni", old, old, edit)[0]


def test_a_byte_outside_the_replaced_files_fails():
    record = 17 * 2048
    orig = bytes(2048 * 24)
    files = [("/PSP_GAME/PARAM.SFO", 20, 10, record), ("/OTHER", 22, 10, record + 40)]
    new = bytearray(orig)
    struct.pack_into("<I", new, 16 * 2048 + 80, 24)
    struct.pack_into(">I", new, 16 * 2048 + 84, 24)
    for at in (record + 2, record + 10):
        value = 20 if at == record + 2 else 10
        new[at:at + 8] = struct.pack("<I", value) + struct.pack(">I", value)
    new[20 * 2048:20 * 2048 + 10] = b"new bytes!"
    assert not verify.check_disc(orig, bytes(new), files, files)
    new[22 * 2048] = 1
    assert verify.check_disc(orig, bytes(new), files, files)


@pytest.mark.skipif(not build.ROM.is_file(), reason="needs the dump in rom/")
def test_a_translated_slot_put_back_to_japanese_is_found():
    with open(build.ROM, "rb") as f:
        lba, size = next((lba, size) for p, lba, size, _ in iso9660.listing(f) if p == build.EBOOT)
        f.seek(lba * 2048)
        elf = eboot.decrypt(f.read(size))
    slots = list(eboot_text.slots(elf))
    english = bytearray(elf)
    for off, _, raw in slots:          # every slot the extractor knows, blanked as if translated
        english[off:off + len(raw)] = b"A" * len(raw)
    clean = {at for at, _ in verify.japanese_in_elf(bytes(english))}
    off, _, raw = slots[len(slots) // 2]
    english[off:off + len(raw)] = raw
    found = {at for at, _ in verify.japanese_in_elf(bytes(english))} - clean
    assert any(off <= at < off + len(raw) for at in found), raw.decode("cp932")
