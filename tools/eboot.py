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


def decrypt(data):
    return _convert(data, pyeboot.decrypt)


def sign(elf):
    return _convert(elf, lambda src, dst: pyeboot.sign(src, dst, "1"))


def set_layout(elf, name, old, new):
    """`elf` with archive `name`'s member rows moved from the header table `old` [(id, sectors)] to `new`."""
    at = elf.index(name.encode() + b"\0", DIRECTORY)
    count, _, first = struct.unpack_from("<III", elf, at + 0x40)
    if not count == len(old) == len(new):
        raise ValueError(f"{name}: the EBOOT lists {count} members, the header {len(old)} and {len(new)}")
    out = bytearray(elf)
    was, start = HEADER_SECTORS, HEADER_SECTORS
    for k, ((ident, sectors), (_, grown)) in enumerate(zip(old, new)):
        row = ROWS + 16 * (first + k)
        if struct.unpack_from("<II", elf, row) != (was, sectors):
            raise ValueError(f"{name}: the EBOOT row of member {ident} does not match the archive header")
        struct.pack_into("<II", out, row, start, grown)
        was, start = was + sectors, start + grown
    return bytes(out)


def pack(original, elf):
    """The EBOOT to put on the disc for `elf`: the original file while the ELF is unchanged, else a re-signed one,
    proven by decrypting it back."""
    if elf == decrypt(original):
        return original
    signed = sign(elf)
    if decrypt(signed) != elf:
        raise ValueError("the re-signed EBOOT does not decrypt to the patched ELF")
    return signed
