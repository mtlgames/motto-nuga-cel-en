"""List the library imports of the decrypted EBOOT with their call stubs, and who calls each one.
usage: python -X utf8 tools/recon/imports.py [LIBRARY] [--callers]   (LIBRARY: part of a name, e.g. sceLibFont)"""
import struct
import sys

import xref


def cstr(addr):
    o = xref.off(addr)
    return xref.e[o:xref.e.index(b"\0", o)].decode("ascii", "replace")


def libraries():
    """Yield (name, [(nid, stub address)]), found through the module info's import table."""
    at = xref.e.find(b"sceLibFont\0")
    if at < 0:
        raise SystemExit("no sceLibFont in this ELF")
    # sceModuleInfo: attr/version u32, name[28], gp, ent_top, ent_end, stub_top, stub_end
    paddr = struct.unpack_from("<8I", xref.e, struct.unpack_from("<I", xref.e, 28)[0])[3] & 0x7FFFFFFF
    top, end = struct.unpack_from("<II", xref.e, paddr + 44)
    while top < end:
        name, _, size, _, count, nids, stubs = struct.unpack_from("<IIBBHII", xref.e, xref.off(top))
        yield cstr(name), [(xref.word(nids + 4 * i), stubs + 8 * i) for i in range(count)]
        top += size * 4


if __name__ == "__main__":
    wanted = next((a for a in sys.argv[1:] if not a.startswith("--")), "")
    for library, functions in libraries():
        if wanted not in library:
            continue
        print(library)
        callers = {}
        if "--callers" in sys.argv:
            for target, at in xref.refs({s for _, s in functions}):
                callers.setdefault(target, []).append(f"{at:08x}")
        for nid, stub in functions:
            print(f"  {nid:08x}  {stub:08x}  {' '.join(callers.get(stub, []))}")
