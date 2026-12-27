"""Name entry in Latin letters (docs/re/engine.md, "Name entry"): patches the decrypted EBOOT.

The game keeps six two-byte cells at 0x99A3E90, three for each of a hero's two names, one character in each. With
these patches a full-width letter, digit or . ' @ key puts its one-byte letter into half a cell, so a name takes
6 letters: a key fills the second half of a half-filled cell, else it starts the cell; backspace takes one letter
off; the finished name is the letters that are there; and the entry opens on the Latin page.

    install(image, stub)     image: eboot.Image; stub(asm) -> address of the assembled code
"""
import eboot

CELLS, CURSOR = 0x3E90, 0x3E88      # offsets from 0x99A0000

KEY = """
    ori $t2, $zero, 0x8260
    subu $t0, $a0, $t2
    sltiu $at, $t0, 26
    bnez $at, got
    addiu $t1, $t0, 0x41
    ori $t2, $zero, 0x8281
    subu $t0, $a0, $t2
    sltiu $at, $t0, 26
    bnez $at, got
    addiu $t1, $t0, 0x61
    ori $t2, $zero, 0x824f
    subu $t0, $a0, $t2
    sltiu $at, $t0, 10
    bnez $at, got
    addiu $t1, $t0, 0x30
    ori $t2, $zero, 0x8144
    beq $a0, $t2, got
    ori $t1, $zero, 0x2e
    ori $t2, $zero, 0x8166
    beq $a0, $t2, got
    ori $t1, $zero, 0x27
    ori $t2, $zero, 0x8197
    beq $a0, $t2, got
    ori $t1, $zero, 0x40
    andi $v0, $a0, 0xff00
    sra $a2, $v0, 8
    j 0x882d424
    nop
got:
    lui $t3, 0x99a
    lh $t4, 0x3e88($t3)
    sll $t4, $t4, 1
    addu $t4, $t3, $t4
    lbu $t5, 0x3e90($t4)
    lbu $t6, 0x3e91($t4)
    beqz $t5, first
    sltiu $at, $t5, 0x80
    beqz $at, first
    nop
    bnez $t6, first
    nop
    sb $t1, 0x3e91($t4)
    jal 0x882e0e0
    nop
    j 0x882d460
    nop
first:
    sb $t1, 0x3e90($t4)
    sb $zero, 0x3e91($t4)
    j 0x882d460
    nop
"""

# Takes the last letter: of the cursor's cell, or, when that is blank, of the cell before it.
BACK = """
    lui $t3, 0x99a
    lh $t7, 0x3e88($t3)
    sll $t4, $t7, 1
    addu $t4, $t3, $t4
    lbu $t5, 0x3e90($t4)
    lbu $t6, 0x3e91($t4)
    addiu $at, $zero, 0x81
    bne $t5, $at, have
    addiu $at, $zero, 0x40
    bne $t6, $at, have
    nop
    blez $t7, done
    addiu $t7, $t7, -1
    sh $t7, 0x3e88($t3)
    addiu $t4, $t4, -2
    lbu $t5, 0x3e90($t4)
    lbu $t6, 0x3e91($t4)
have:
    sltiu $at, $t5, 0x80
    beqz $at, blank
    nop
    beqz $t6, blank
    nop
    sb $zero, 0x3e91($t4)
    j {ret}
    nop
blank:
    addiu $at, $zero, 0x81
    sb $at, 0x3e90($t4)
    addiu $at, $zero, 0x40
    sb $at, 0x3e91($t4)
done:
    j {ret}
    nop
"""

# 0x882E14C(a0 first cell, a1 last cell): the name in those cells, to 0x99A3EA0. Every byte that is there, then the
# full-width blanks at the end taken off.
JOIN = """
    lui $t3, 0x99a
    sw $zero, 0x3ea0($t3)
    sw $zero, 0x3ea4($t3)
    sw $zero, 0x3ea8($t3)
    sw $zero, 0x3eac($t3)
    addiu $t0, $t3, 0x3ea0
    slt $at, $a1, $a0
    bnez $at, end
    move $t1, $a0
cell:
    sll $t4, $t1, 1
    addu $t4, $t3, $t4
    lbu $t5, 0x3e90($t4)
    lbu $t6, 0x3e91($t4)
    beqz $t5, second
    nop
    sb $t5, 0($t0)
    addiu $t0, $t0, 1
second:
    beqz $t6, next
    nop
    sb $t6, 0($t0)
    addiu $t0, $t0, 1
next:
    addiu $t1, $t1, 1
    slt $at, $a1, $t1
    beqz $at, cell
    nop
    addiu $t2, $t3, 0x3ea2
trim:
    sltu $at, $t0, $t2
    bnez $at, end
    nop
    lbu $t5, -2($t0)
    lbu $t6, -1($t0)
    addiu $at, $zero, 0x81
    bne $t5, $at, end
    addiu $at, $zero, 0x40
    bne $t6, $at, end
    nop
    addiu $t0, $t0, -2
    sb $zero, 0($t0)
    b trim
    sb $zero, 1($t0)
end:
    jr $ra
    nop
"""

