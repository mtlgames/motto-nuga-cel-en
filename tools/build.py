"""Build the English ISO: python -X utf8 tools/build.py [--out FILE] [--identity] [--text TSV]

Reads the dump named in rom.sha1 (checked first), takes every archive and the EBOOT apart, writes them back with the
edits and puts them in build/nugacel_en.iso.

--identity builds with no edits and fails unless the image is byte-identical to the dump.
"""
import argparse
import hashlib
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))
import check_rom
import containers
import eboot
import iso9660
import uni

ROOT = Path(__file__).resolve().parents[1]
ROM = ROOT / "rom" / "Motto Nuga Cel.iso"
OUT = ROOT / "build" / "nugacel_en.iso"
EBOOT = "/PSP_GAME/SYSDIR/EBOOT.BIN"
SFO = "/PSP_GAME/PARAM.SFO"


def replacements(edit=None, patch_elf=None, patch_sfo=None):
    """{path on disc: new bytes} for every archive and the EBOOT, each one rebuilt from its parts.

    edit(archive name, path, leaf) returns new bytes for a leaf or None (path: member id, then CLC2 ids and
    CL3L names); patch_elf(elf) returns the patched ELF; patch_sfo(data) the patched PARAM.SFO. The ELF's member
    table follows the rebuilt archives."""
    out, layouts = {}, {}
    with open(ROM, "rb") as f:
        files = {path: (lba, size) for path, lba, size, _ in iso9660.listing(f)}

        def read(path):
            lba, size = files[path]
            f.seek(lba * 2048)
            return f.read(size)

        for path in sorted(p for p in files if p.endswith(".uni")):
            data = read(path)
            name = path.rsplit("/", 1)[1]
            hook = (lambda p, leaf, name=name: edit(name, p, leaf)) if edit else None
            out[path] = uni.rebuild(data, {i: containers.repack(blob, hook, (i,))
                                           for i, blob in uni.split(data).items()})
            layouts[name] = [uni.table(d[:0xA000], 0xA000) for d in (data, out[path])]
        original = read(EBOOT)
        if patch_sfo:
            out[SFO] = patch_sfo(read(SFO))
    elf = eboot.decrypt(original)
    for name, (old, new) in layouts.items():
        elf = eboot.set_layout(elf, name, old, new)
    out[EBOOT] = eboot.pack(original, patch_elf(elf) if patch_elf else elf)
    return out


def build(out=OUT, edit=None, patch_elf=None, patch_sfo=None):
    check_rom.check()
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    iso9660.patch(str(ROM), str(out), replacements(edit, patch_elf, patch_sfo))
    return out


def sha1(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha1").hexdigest()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out")
    ap.add_argument("--identity", action="store_true")
    ap.add_argument("--text", help="lines of id<TAB>text used instead of the English in script/ (QA builds)")
    args = ap.parse_args()
    if args.identity:
        path = build(args.out or ROOT / "work" / "identity.iso")
        same = sha1(path) == sha1(ROM)
        path.unlink()
        sys.exit(print("identity build: byte-identical to the dump") if same else "identity build: DIFFERS from the dump")
    import text   # text.py imports this module, so only the command line pulls it in
    if args.text:
        lines = Path(args.text).read_text(encoding="utf-8").splitlines()
        english = dict(line.split("\t") for line in lines if line)
    else:
        english = text.english()
    path = build(args.out or OUT, *text.apply(english, english=True))
    print(f"built {path} ({path.stat().st_size} bytes, {len(english)} strings in English)")
