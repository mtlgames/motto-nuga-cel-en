"""Inventory one .uni archive: every leaf (gunzipped, CLC2 containers walked) by magic, with Japanese string counts.
usage: python -X utf8 tools/recon/scan_uni.py NAME.uni  -> work/re/scan/NAME.tsv (id, path, magic, size, jp strings, chars)
Run one process per archive; members are read one at a time."""
import collections
import re
import struct
import sys
import zlib
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
import uni

SJIS = re.compile(rb"(?:[\x81-\x9f\xe0-\xea][\x40-\x7e\x80-\xfc]|[\x20-\x7e\n]){4,}")
KANA = re.compile("[぀-ヿ]")


def gunzip_all(b):
    """Every gzip member laid end to end (aligned, zero padded)."""
    out, pos = [], 0
    while b[pos:pos + 2] == b"\x1f\x8b":
        z = zlib.decompressobj(31)
        parts, i = [], pos
        while not z.eof and i < len(b):
            parts.append(z.decompress(b[i:i + 65536]))
            i += 65536
        out.append(b"".join(parts))
        pos = min(i, len(b)) - len(z.unused_data)
        nxt = b.find(b"\x1f\x8b\x08", pos, pos + 4096)
        if nxt < 0 or any(b[pos:nxt]):
            break
        pos = nxt
    return out


def clc2(b):
    count = struct.unpack_from("<I", b, 4)[0]
    if not 0 < count < 100000 or 8 + 12 * count > len(b):
        return None
    ents = [struct.unpack_from("<III", b, 8 + 12 * i) for i in range(count)]
    if any(o + s > len(b) for _, o, s in ents):
        return None
    return [(i, b[o:o + s]) for i, o, s in ents]


def leaves(b, path):
    if b[:4] == b"CLC2" and (kids := clc2(b)) is not None:
        for cid, sub in kids:
            yield from leaves(sub, f"{path}/{cid}")
    else:
        yield path, b


def main(name):
    src = Path("work/disc/PSP_GAME/USRDIR/Data") / name
    out = Path("work/re/scan")
    out.mkdir(parents=True, exist_ok=True)
    magics = collections.Counter()
    with open(out / (name + ".tsv"), "w", encoding="utf-8") as f:
        for ident, off, b in uni.members(str(src)):
            blobs = gunzip_all(b) if b[:2] == b"\x1f\x8b" else [b]
            for gi, blob in enumerate(blobs):
                for path, leaf in leaves(blob, f"{gi}"):
                    magic = leaf[:4].decode("latin1")
                    magic = magic if magic.isascii() and magic.isprintable() else leaf[:4].hex()
                    magics[magic] += 1
                    n = chars = 0
                    sample = ""
                    if magic not in ("ART2",):
                        for m in SJIS.finditer(leaf):
                            try:
                                t = m.group().decode("cp932")
                            except UnicodeDecodeError:
                                continue
                            if len(KANA.findall(t)) >= 3:
                                n += 1
                                chars += len(t)
                                sample = sample or t[:40].replace("\n", " ").replace("\t", " ")
                    f.write(f"{ident}\t{path}\t{magic}\t{len(leaf)}\t{n}\t{chars}\t{sample}\n")
    print(name, magics.most_common(12))


if __name__ == "__main__":
    main(sys.argv[1])
