"""Unpack and repack with no edits gives the dump back byte for byte, and the writers move what they should when
something grows. Skips without the dump."""
import gzip
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import build
import containers
import eboot
import stcm2l
import uni

DATA = ROOT / "work" / "disc" / "PSP_GAME" / "USRDIR" / "Data"
needs_disc = pytest.mark.skipif(not DATA.is_dir(), reason="needs work/disc (tools/iso9660.py x)")


@pytest.mark.skipif(not build.ROM.is_file(), reason="needs the dump in rom/")
def test_identity_build():
    out = ROOT / "work" / "identity.iso"
    try:
        build.build(out)
        assert build.sha1(out) == build.sha1(build.ROM)
    finally:
        out.unlink(missing_ok=True)


def references(script):
    """Every offset in a script as what it points at, so two layouts of one script can be compared."""
    names = {script.end: "end"}
    for i, ins in enumerate(script.instructions):
        names[ins.offset] = (i,)
        names.update({block.offset: (i, k) for k, block in enumerate(ins.blocks)})

    def name(value):
        return value if value >= stcm2l.IMMEDIATE or value < len(script.head) else names[value]

    code = [([name(v) for p in ins.params for v in p], name(ins.opcode) if ins.is_call else ins.opcode)
            for ins in script.instructions]
    return code, [(label, name(target)) for label, target in script.exports]


@needs_disc
@pytest.mark.parametrize("archive", ["05_Event.uni", "01_Minku_gz.uni", "11_Effect_gz.uni"])
def test_scripts_relocate_when_every_block_grows(archive):
    seen = 0
    for _, _, member in uni.members(str(DATA / archive)):
        for _, leaf in containers.leaves(member):
            if leaf[:6] != b"STCM2L":
                continue
            script = stcm2l.parse(leaf)
            want = references(script)
            blocks = [b for ins in script.instructions for b in ins.blocks]
            for block in blocks:
                block.data += b"\0" * 4
                block.words += 1
            grown = stcm2l.parse(script.build())
            assert len(grown.build()) == len(leaf) + 4 * len(blocks)
            assert references(grown) == want
            seen += 1
    assert seen == {"05_Event.uni": 239, "01_Minku_gz.uni": 18, "11_Effect_gz.uni": 55}[archive]


@pytest.mark.skipif(not build.ROM.is_file(), reason="needs the dump in rom/")
def test_a_grown_member_moves_the_eboot_rows():
    def grow(name, path, leaf):
        return leaf + bytes(5000) if (name, path) == ("02_SD.uni", (18,)) else None

    out = build.replacements(edit=grow)
    elf = eboot.decrypt(out[build.EBOOT])
    archives = {path.rsplit("/", 1)[1]: data for path, data in out.items() if path != build.EBOOT}
    assert len(archives) == 11
    for name, data in archives.items():
        row = struct.unpack_from("<I", elf, elf.index(name.encode() + b"\0", eboot.DIRECTORY) + 0x48)[0]
        start = eboot.HEADER_SECTORS
        for k, (_, sectors) in enumerate(uni.table(data[:0xA000], 0xA000)):
            assert struct.unpack_from("<II", elf, eboot.ROWS + 16 * (row + k)) == (start, sectors), name
            start += sectors
    assert len(uni.split(archives["02_SD.uni"])[18]) > len(uni.split((DATA / "02_SD.uni").read_bytes())[18])


@pytest.mark.skipif(not build.ROM.is_file(), reason="needs the dump in rom/")
def test_the_eboots_own_copies_follow_the_archives():
    """The game takes 129 members from gzip streams inside the EBOOT, never from the archive."""
    def mark(name, path, leaf):
        # first bytes of the pixels of the ally screen's fonts and of a district plate
        return leaf[:32] + b"MARK" + leaf[36:] if (name, path[0]) in (("01_Minku_gz.uni", 101), ("03_cg_gz.uni", 3601)) \
            and leaf[:4] == b"ART2" else None

    out = build.replacements(edit=mark)
    elf = eboot.decrypt(out[build.EBOOT])
    archives = {int(path.rsplit("/", 1)[1][:2]): uni.split(data) for path, data in out.items() if path.endswith(".uni")}
    rows = eboot.embedded(elf)
    assert len(rows) == 130
    for _, number, ident, at in rows:
        blob = archives[number][ident]
        stream = blob[:containers.gunzip(blob)[1]]
        assert elf[at:at + len(stream)] == stream, (number, ident)
    assert b"MARK" in containers.gunzip(archives[3][3601])[0]


def test_set_string_pads_to_the_next_word():
    block = stcm2l.Block(0, 0, 0, b"")
    block.set_string(b"abcd")
    assert (block.data, block.words) == (b"abcd\0\0\0\0", 2)


def test_stcm2l_refuses_an_offset_that_points_nowhere():
    head = bytearray(b"STCM2L".ljust(0x30, b"\0") + stcm2l.MARK)
    code = struct.pack("<4I3I", 0, 1, 1, 28, len(head) + 2, stcm2l.IMMEDIATE, stcm2l.IMMEDIATE)
    struct.pack_into("<II", head, 0x20, len(head) + len(code) + 12, 0)
    with pytest.raises(ValueError, match="points at no"):
        stcm2l.parse(bytes(head) + code + stcm2l.EXPORT_MARK).build()


def test_containers_nest_and_grow():
    inner = containers.clc2_join([(7, b"a" * 5), (9, b"b" * 20)])
    header = b"\x1f\x8b\x08\x08\x01\x02\x03\x04\x00\x0bmain.CL2\x00"
    stored = containers.gzip_like(header, inner).ljust(2048, b"\0")
    assert containers.repack(stored) == stored
    grown = containers.repack(stored, lambda path, leaf: b"z" * 40 if path == (7,) else None)
    assert grown.startswith(header)
    assert gzip.decompress(grown) == containers.clc2_join([(7, b"z" * 40), (9, b"b" * 20)])


@needs_disc
def test_cl3_grows_a_file_and_keeps_the_others():
    blob = uni.split((DATA / "01_Minku_gz.uni").read_bytes())[9]
    before = dict(containers.leaves(blob))
    target = next(path for path in before if path[-1] == b"star.ar2")
    grown = containers.repack(blob, lambda path, leaf: leaf + b"\0" * 100 if path == target else None)
    after = dict(containers.leaves(grown))
    assert after.pop(target) == before.pop(target) + b"\0" * 100
    assert after == before


@needs_disc
def test_eboot_re_signs():
    original = (ROOT / "work" / "disc" / "PSP_GAME" / "SYSDIR" / "EBOOT.BIN").read_bytes()
    elf = eboot.decrypt(original)
    assert elf[:4] == b"\x7fELF"
    assert eboot.pack(original, elf) == original
    patched = elf[:-1] + bytes([elf[-1] ^ 1])
    signed = eboot.pack(original, patched)
    assert signed[:4] == b"~PSP" and eboot.decrypt(signed) == patched
