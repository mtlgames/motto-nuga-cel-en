"""The English text engine: patches the decrypted EBOOT so one-byte letters draw in a proportional font and any string
can stand for a longer one (docs/re/engine.md).

    bytes_left = install(eboot.Image(elf), [b"a long string", ...])     token(i) then stands for strings[i]

What install() writes, every byte range asserted against the original first:
- fonts/latin.png + latin.tsv into the game's own font, records 0x20-0x7E and a few punctuation marks;
- TextSet's layout: one-byte letters take the two-byte path (the 30x30 font instead of the 16x26 HalfFont texture),
  move the pen by latin.tsv's advance, rounded, and type out at twice the speed of a kanji;
- TextSet's entry: a string holding tokens (byte 1, then two digits of base 75 from '0') is expanded into a buffer.
New code, tables and strings live in the bitmaps of the level-2 kanji (0x989F up), which no English text draws; those
kanji now show 〓. No bytes are added to the ELF."""
import struct
from pathlib import Path

import keystone
from PIL import Image

import eboot
import eboot_text
import name_entry

ROOT = Path(__file__).resolve().parents[1]
FONTS = ROOT / "fonts"

BASE = 0x8804000 - 0x54          # address of a byte of the ELF = file offset + BASE
FONT = 0x399ED8                  # file offset of the "FF" font
RECORDS, BITMAPS = FONT + 0x308, FONT + 0xE180
FREED_CODE, FREED_GLYPH, GLYPHS = 0x989F, 3729, 7119
GETA = 0x81AC                    # 〓: what a freed kanji shows
HALF_TABLE = 0x8B9DC8C           # byte -> HalfFont cell, 0xFF = draw nothing
SPINE_CODE = 0x9980              # freed kanji codes that show the sideways letters, from space on
SPINE_SCALE = 0.68               # the cards draw names at 0.62 or 0.7, and a line height is not scaled
SPINE_DROP = 4                   # rows the sideways letters sit lower: the turn badge covered half of the first one
SPINE_ROOM, SPINE_SMALL = 76, 0.70 # line heights that fit above the card's gauge; longer names shrink by this

TOKEN, DIGIT, DIGITS = 1, ord("0"), 75
FIT = 3                          # in a format: the rest of the string is narrowed to FIT_UNITS
# The ward panel's ruler, a hero's two names at scale 0.9: its box is 103 px = 137 units. 145 units of advance are 130
# at that scale, and rounding each of 13 letters adds at most 6.
FIT_UNITS = 145
EXPANDED = 0x1000                # bytes of the expansion buffer; a string must fit in it


def offset(addr):
    return addr - BASE


def assemble(code, addr):
    """Machine words of `code` (one instruction per line, noreorder)."""
    lines = [line.split("//")[0].strip() for line in code.strip().splitlines()]
    lines = [line for line in lines if line]
    count = sum(not line.endswith(":") for line in lines)
    for _ in range(3):           # seen once: keystone 0.9.2 read no statement in good code and reported no error
        ks = keystone.Ks(keystone.KS_ARCH_MIPS, keystone.KS_MODE_MIPS32 + keystone.KS_MODE_LITTLE_ENDIAN)
        out, _ = ks.asm(".set noreorder\n.set noat\n" + "\n".join(lines), addr)
        if out or not count:
            break
    out = out or []
    if len(out) != 4 * count:
        raise ValueError(f"{len(out) // 4} instructions from {count} lines at {addr:x}")
    return bytes(out)


def hi_lo(addr):
    lo = addr & 0xFFFF
    return (addr + 0x8000) >> 16, lo - 0x10000 if lo & 0x8000 else lo


