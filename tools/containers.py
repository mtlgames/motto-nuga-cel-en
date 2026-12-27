"""The containers inside a .uni member (docs/re/uni.md): gzip, CLC2, CL3L, and STCM2L scripts as leaves.

repack(blob, edit) takes a member apart and writes it back. Every container and script is rebuilt by its writer;
only a gzip stream whose contents did not change keeps its original bytes (the game's compressor is not zlib)."""
import struct
import zlib

import stcm2l

CL3_ENTRY = 0x230
CL3_ALIGN = 0x40


def align(n, to):
    return -(-n // to) * to


def gunzip(blob):
    """(plain, stored length of the gzip stream); the rest of the member must be zero padding."""
    z = zlib.decompressobj(31)
    parts, at = [], 0
    while not z.eof:
        if at >= len(blob):
            raise ValueError("truncated gzip member")
        parts.append(z.decompress(blob[at:at + 65536]))
        at += 65536
    end = min(at, len(blob)) - len(z.unused_data)
    if any(blob[end:]):
        raise ValueError("data after the gzip stream")
    return b"".join(parts), end


def gzip_like(stored, plain):
    """A new gzip stream for `plain` under the header (name, time) of the original one."""
    if stored[3] != 8:   # only FNAME is set on this disc
        raise ValueError(f"gzip flags {stored[3]:#x}")
    header = stored[:stored.index(0, 10) + 1]
    z = zlib.compressobj(9, zlib.DEFLATED, -15)
    body = z.compress(plain) + z.flush()
    return header + body + struct.pack("<II", zlib.crc32(plain), len(plain) & 0xFFFFFFFF)


def clc2_split(b):
    """[(id, bytes)] of a CLC2 container."""
    count = struct.unpack_from("<I", b, 4)[0]
    kids = []
    for i in range(count):
        ident, off, size = struct.unpack_from("<III", b, 8 + 12 * i)
        if off + size > len(b):
            raise ValueError(f"CLC2 child {ident} runs past the end")
        kids.append((ident, b[off:off + size]))
    return kids


def clc2_join(kids):
    """Children on 16-byte boundaries, the end padded to 16."""
    out = bytearray(b"CLC2" + struct.pack("<I", len(kids)) + bytes(12 * len(kids)))
    for i, (ident, blob) in enumerate(kids):
        out += bytes(align(len(out), 16) - len(out))
        struct.pack_into("<III", out, 8 + 12 * i, ident, len(out), len(blob))
        out += blob
    return bytes(out + bytes(align(len(out), 16) - len(out)))


def _cl3_section(b):
    count, offset = struct.unpack_from("<II", b, 0xC)
    if b[:4] != b"CL3L" or count != 1:
        raise ValueError(f"CL3L with {count} sections")
    files, _, data = struct.unpack_from("<III", b, offset + 32)
    return offset, files, data


def cl3_split(b):
    """[(name, bytes)] of a CL3L archive's one FILE_COLLECTION."""
    _, files, data = _cl3_section(b)
    kids = []
    for i in range(files):
        entry = data + i * CL3_ENTRY
        name = b[entry:entry + 0x200].split(b"\0")[0]
        _, off, size = struct.unpack_from("<III", b, entry + 0x200)
        kids.append((name, b[data + off:data + off + size]))
    return kids


def cl3_join(original, kids):
    """`original` with its files replaced by `kids` (same names, same order), offsets and sizes rewritten."""
    section, files, data = _cl3_section(original)
    if [n for n, _ in kids] != [n for n, _ in cl3_split(original)]:
        raise ValueError("CL3L files must keep their names and order")
    out = bytearray(original[:data + files * CL3_ENTRY])
    for i, (_, blob) in enumerate(kids):
        out += bytes(align(len(out), CL3_ALIGN) - len(out))
        struct.pack_into("<II", out, data + i * CL3_ENTRY + 0x204, len(out) - data, len(blob))
        out += blob
    out += bytes(align(len(out), CL3_ALIGN) - len(out))
    struct.pack_into("<I", out, section + 36, len(out) - data)
    return bytes(out)


def repack(blob, edit=None, path=()):
    """Rebuild `blob` from its parts. edit(path, leaf) returns new bytes for a leaf, or None to keep it;
    path holds the CLC2 ids and CL3L names leading to the leaf."""
    if blob[:2] == b"\x1f\x8b":
        plain, end = gunzip(blob)
        new = repack(plain, edit, path)
        return blob if new == plain else gzip_like(blob[:end], new)
    if blob[:4] == b"CLC2":
        return clc2_join([(i, repack(kid, edit, path + (i,))) for i, kid in clc2_split(blob)])
    if blob[:4] == b"CL3L":
        return cl3_join(blob, [(n, repack(kid, edit, path + (n,))) for n, kid in cl3_split(blob)])
    new = edit(path, blob) if edit else None
    leaf = blob if new is None else new
    if leaf[:6] == b"STCM2L":
        return stcm2l.parse(leaf).build()
    return leaf


def leaves(blob, path=()):
    """Yield (path, bytes) for every leaf, containers and gzip opened."""
    if blob[:2] == b"\x1f\x8b":
        yield from leaves(gunzip(blob)[0], path)
    elif blob[:4] == b"CLC2":
        for ident, kid in clc2_split(blob):
            yield from leaves(kid, path + (ident,))
    elif blob[:4] == b"CL3L":
        for name, kid in cl3_split(blob):
            yield from leaves(kid, path + (name,))
    else:
        yield path, blob
