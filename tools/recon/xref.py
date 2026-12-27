"""Find code and data that refer to addresses in the decrypted EBOOT, and disassemble around them.
usage: python -X utf8 tools/recon/xref.py ADDR.. [--dis N]   (ADDR: hex vaddr, or f:HEX for a file offset)
       python -X utf8 tools/recon/xref.py --range ADDR N       (disassemble N instructions)"""
import struct
import sys

import capstone

ELF = "work/re/EBOOT.ELF"
e = open(ELF, "rb").read()
_ph = struct.unpack_from("<8I", e, struct.unpack_from("<I", e, 28)[0])
OFF0, VA0, FSZ = _ph[1], _ph[2], _ph[4]


def va(off):
    return off - OFF0 + VA0


def off(addr):
    return addr - VA0 + OFF0


def word(addr):
    return struct.unpack_from("<I", e, off(addr))[0]


def refs(targets):
    """Yield (target, address) for lui+addiu/ori/load pairs, jal calls and plain data words."""
    hi = {}
    for a in range(VA0, VA0 + FSZ - 3, 4):
        w = word(a)
        op, rs, rt, imm = w >> 26, (w >> 21) & 31, (w >> 16) & 31, w & 0xFFFF
        if op == 15:
            hi[rt] = imm << 16
            continue
        if rs in hi and (op in (9, 13) or 32 <= op <= 43):
            v = hi[rs] | imm if op == 13 else (hi[rs] + imm - (0x10000 if imm & 0x8000 else 0)) & 0xFFFFFFFF
            if v in targets:
                yield v, a
        if op == 3 and (0x08800000 | ((w & 0x3FFFFFF) << 2)) in targets:
            yield 0x08800000 | ((w & 0x3FFFFFF) << 2), a
        if w in targets:
            yield w, a


def dis(addr, n):
    md = capstone.Cs(capstone.CS_ARCH_MIPS, capstone.CS_MODE_MIPS32)
    for a in range(addr, addr + 4 * n, 4):
        ins = next(md.disasm(e[off(a):off(a) + 4], a), None)
        print(f"{a:08x}  {word(a):08x}  " + (f"{ins.mnemonic} {ins.op_str}" if ins else "?"))


def main(argv):
    if argv[0] == "--range":
        dis(int(argv[1], 16), int(argv[2]))
        return
    n = 0
    if "--dis" in argv:
        i = argv.index("--dis")
        n = int(argv[i + 1])
        argv = argv[:i] + argv[i + 2:]
    targets = {va(int(a[2:], 16)) if a.startswith("f:") else int(a, 16) for a in argv}
    for t, a in refs(targets):
        print(f"ref {t:08x} at {a:08x}")
        if n:
            dis(a - 4 * n, 2 * n)


if __name__ == "__main__":
    main(sys.argv[1:])
