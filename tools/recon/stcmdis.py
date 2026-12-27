"""Disassemble the STCM2L script inside a member of 01_Minku_gz.uni.
usage: python -X utf8 tools/recon/stcmdis.py MEMBER_ID [FIRST_EXPORT]
One instruction per line: offset, opcode (or CALL label), parameters, then any strings in its data blocks."""
import gzip
import struct
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import uni

ARCHIVE = "work/disc/PSP_GAME/USRDIR/Data/01_Minku_gz.uni"


def script(member):
    for ident, _, blob in uni.members(ARCHIVE):
        if ident == member:
            data = gzip.decompress(blob) if blob[:2] == b"\x1f\x8b" else blob
            return data[data.index(b"STCM2L"):]
    raise SystemExit(f"no member {member}")


def walk(s):
    """Yield (offset, is_call, opcode_or_target, params, data bytes)."""
    export = struct.unpack_from("<I", s, 0x20)[0]
    o = s.index(b"CODE_START_") + 12
    while o < export - 12:
        call, op, n, length = struct.unpack_from("<4I", s, o)
        if length < 16 or o + length > len(s):
            raise SystemExit(f"desync at {o:#x}")
        params = [struct.unpack_from("<3I", s, o + 16 + 12 * k) for k in range(n)]
        yield o, call, op, params, s[o + 16 + 12 * n:o + length]
        o += length


def exports(s):
    """{offset: name} of the export table: u32 kind, 32-byte name, u32 offset."""
    o, out = struct.unpack_from("<I", s, 0x20)[0], {}
    while o + 40 <= len(s):
        name = s[o + 4:o + 36].split(b"\0")[0].decode("cp932", "replace")
        if not name:
            break
        out[struct.unpack_from("<I", s, o + 36)[0]] = name
        o += 40
    return out


def blocks(data):
    p = 0
    while p + 16 <= len(data):
        kind, words, one, size = struct.unpack_from("<4I", data, p)
        if one != 1 or p + 16 + size > len(data):
            break
        yield kind, data[p + 16:p + 16 + size]
        p += 16 + size


def show(value):
    if value == 0xFF000000:
        return "-"
    return f"{value:x}" if value < 0xFF000000 else f"R{value & 0xFFFFFF:x}"


def main(member):
    s = script(member)
    names = exports(s)
    for o, call, op, params, data in walk(s):
        if o in names:
            print(f"--- {names[o]}")
        args = " ".join("(" + ",".join(show(v) for v in p) + ")" for p in params)
        texts = []
        for _, raw in blocks(data):
            text = raw.split(b"\0")[0]
            if len(raw) == 4:
                texts.append(str(struct.unpack("<i", raw)[0]))
            elif text:
                texts.append(repr(text.decode("cp932", "replace")))
        what = f"CALL {names.get(op, hex(op))}" if call else f"op {op:#x}"
        print(f"{o:06x} {what:24} {args} {' '.join(texts)}")


if __name__ == "__main__":
    main(int(sys.argv[1]))