# TextSet calls this in place of 0x88A41EC(a0): a1 is the string, s0 must be too when it returns. Byte 2 + a letter
# (made by SPINE) becomes that letter's sideways glyph, its height as the line height, and a line break. The heights
# (the two digits of each #LineH) are summed first: over {limit}, #Scale goes before the first letter and the small
# table is used. Byte 3 (FIT) becomes #Width[f]: 1.00, or less when the letters after it are over {fit} units wide
# (a two-byte character counts 26). It is always written, so that no width is left over from the string before.
EXPAND = """
    move $t0, $a1
scan:
    lbu $t1, 0($t0)
    beqz $t1, plain
    sltiu $at, $t1, 4
    beqz $at, scan
    addiu $t0, $t0, 1
    addiu $t2, $zero, 1
    lui $t3, {buffer_hi}
    addiu $t3, $t3, {buffer_lo}
    addiu $t7, $t3, {room}
    move $t9, $zero
    move $t0, $a1
measure:
    lbu $t1, 0($t0)
    beqz $t1, measured
    addiu $t0, $t0, 1
    addiu $at, $zero, 2
    bne $t1, $at, measure
    nop
    lbu $t4, 0($t0)
    addiu $t0, $t0, 1
    addiu $t4, $t4, -32
    sll $t4, $t4, 4
    lui $t5, {spine_hi}
    addu $t4, $t4, $t5
    addiu $t4, $t4, {spine_lo}
    lbu $t5, 9($t4)
    lbu $t6, 10($t4)
    addiu $t5, $t5, -48
    addiu $t6, $t6, -48
    sll $t8, $t5, 3
    addu $t9, $t9, $t8
    sll $t8, $t5, 1
    addu $t9, $t9, $t8
    b measure
    addu $t9, $t9, $t6
measured:
    slti $v0, $t9, {limit}
    xori $v0, $v0, 1
    lui $v1, {spine_hi}
    addiu $v1, $v1, {spine_lo}
    move $t9, $v0
    beqz $v0, start
    nop
    lui $v1, {small_hi}
    addiu $v1, $v1, {small_lo}
start:
    move $t0, $a1
    move $a1, $t3
    move $s0, $t3
copy:
    lbu $t1, 0($t0)
    beqz $t1, done
    slt $at, $t3, $t7
    beqz $at, done
    addiu $t0, $t0, 1
    beq $t1, $t2, token
    addiu $t4, $zero, 2
    beq $t1, $t4, sideways
    addiu $t4, $zero, 3
    beq $t1, $t4, fit
    nop
    sb $t1, 0($t3)
    b copy
    addiu $t3, $t3, 1
fit:
    move $t4, $t0
    move $t5, $zero
    lui $t6, {advance_hi}
    addiu $t6, $t6, {advance_lo}
width:
    lbu $t1, 0($t4)
    beqz $t1, sum
    sltiu $at, $t1, 0x81
    bnez $at, narrow
    sltiu $at, $t1, 0xa0
    bnez $at, wide
    sltiu $at, $t1, 0xe0
    bnez $at, narrow
    nop
wide:
    addiu $t5, $t5, 26
    b width
    addiu $t4, $t4, 2
narrow:
    addu $t8, $t6, $t1
    lbu $t8, 0($t8)
    addu $t5, $t5, $t8
    b width
    addiu $t4, $t4, 1
sum:
    addiu $t1, $zero, 0x23
    sb $t1, 0($t3)
    addiu $t1, $zero, 0x57
    sb $t1, 1($t3)
    addiu $t1, $zero, 0x69
    sb $t1, 2($t3)
    addiu $t1, $zero, 0x64
    sb $t1, 3($t3)
    addiu $t1, $zero, 0x74
    sb $t1, 4($t3)
    addiu $t1, $zero, 0x68
    sb $t1, 5($t3)
    addiu $t1, $zero, 0x5b
    sb $t1, 6($t3)
    addiu $t1, $zero, 0x2e
    sb $t1, 8($t3)
    addiu $t1, $zero, 0x5d
    sb $t1, 11($t3)
    slti $at, $t5, {over}
    beqz $at, squeeze
    addiu $t1, $zero, 0x31
    sb $t1, 7($t3)
    addiu $t1, $zero, 0x30
    sb $t1, 9($t3)
    sb $t1, 10($t3)
    b copy
    addiu $t3, $t3, 12
squeeze:
    addiu $t1, $zero, 0x30
    sb $t1, 7($t3)
    addiu $t6, $zero, {numerator}
    divu $zero, $t6, $t5
    mflo $t8
    addiu $t6, $zero, 10
    divu $zero, $t8, $t6
    mflo $t4
    mfhi $t8
    addiu $t4, $t4, 0x30
    sb $t4, 9($t3)
    addiu $t8, $t8, 0x30
    sb $t8, 10($t3)
    b copy
    addiu $t3, $t3, 12
sideways:
    beqz $t9, letter
    nop
    move $t9, $zero
    addiu $t0, $t0, -1
    lui $t4, {shrink_hi}
    b string
    addiu $t4, $t4, {shrink_lo}
letter:
    lbu $t4, 0($t0)
    addiu $t0, $t0, 1
    addiu $t4, $t4, -32
    sll $t4, $t4, 4
    b string
    addu $t4, $t4, $v1
token:
    lbu $t4, 0($t0)
    lbu $t5, 1($t0)
    addiu $t0, $t0, 2
    addiu $t4, $t4, -48
    addiu $t5, $t5, -48
    sll $t6, $t4, 6
    sll $t8, $t4, 3
    addu $t6, $t6, $t8
    sll $t8, $t4, 1
    addu $t6, $t6, $t8
    addu $t6, $t6, $t4
    addu $t6, $t6, $t5
    sll $t6, $t6, 2
    lui $t4, {table_hi}
    addu $t4, $t4, $t6
    lw $t4, {table_lo}($t4)
string:
    lbu $t1, 0($t4)
    beqz $t1, copy
    slt $at, $t3, $t7
    beqz $at, done
    addiu $t4, $t4, 1
    sb $t1, 0($t3)
    b string
    addiu $t3, $t3, 1
done:
    sb $zero, 0($t3)
plain:
    j 0x88a41ec
    nop
"""

