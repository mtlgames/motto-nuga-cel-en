"""The game's .uni archives: a header table of (u16 id, u16 sectors) pairs, then the members on 2048-byte sectors.
usage: python -X utf8 tools/uni.py probe FILE..."""
import struct
import sys

SECTOR = 2048


def table(d, limit):
    """Raw (id, sectors) pairs up to the first all-zero-sectors pair."""
    out = []
    for i in range(0, limit, 4):
        ident, n = struct.unpack_from("<HH", d, i)
        if not n:
            if not any(d[i:limit]):
                break
        out.append((ident, n))
    return out


def members(path):
    """Yield (id, offset, bytes) for each entry, reading one entry at a time."""
    with open(path, "rb") as f:
        head = f.read(0xA000)
        off = 0xA000
        for ident, n in table(head, 0xA000):
            f.seek(off)
            yield ident, off, f.read(n * SECTOR)
            off += n * SECTOR


def probe(path):
    d = open(path, "rb").read()
    total = len(d) // SECTOR
    first = next((i for i in range(SECTOR, len(d), SECTOR) if d[i:i + 2] == b"\x1f\x8b"), None)
    nz = next((i for i in range(SECTOR, len(d), SECTOR) if any(d[i:i + 16])), None)
    t = table(d, first or nz or SECTOR)
    s = sum(n for _, n in t)
    print(f"{path}: {total} sectors, first gzip {first and hex(first)}, first data {nz and hex(nz)}, "
          f"{len(t)} entries, sum {s}, ids {t[0][0]}..{t[-1][0]}, header sectors {total - s}")


if __name__ == "__main__":
    for p in sys.argv[2:]:
        probe(p)
