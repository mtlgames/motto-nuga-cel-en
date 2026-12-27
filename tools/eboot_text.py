"""The text slots of the decrypted EBOOT: NUL-terminated cp932 strings in three data ranges (docs/re/text.md).
usage: python -X utf8 tools/eboot_text.py ELF   lists them (file offset, slot bytes, string)"""
import re
import struct
import sys

# [start, end): save-data messages; menus, battle and field messages; battle screen labels
RANGES = ((0x371A00, 0x3735F0), (0x392700, 0x398E00), (0x477000, 0x47A300))
# Japanese that stays as it is, inside those ranges. (start, end, why)
SKIP = (
    (0x3927F0, 0x392818, "developer error message"),
    (0x392A48, 0x392F08, "name-entry charset rows"),
    (0x392F48, 0x393068, "name-entry charset rows"),
    (0x393084, 0x3931BC, "name-entry charsets (kana, Latin, numeral grids)"),
    (0x39307C, 0x393084, "bytes between the charset rows"),
    (0x3942BC, 0x394330, "developer list of endings, tab separated"),
    (0x397FF8, 0x398000, "area effect key in a pointer table of effect file names (guess)"),
    (0x398700, 0x398D00, "developer error messages"),
    (0x398D6C, 0x398DA0, "digit glyphs the number drawing code looks up"),
)
# slots the game copies into the save file's own title and details, which the PSP menu shows: no engine tokens there
FIRMWARE = ((0x371AFC, 0x371E34), (0x373470, 0x373488), (0x392720, 0x392788))
# firmware strings whose English needs more than the slot: offset -> the lui and addiu that build its address in $a1.
# engine.install() points them at a copy, at most MOVED_ROOM bytes long.
MOVED = {0x392768: (0x882792C, 0x8827934)}
MOVED_ROOM = 63
# strings without words that need another place in the narrower font: offset -> (original, new). The slash between HP and
# full HP in the battle's bottom bar is drawn at a fixed spot and lay on the last digit.
PLACED = {0x479578: (b"#Speed[0]#Color[7]/", b"#Speed[0]#Color[7] /")}
# kana, kanji, full-width letters and ？ (the unknown-speaker name); a lone space, digit or symbol is no text
JAPANESE = re.compile("[぀-ヿ一-鿿Ａ-Ｚａ-ｚ？]")
NOT_TEXT = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f｡-ﾟ\ue000-\uf8ff]")


def firmware(at):
    return any(a <= at < b for a, b in FIRMWARE)


def slots(elf):
    """Yield (file offset, slot bytes, raw string). The slot runs to the next non-zero byte: the room a longer
    string has in place. Strings start on a word; pointer and float words in front of one are skipped."""
    seg = struct.unpack_from("<8I", elf, struct.unpack_from("<I", elf, 28)[0])
    base = seg[2]

    def is_pointer(at):
        return base <= struct.unpack_from("<I", elf, at)[0] < base + 0x800000

    for lo, hi in RANGES:
        pos = lo
        while pos < hi:
            if not elf[pos]:
                pos += 1
                continue
            stop = elf.index(b"\0", pos)
            start = pos + (-pos % 4)
            while start + 4 <= stop and is_pointer(start):
                start += 4
            pos = stop + 1
            if start >= stop:
                continue
            raw = elf[start:stop]
            try:
                text = raw.decode("cp932")
            except UnicodeDecodeError:
                continue
            if not JAPANESE.search(text) or NOT_TEXT.search(text):
                continue
            if any(a <= start < b for a, b, _ in SKIP):
                continue
            end = stop
            while end < len(elf) and not elf[end]:
                end += 1
            yield start, end - start, raw


if __name__ == "__main__":
    for off, size, raw in slots(open(sys.argv[1], "rb").read()):
        print(f"{off:x}\t{size}\t{raw.decode('cp932')!r}")