# TextSet's pen after a one-byte letter: f0 = advance x scale x width scale + 1/2, then back to the common tail that
# truncates it and adds it to the pen. A drawn letter also gives back half of the typing time it was charged.
ADVANCE = """
    lui $v1, 0x9e9
    lw $a1, 0x7a24($v1)
    lbu $a1, 0($a1)
    lui $v0, {advance_hi}
    addu $v0, $v0, $a1
    lbu $v0, {advance_lo}($v0)
    lui $a0, 0x9ea
    mtc1 $v0, $f2
    cvt.s.w $f2, $f2
    lwc1 $f1, -0x75cc($a0)
    mul.s $f1, $f2, $f1
    lwc1 $f0, -0x75c8($a0)
    mul.s $f0, $f1, $f0
    lui $v0, 0x3f00
    mtc1 $v0, $f3
    add.s $f0, $f0, $f3
    addiu $v0, $zero, 0x20
    beq $a1, $v0, space
    nop
    lwc1 $f1, -0x75d4($a0)
    mul.s $f1, $f1, $f3
    lwc1 $f2, 0x7a28($v1)
    add.s $f2, $f2, $f1
    swc1 $f2, 0x7a28($v1)
space:
    j 0x88a2a88
    nop
"""

# The battle cards write names downwards: 0x889B43C(a0 out, a1 in) puts #n after every two-byte character and copies
# one-byte ones (tags) as they are. This replaces the one-byte case: t7 is the byte. Tags are still copied, letters
# get a byte 2 in front.
SPINE = """
    addiu $t6, $zero, 0x23
    beq $t7, $t6, tag
    addiu $t6, $t7, -32
    sltiu $t6, $t6, 95
    beqz $t6, raw
    addiu $t6, $zero, 2
    sb $t6, 0($a0)
    addiu $a0, $a0, 1
raw:
    sb $t7, 0($a0)
    addiu $a0, $a0, 1
    j 0x889b45c
    addiu $a1, $a1, 1
tag:
    sb $t7, 0($a0)
    lbu $t6, 1($a1)
    addiu $a0, $a0, 1
    bne $t6, $v1, rest
    addiu $a1, $a1, 1
    sb $t6, 0($a0)
    addiu $a0, $a0, 1
    j 0x889b45c
    addiu $a1, $a1, 1
rest:
    lbu $t6, 0($a1)
    beqz $t6, out
    addiu $t8, $zero, 0x5d
    sb $t6, 0($a0)
    addiu $a0, $a0, 1
    bne $t6, $t8, rest
    addiu $a1, $a1, 1
out:
    j 0x889b45c
    nop
"""

# The code of the letter to draw, from its first byte and, unless s1 says it has only one, its second.
READ_CODE = """
    lbu $a0, 0($v1)
    bnez $s1, one
    lbu $t1, 1($v1)
    sll $a0, $a0, 8
    addu $a0, $a0, $t1
    nop
one:
    sh $a0, 0x7a20($t0)
"""


