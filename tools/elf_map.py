"""What the bytes of the decrypted ELF are, where their own format says so: machine code, gzip streams, PNG pictures,
VAG sounds, the Shift-JIS to Unicode table, the font's glyphs (docs/re/engine.md, uni.md). Read from the headers, sizes
and checksums, so a span holds what it says and nothing beside it. tools/verify.py looks for Japanese in the rest.

    python -X utf8 tools/elf_map.py ELF      lists the spans"""
import struct
import sys
import zlib
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))
import eboot
import engine

CHARMAP = 0x36ACE0             # file offset of the rows (u16 Shift-JIS code, u16 Unicode) from 8140 up; ends where they do
EXECUTABLE = 4                 # section flag
PNG, VAG = b"\x89PNG\r\n\x1a\n", b"VAGp\0\0\0\4"
COPIES, GLYPHS, STUB = "gzip streams of the ELF's own archive members", "glyph bitmaps", "the build's own code"
REWRITTEN = (COPIES, GLYPHS, STUB)      # what the build writes; everything else spans() finds is the dump's


def code(elf):
    """The executable sections."""
    table, = struct.unpack_from("<I", elf, 32)
    size, count = struct.unpack_from("<HH", elf, 46)
    for i in range(count):
        _, _, flags, _, at, length = struct.unpack_from("<6I", elf, table + i * size)
        if flags & EXECUTABLE:
            yield at, at + length


def copies(elf):
    """The gzip streams the ELF's own table of archive members points at."""
    for at in {at for *_, at in eboot.embedded(elf)}:
        stream = zlib.decompressobj(31)
        stream.decompress(elf[at:eboot.COPIES_END])
        if not stream.eof:
            raise ValueError(f"the ELF's member copy at {at:x} is cut off")
        yield at, eboot.COPIES_END - len(stream.unused_data)


def found(elf, magic, end_of):
    """Spans that open with `magic`; end_of(at) gives the end, or None if the bytes after it are something else."""
    at = elf.find(magic)
    while at >= 0:
        end = end_of(at)
        if end:
            yield at, end
        at = elf.find(magic, end or at + 1)


def png_end(elf, at):
    at += len(PNG)
    while at + 12 <= len(elf):
        size, = struct.unpack_from(">I", elf, at)
        end = at + 12 + size
        if end > len(elf) or zlib.crc32(elf[at + 4:end - 4]) != struct.unpack_from(">I", elf, end - 4)[0]:
            return None
        if elf[at + 4:at + 8] == b"IEND":
            return end
        at = end
    return None


def vag_end(elf, at):
    """48 bytes of header (the source file's name in UTF-8 at 32), then samples in blocks of 16 bytes."""
    size, = struct.unpack_from(">I", elf, at + 12)
    end = at + 48 + size
    return end if size and not size % 16 and end <= len(elf) else None


def charmap(elf):
    def is_row(number, char):
        if number == 0x815F:             # the one row where the table and Python's codecs differ
            return char == 0x5C
        raw = number.to_bytes(1 if number < 0x100 else 2, "big")
        for codec in ("shift_jis", "cp932"):
            try:
                if raw.decode(codec) == chr(char):
                    return number > 0
            except UnicodeDecodeError:
                pass
        return False

    at = CHARMAP
    while is_row(*struct.unpack_from("<HH", elf, at)):
        at += 4
    return CHARMAP, at


def glyphs(elf):
    """The bitmaps the font's records name; the records decide, so a string between two bitmaps is not covered."""
    for i in range(engine.GLYPHS):
        size, off = struct.unpack_from("<HI", elf, engine.RECORDS + 8 * i + 2)
        yield engine.BITMAPS + off, engine.BITMAPS + off + size


def spans(elf):
    """Sorted [(start, end, what)], touching spans of one kind as one."""
    kinds = {
        "machine code": code(elf),
        COPIES: copies(elf),
        "PNG pictures": found(elf, PNG, lambda at: png_end(elf, at)),
        "VAG sounds with their files' names": found(elf, VAG, lambda at: vag_end(elf, at)),
        "Shift-JIS to Unicode table": [charmap(elf)],
        GLYPHS: glyphs(elf),
    }
    out = []
    for what, items in kinds.items():
        merged = []
        for lo, hi in sorted(items):
            if merged and lo <= merged[-1][1]:
                merged[-1][1] = max(hi, merged[-1][1])
            else:
                merged.append([lo, hi])
        out += [(lo, hi, what) for lo, hi in merged]
    return sorted(out)


if __name__ == "__main__":
    for lo, hi, what in spans(Path(sys.argv[1]).read_bytes()):
        print(f"{lo:6X}-{hi:6X} {what}")
