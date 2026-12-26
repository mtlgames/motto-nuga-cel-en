"""List the sections of the decrypted EBOOT and every NUL-terminated Shift-JIS string with Japanese in it.
usage: python -X utf8 tools/recon/elfscan.py ELF OUT.tsv   (file offset, vaddr, slot bytes, string)"""
import re
import struct
import sys


def segments(d):
    phoff = struct.unpack_from("<I", d, 28)[0]
    return [struct.unpack_from("<8I", d, phoff + 32 * i) for i in range(struct.unpack_from("<H", d, 44)[0])]


def sections(d):
    shoff = struct.unpack_from("<I", d, 32)[0]
    shn, shs = struct.unpack_from("<HH", d, 48)
    secs = [struct.unpack_from("<10I", d, shoff + 40 * i) for i in range(shn)]
    names = secs[shs][4]
    return [(d[names + s[0]:d.index(b"\0", names + s[0])].decode(), s[3], s[4], s[5]) for s in secs]


def main(path, out):
    d = open(path, "rb").read()
    for p in segments(d):
        print("PH", [hex(x) for x in p])
    for name, addr, off, size in sections(d):
        print(f"{name:20} vaddr {addr:08x} off {off:07x} size {size:07x}")
    _, off0, va0 = segments(d)[0][:3]
    rows = []
    for m in re.finditer(rb"[^\x00]+", d):
        try:
            t = m.group().decode("cp932")
        except UnicodeDecodeError:
            continue
        if len(re.findall("[぀-ヿ一-鿿]", t)) >= 2:
            end = m.end()
            while end < len(d) and d[end] == 0:
                end += 1
            rows.append(f"{m.start():x}\t{m.start() - off0 + va0:x}\t{end - m.start()}\t{t!r}\n")
    open(out, "w", encoding="utf-8").write("".join(rows))
    print(len(rows), "strings")


if __name__ == "__main__":
    main(*sys.argv[1:])