class Pool:
    """Room for new data in the freed kanji bitmaps, put together here (`blob`, zeros where nothing was added) and
    written to `start` in one go."""

    def __init__(self, data):
        first, = struct.unpack_from("<I", data, RECORDS + 8 * FREED_GLYPH + 4)
        last, = struct.unpack_from("<I", data, RECORDS + 8 * (GLYPHS - 1) + 4)
        self.start = self.at = BITMAPS + first + -(BITMAPS + first + BASE) % 16
        self.end = BITMAPS + last + 120
        self.blob = bytearray(self.end - self.start)

    def add(self, blob, align=1):
        """File offset of a copy of `blob`."""
        at = self.at + -(self.at + BASE) % align
        if at + len(blob) > self.end:
            raise ValueError(f"the freed kanji are full: {len(blob)} bytes do not fit")
        self.blob[at - self.start:at - self.start + len(blob)] = blob
        self.at = at + len(blob)
        return at

    def left(self):
        return self.end - self.at


def latin(name="latin"):
    """[(code, width, advance, rows)] of a sheet of tools/fontgen.py; rows are 30 lists of 32 bits."""
    sheet = Image.open(FONTS / f"{name}.png").convert("1")
    out = []
    for i, line in enumerate((FONTS / f"{name}.tsv").read_text(encoding="utf-8").splitlines()):
        code, width, advance = line.split("\t")[:3]
        x, y = i % 16 * 32, i // 16 * 30
        out.append((int(code, 16), int(width), int(advance),
                    [[sheet.getpixel((x + c, y + r)) != 0 for c in range(32)] for r in range(30)]))
    return out


def advances():
    """{code: advance in font units} of the English glyphs."""
    return {int(c, 16): int(a) for c, _, a in
            (line.split("\t")[:3] for line in (FONTS / "latin.tsv").read_text(encoding="utf-8").splitlines())}


def fitted(text, scale):
    """(width factor in hundredths, pen steps in units) of `text` after a FIT byte, as EXPAND and the pen do it."""
    table = advances()
    steps = [26 if len(c.encode("cp932")) == 2 else table[ord(c)] for c in text]
    total = sum(steps)
    width = 100 if total <= FIT_UNITS else 100 * FIT_UNITS // total
    return width, sum(int(s * scale * width / 100 + 0.5) for s in steps)


def glyph_index(data, code):
    for i in range(struct.unpack_from("<H", data, FONT + 4)[0]):
        lo, hi, first = struct.unpack_from("<HHI", data, FONT + 0x20 + 8 * i)
        if lo <= code < hi:
            return first + code - lo
    raise ValueError(f"no glyph for {code:x}")


class Records:
    """The font records to write, one per glyph: width, height, u16 bytes, u32 offset of the bitmap. The freed kanji
    show 〓 unless a glyph takes their place."""

    def __init__(self, elf):
        self.elf, self.new = elf, {}

    def set(self, code, *fields):
        index = glyph_index(self.elf, code)
        if index in self.new:
            raise ValueError(f"two glyphs for {code:x}")
        self.new[index] = struct.pack("<BBHI", *fields)

    def write(self, image):
        geta = self.elf[RECORDS + 8 * glyph_index(self.elf, GETA):][:8]
        image.put(RECORDS + 8 * FREED_GLYPH, b"".join(self.new.get(i, geta) for i in range(FREED_GLYPH, GLYPHS)),
                  "freed-kanji-records")
        for i, record in sorted(self.new.items()):
            if i < FREED_GLYPH:
                image.put(RECORDS + 8 * i, record, "letter-record")


def install_font(records, pool):
    for code, width, advance, rows in latin():
        stride = (width + 7) // 8
        bitmap = b"".join(int("".join("01"[bit] for bit in row[:stride * 8]), 2).to_bytes(stride, "big")
                          for row in rows)
        at = pool.add(bitmap)
        if code > 0xFF:
            width = advance + 4      # the game moves the pen by width - 4 after a two-byte character
        records.set(code, width, 30, len(bitmap), at - BITMAPS)


def install_spine(records, pool):
    """The sideways glyphs of the battle cards, and the text each letter expands to: 16 bytes per letter from space."""
    text, small = bytearray(), bytearray()
    for code, _, advance, rows in latin("spine"):
        if any(map(any, rows[-SPINE_DROP:])):
            raise ValueError(f"no room to lower the sideways {chr(code)}")
        rows = [[False] * 32] * SPINE_DROP + rows[:-SPINE_DROP]
        bitmap = b"".join(int("".join("01"[bit] for bit in row[:32]), 2).to_bytes(4, "big") for row in rows)
        kanji = SPINE_CODE + code - 0x20
        records.set(kanji, 30, 30, len(bitmap), pool.add(bitmap) - BITMAPS)
        height = round(advance * SPINE_SCALE)
        for table, h in ((text, height), (small, round(advance * SPINE_SCALE * SPINE_SMALL))):
            table += (kanji.to_bytes(2, "big") + b"#LineH[%02d]#n" % h).ljust(16, b"\0")
    return pool.add(bytes(text), 16), pool.add(bytes(small), 16)