PAGE_LATIN, PAGE_KANA = 0x3930EC, 0x393084      # file offsets of two key pages, two bytes a key
FORMAL = 0x393160 + 2 * 30                      # file offset of the formal numerals on the numeral page
KEYS = 0x8B969F0                               # the 50 keys of the first page, 32 bytes each
RULER = 0x393DD0                                # file offset of the ward panel's ruler format
ACE = 0x393E5C                                  # file offset of the format of the ace's name on the information panel
TO_LATIN, LEVEL2 = 38, 49                      # the keys 英 and 難


def record(key):
    """File offset of a key's record; its label is 4 bytes in."""
    return KEYS + 32 * key - eboot.BASE


# {file offset of a label install() writes itself: of the label it copies there}
REPLACED = {record(LEVEL2) + 4: record(TO_LATIN) + 4}


def wide(text):
    return "".join(chr(ord(c) - 0x20 + 0xFF00) if "!" <= c <= "~" else c for c in text).encode("cp932")


def install(image, stub):
    by = "name-entry"
    jump = lambda addr: [0x08000000 | (addr >> 2 & 0x3FFFFFF), 0]
    for at, original, code in (
            (0x882D41C, [0x3082FF00, 0x00023203], KEY),
            (0x882D3BC, [0x3C02099A, 0x84433E88], BACK.replace("{ret}", "0x882d460")),
            (0x882D548, [0x3C02099A, 0x84433E88], BACK.replace("{ret}", "0x882d5a4")),
            (0x882E14C, [0x3C06099A, 0x00003821], JOIN)):
        image.code(at, original, b"".join(w.to_bytes(4, "little") for w in jump(stub(code))))
    # the entry opens on page 2, Latin: v1 still holds 0x99A0000, so its reload can load the page number instead
    image.code(0x882E258, [0x3C03099A, 0xA4603EBC], bytes.fromhex("02000424") + bytes.fromhex("bc3e64a4"))
    # after a character the game goes back to the kana page (page 0). From the Latin and numeral pages (2, 3) it now
    # goes to the Latin one: page = s0 & 2, in place of 0
    image.code(0x882E648, [0x3C02099A, 0xA4403EBC], bytes.fromhex("02000432") + bytes.fromhex("bc3e64a4"))
    # capitals first: each row of ten then holds one kind of letter but the third
    small, marks, capitals = "abcdefghijklmnopqrstuvwxyz", "．・’＠", "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    image.put(PAGE_LATIN, wide(capitals) + marks.encode("cp932") + wide(small), by,
              wide(small) + marks.encode("cp932") + wide(capitals))
    # the selectors on the kana page, in letters; the level-2 kanji are gone (their bitmaps hold the English), so
    # that key leads to the Latin page too
    kana = image.original[PAGE_KANA:PAGE_LATIN - 4]
    for old, new in (("英", "Ａ"), ("数", "１"), ("記", "☆"), ("難", "　")):
        image.put(PAGE_KANA + kana.index(old.encode("cp932")), new.encode("cp932"), by)
    # the last two rows of the numeral page: 肆佰阡萬 are level-2 kanji too and would show 〓
    image.put(FORMAL, "壱弐参伍陸漆捌玖拾零！？＆＋".encode("cp932"), by, "壱弐参肆伍陸漆捌玖拾佰阡萬零".encode("cp932"))
    # the ruler of a ward the hero holds: the two names, which the Japanese joins with nothing between
    # Byte 3 (engine.FIT) before them narrows the pair to the panel when it is wider.
    old = b"#Speed[0]#Scale[0.9]#Style[1]%s%s"
    image.put(RULER, old.replace(b"%s%s", b"\x03%s %s") + b"\0", by, old + b"\0\0\0")
    # the ace on the information panel, a hero or any ally: x = 394 - 14 * letters fits the original's half-width
    # letters only. Now 380 - 12 * letters (sll 1, addu, li, sll 2) at scale 0.8
    image.code(0x883D9E4, [0x000510C0, 0x00451023], bytes.fromhex("40100500") + bytes.fromhex("21104500"))
    image.code(0x883D9F0, [0x2403018A, 0x00021040], bytes.fromhex("7c010324") + bytes.fromhex("80100200"))
    old = b"#Speed[0]#Scale[1.0]#Pos[%d,242]%s"
    image.put(ACE, old.replace(b"1.0", b"0.8"), by, old)
    # the key's record with the English label text.py gave it, so text.py leaves the label it replaces alone
    image.put(record(LEVEL2), bytes(image.data[record(TO_LATIN):record(TO_LATIN) + 32]), by)
