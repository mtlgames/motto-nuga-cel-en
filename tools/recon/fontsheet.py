"""Draw glyphs of the EBOOT's own font (docs/re/text.md, Font) and print their widths.
usage: python -X utf8 tools/recon/fontsheet.py OUT.png CODES [--elf FILE]   (CODES: text, or hex ranges 20-7e,8260-8279)"""
import re
import struct
import sys

from PIL import Image

FONT = 0x399ED8   # file offset in the ELF


def glyph(elf, code):
    """(width, height, rows of 0/1) of a cp932 code, or None."""
    ranges, = struct.unpack_from("<H", elf, FONT + 4)
    at, records, bitmaps = struct.unpack_from("<3I", elf, FONT + 0x14)
    for i in range(ranges):
        lo, hi, first = struct.unpack_from("<HHI", elf, FONT + at + 8 * i)
        if lo <= code < hi:
            w, h, size, off = struct.unpack_from("<BBHI", elf, FONT + records + 8 * (first + code - lo))
            stride = size // h
            data = elf[FONT + bitmaps + off:FONT + bitmaps + off + size]
            return w, h, [[data[y * stride + x // 8] >> (7 - x % 8) & 1 for x in range(stride * 8)] for y in range(h)]
    return None


def parse(spec):
    if re.fullmatch(r"[0-9a-f]{2,4}-[0-9a-f]{2,4}(,[0-9a-f]{2,4}-[0-9a-f]{2,4})*", spec):
        return [c for part in spec.split(",") for a, b in [part.split("-")] for c in range(int(a, 16), int(b, 16) + 1)]
    return [int.from_bytes(c.encode("cp932"), "big") for c in spec]


if __name__ == "__main__":
    args = sys.argv[1:]
    path = args.pop(args.index("--elf") + 1) if "--elf" in args else "work/re/EBOOT.ELF"
    elf, codes = open(path, "rb").read(), parse(args[1])
    cols = 24
    sheet = Image.new("RGB", (cols * 34, (len(codes) + cols - 1) // cols * 34), (60, 60, 60))
    widths = []
    for i, code in enumerate(codes):
        if (g := glyph(elf, code)) is None:
            continue
        w, h, rows = g
        ink = [x for row in rows for x, bit in enumerate(row) if bit]
        widths.append(f"{code:x}:{w}({min(ink)}-{max(ink)})" if ink else f"{code:x}:{w}(blank)")
        for y, row in enumerate(rows):
            for x, bit in enumerate(row[:33]):
                sheet.putpixel((i % cols * 34 + x, i // cols * 34 + y), (255,) * 3 if bit else (0, 0, 90 if x < w else 0))
    sheet.save(args[0])
    print(" ".join(widths))