def token(index):
    if not 0 <= index < DIGITS ** 2:
        raise ValueError(f"no token for string {index}")
    return bytes((TOKEN, DIGIT + index // DIGITS, DIGIT + index % DIGITS))


def install(image, strings=(), moved=None):
    """Patches an eboot.Image and returns the pool bytes left. token(i) in any string the game draws then reads as
    strings[i] (raw bytes). `moved` {file offset in eboot_text.MOVED: raw}: strings the code reads from a longer copy
    instead."""
    elf = image.original
    if len(elf) != 0x47A7C4:
        raise ValueError("not the decrypted EBOOT of this game")
    pool, records = Pool(elf), Records(elf)
    if glyph_index(elf, FREED_CODE) != FREED_GLYPH:
        raise ValueError("the font is not laid out as expected")
    install_font(records, pool)

    at = {}
    table = bytearray(b"\x0e" * 256)       # what TextSet used for every one-byte character: 14 units
    for code, advance in advances().items():
        if code < 0x100:
            table[code] = advance
    at["spine"], at["small"] = install_spine(records, pool)
    records.write(image)
    at["shrink"] = pool.add(b"#Scale[0.44]\0", 16)
    at["advance"] = pool.add(bytes(table), 16)
    at["buffer"] = pool.add(bytes(EXPANDED + 16), 64)
    addresses = [pool.add(raw + b"\0") + BASE for raw in strings]
    at["table"] = pool.add(struct.pack(f"<{len(addresses)}I", *addresses), 16)
    image.tokens = at["table"]
    names = {"room": EXPANDED - 1, "limit": SPINE_ROOM + 1, "fit": FIT_UNITS, "over": FIT_UNITS + 1,
             "numerator": 100 * FIT_UNITS}
    for name, off in at.items():
        names[name + "_hi"], names[name + "_lo"] = hi_lo(off + BASE)

    def stub(code):
        addr = pool.at + BASE + -(pool.at + BASE) % 16
        words = assemble(code.format(**names), addr)
        if pool.add(words, 16) + BASE != addr:
            raise ValueError("stub moved")
        image.stubs.append((offset(addr), offset(addr) + len(words)))
        return addr

    expand, advance, spine = stub(EXPAND), stub(ADVANCE), stub(SPINE)
    name_entry.install(image, stub)
    image.code(0x889B4E8,[0xA08F0000, 0x24840001], assemble(f"j {spine}\nnop", 0x889B4E8))
    image.code(0x88A1B5C, [0x0E22907B], assemble(f"jal {expand}", 0x88A1B5C))
    image.code(0x88A285C, [0x14800041], b"\0\0\0\0")   # one-byte letters no longer branch to the HalfFont path
    image.code(0x88A28D0, [0x906A0000, 0x90690001, 0x000A1A00, 0xA5037A20, 0x94E37A20, 0x00691821, 0xA4837A20],
               assemble(READ_CODE, 0x88A28D0))
    image.code(0x88A2A68, [0x44821000, 0x3C0209EA], assemble(f"j {advance}\nnop", 0x88A2A68))
    for off, raw in (moved or {}).items():
        (lui, addiu), (old_hi, old_lo) = eboot_text.MOVED[off], hi_lo(off + BASE)
        hi, lo = hi_lo(pool.add(raw + b"\0") + BASE)
        image.code(lui, [0x3C050000 | old_hi], struct.pack("<I", 0x3C050000 | hi))
        image.code(addiu, [0x24A50000 | old_lo & 0xFFFF], struct.pack("<I", 0x24A50000 | lo & 0xFFFF))
    half = offset(HALF_TABLE)
    for code in range(0x21, 0x7F):    # letters HalfFont lacks (& @ ;...) were never drawn; [ and ] still are not,
        if elf[half + code] == 0xFF and chr(code) not in "[]":     # since the story pages end in a stray ]
            image.put(half + code, b"\0", "engine-patch")
    image.put(pool.start, pool.blob, "pool")
    return pool.left()
