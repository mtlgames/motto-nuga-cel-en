"""STCM2L scripts: parse to instructions and data blocks, write back with every offset relocated.

Layout (docs/re/text.md): a header up to CODE_START_, then instructions `u32 is_call, u32 opcode_or_target,
u32 nparams, u32 length`, nparams x 3 u32, data blocks `u32 type, u32 words, u32 1, u32 size, data`; then
EXPORT_DATA, a table of (36-byte name, u32 offset), and whatever follows it. Offsets are absolute from the start of
the script, so build() moves them all when a block changes length. Parameters from 0xff000000 up are immediates."""
import struct
from dataclasses import dataclass

MARK = b"CODE_START_\0"
EXPORT_MARK = b"EXPORT_DATA\0"
IMMEDIATE = 0xFF000000


@dataclass
class Block:
    offset: int
    kind: int
    words: int
    data: bytes

    def set_string(self, raw):
        """Replace a string block's text (bytes without NUL), NUL padded to the next multiple of 4."""
        self.data = raw + bytes(4 - len(raw) % 4)
        self.words = len(self.data) // 4


@dataclass
class Instruction:
    offset: int
    is_call: int
    opcode: int   # a code offset when is_call
    params: list  # [[u32, u32, u32], ...]
    pad: bytes    # 12 zero bytes between the parameters and the blocks in some instructions, else empty
    blocks: list
    tail: bytes   # zero bytes after the last block

    def size(self):
        blocks = sum(16 + len(b.data) for b in self.blocks)
        return 16 + 12 * len(self.params) + len(self.pad) + blocks + len(self.tail)


@dataclass
class Script:
    head: bytes          # up to and including CODE_START_
    instructions: list
    exports: list        # [(36 bytes of kind and name, target offset)]
    rest: bytes          # after the export table
    end: int             # where the code ended when parsed; jumps may point there

    def build(self):
        code = len(self.head)
        moved, pos = {}, code
        for ins in self.instructions:
            moved[ins.offset] = pos
            at = pos + 16 + 12 * len(ins.params) + len(ins.pad)
            for block in ins.blocks:
                moved[block.offset] = at
                at += 16 + len(block.data)
            pos += ins.size()
        moved[self.end] = pos
        export = pos + len(EXPORT_MARK)

        def relocate(value):
            if value >= IMMEDIATE or value < code:   # immediates, and offsets into the header's global data
                return value
            if value not in moved:
                raise ValueError(f"STCM2L offset {value:#x} points at no instruction or data block")
            return moved[value]

        out = bytearray(self.head)
        struct.pack_into("<II", out, 0x20, export, len(self.exports))
        for ins in self.instructions:
            opcode = relocate(ins.opcode) if ins.is_call else ins.opcode
            out += struct.pack("<4I", ins.is_call, opcode, len(ins.params), ins.size())
            for param in ins.params:
                out += struct.pack("<3I", *map(relocate, param))
            out += ins.pad
            for block in ins.blocks:
                out += struct.pack("<4I", block.kind, block.words, 1, len(block.data)) + block.data
            out += ins.tail
        out += EXPORT_MARK
        for name, target in self.exports:
            out += name + struct.pack("<I", relocate(target))
        return bytes(out + self.rest)


def _block(s, at, limit):
    """The data block at `at`, or None if there is no block header there."""
    if at + 16 > limit:
        return None
    kind, words, one, size = struct.unpack_from("<4I", s, at)
    if one != 1 or at + 16 + size > limit:
        return None
    return Block(at, kind, words, s[at + 16:at + 16 + size])


def parse(s):
    if s[:6] != b"STCM2L":
        raise ValueError("not an STCM2L script")
    export, count = struct.unpack_from("<II", s, 0x20)
    pos = s.index(MARK) + len(MARK)
    head, end = s[:pos], export - len(EXPORT_MARK)
    instructions = []
    while pos < end:
        is_call, opcode, nparams, length = struct.unpack_from("<4I", s, pos)
        if length < 16 + 12 * nparams or pos + length > end:
            raise ValueError(f"STCM2L desync at {pos:#x}")
        params = [list(struct.unpack_from("<3I", s, pos + 16 + 12 * k)) for k in range(nparams)]
        at, limit, blocks, pad = pos + 16 + 12 * nparams, pos + length, [], b""
        if not _block(s, at, limit) and _block(s, at + 12, limit) and not any(s[at:at + 12]):
            pad = s[at:at + 12]
            at += 12
        while found := _block(s, at, limit):
            blocks.append(found)
            at += 16 + len(found.data)
        if any(s[at:limit]):   # an offset hiding here would not be relocated
            raise ValueError(f"STCM2L: unknown data in the instruction at {pos:#x}")
        instructions.append(Instruction(pos, is_call, opcode, params, pad, blocks, s[at:limit]))
        pos = limit
    if s[end:export] != EXPORT_MARK:
        raise ValueError(f"STCM2L: no export table at {end:#x}")
    exports = [(s[e:e + 36], struct.unpack_from("<I", s, e + 36)[0]) for e in range(export, export + 40 * count, 40)]
    return Script(head, instructions, exports, s[export + 40 * count:], end)
