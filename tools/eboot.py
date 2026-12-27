"""EBOOT.BIN is an encrypted ~PSP file: decrypt it to the plain ELF, and re-sign a patched ELF. The ELF also holds
where every archive member sits (docs/re/uni.md), so a resized archive has to be written there too.

pyeboot 0.3.0 takes file paths and prints from C, so both run in a temporary folder with stdout muted."""
import contextlib
import os
import struct
import sys
import tempfile
from pathlib import Path

import pyeboot

DIRECTORY = 0x373F50   # file offset of the first archive's record: name[0x40], u32 members, u32 3, u32 first row
ROWS = 0x374400        # 16 bytes per member of every archive: u32 start sector in the file, u32 sectors, 2 x u32
HEADER_SECTORS = 20    # the .uni header the members follow
BASE = 0x8804000 - 0x54                       # address of a byte of the ELF = file offset + BASE
COPIES, COPIES_END = 0xCD0A0, 0x21F420        # gzip streams of 129 members; the game takes these, not the archive's
COPIES_TABLE, COPIES_TABLE_END = 0x21F420, 0x21F850   # rows of u16 archive number, u16 member id, u32 address


@contextlib.contextmanager
def _muted():
    sys.stdout.flush()
    saved, null = os.dup(1), os.open(os.devnull, os.O_WRONLY)
    os.dup2(null, 1)
    try:
        yield
    finally:
        os.dup2(saved, 1)
        os.close(saved)
        os.close(null)


def _convert(data, call):
    with tempfile.TemporaryDirectory() as tmp:
        src, dst = Path(tmp) / "in.bin", Path(tmp) / "out.bin"
        src.write_bytes(data)
        with _muted():
            ok = call(str(src), str(dst))
        if not ok or not dst.is_file():
            raise ValueError("pyeboot failed")
        return dst.read_bytes()


class Image:
    """The decrypted ELF being patched. Every write goes through put(), which keeps it as it was asked for, beside the
    clean ELF's bytes: tools/verify.py holds the list to the finished disc and fails on a changed byte nothing wrote
    and on two writes to one byte. An edit made of several parts is put together first and put once.
    `tokens`: file offset of the engine's string table; `stubs`: spans of the code it adds."""

    def __init__(self, elf):
        self.original, self.data = bytes(elf), bytearray(elf)
        self.writes, self.tokens, self.stubs = [], None, []

    def put(self, at, new, by, expected=None):
        """`new` over the bytes at file offset `at`, which must be `expected` in the clean ELF."""
        was = self.original[at:at + len(new)]
        if len(was) != len(new):
            raise ValueError(f"{by}: {len(new)} bytes at {at:x} run past the end of the ELF")
        if expected is not None and was != expected:
            raise ValueError(f"the ELF does not hold the expected bytes at {at:x}")
        self.writes.append((at, was, bytes(new), by))
        self.data[at:at + len(new)] = new

    def code(self, addr, original, new):
        self.put(addr - BASE, new, "engine-patch", struct.pack(f"<{len(original)}I", *original))

    def log(self):
        """The writes as romdiff.py --writes reads them: OFFSET ORIG_HEX NEW_HEX writer."""
        lines = [f"# tokens {self.tokens:X}"] if self.tokens else []
        lines += [f"# stub {lo:X} {hi:X}" for lo, hi in self.stubs]
        return "".join(line + "\n" for line in lines + [f"{at:X} {was.hex()} {new.hex()} {by}"
                                                        for at, was, new, by in self.writes if new])


def decrypt(data):
    return _convert(data, pyeboot.decrypt)


def sign(elf):
    return _convert(elf, lambda src, dst: pyeboot.sign(src, dst, "1"))


def set_layout(image, name, old, new):
    """Archive `name`'s member rows moved from the header table `old` [(id, sectors)] to `new`."""
    elf = image.original
    at = elf.index(name.encode() + b"\0", DIRECTORY)
    count, _, first = struct.unpack_from("<III", elf, at + 0x40)
    if not count == len(old) == len(new):
        raise ValueError(f"{name}: the EBOOT lists {count} members, the header {len(old)} and {len(new)}")
    was, start = HEADER_SECTORS, HEADER_SECTORS
    for k, ((ident, sectors), (_, grown)) in enumerate(zip(old, new)):
        row = ROWS + 16 * (first + k)
        if struct.unpack_from("<II", elf, row) != (was, sectors):
            raise ValueError(f"{name}: the EBOOT row of member {ident} does not match the archive header")
        image.put(row, struct.pack("<II", start, grown), f"row-{name}")
        was, start = was + sectors, start + grown


def embedded(elf):
    """[(row offset, archive number, member id, file offset)] of the members the ELF holds its own copy of."""
    out = []
    for row in range(COPIES_TABLE, COPIES_TABLE_END, 8):
        number, ident, address = struct.unpack_from("<HHI", elf, row)
        if number != 0xFFFF:   # 0xFFFF ends each of the four lists
            out.append((row, number, ident, address - BASE))
    return out


def set_copies(image, old, new):
    """The ELF's own copies of archive members made to follow the archives. `old` and `new` are {(archive number,
    member id): gzip stream}; the copies are packed again into the block they had, and their pointers moved."""
    elf = image.original
    rows = embedded(elf)
    block, moved = bytearray(), {}
    for _, number, ident, at in sorted(rows, key=lambda r: r[3]):
        stream = old[number, ident]
        if elf[at:at + len(stream)] != stream:
            raise ValueError(f"the EBOOT's copy of archive {number} member {ident} is not the archive's")
        if at not in moved:
            block += bytes(-len(block) % 4)
            moved[at] = len(block)
            block += new[number, ident]
        elif block[moved[at]:moved[at] + len(new[number, ident])] != new[number, ident]:
            raise ValueError(f"archive {number} member {ident} shares its copy with a member that is now different")
    if len(block) > COPIES_END - COPIES:
        raise ValueError(f"the EBOOT's member copies take {len(block)} bytes, {COPIES_END - COPIES} fit")
    image.put(COPIES, block + bytes(COPIES_END - COPIES - len(block)), "copies")
    for row, _, _, at in rows:
        image.put(row + 4, struct.pack("<I", COPIES + moved[at] + BASE), "copy-pointer")


def pack(original, elf):
    """The EBOOT to put on the disc for `elf`: the original file while the ELF is unchanged, else a re-signed one,
    proven by decrypting it back."""
    if elf == decrypt(original):
        return original
    signed = sign(elf)
    if decrypt(signed) != elf:
        raise ValueError("the re-signed EBOOT does not decrypt to the patched ELF")
    return signed
