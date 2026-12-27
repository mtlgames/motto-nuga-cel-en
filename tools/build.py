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
PIC1 = "/PSP_GAME/PIC1.PNG"


def replacements(edit=None, patch_elf=None, patch_sfo=None, patch_pic=None, log=None):
    """{path on disc: new bytes} for every archive and the EBOOT, each one rebuilt from its parts.

    edit(archive name, path, leaf) returns new bytes for a leaf or None (path: member id, then CLC2 ids and
    CL3L names); patch_elf(elf) returns the patched ELF; patch_sfo(data) the patched PARAM.SFO; patch_pic(data) the
    patched PIC1.PNG. The ELF's member table follows the rebuilt archives."""
    out, layouts = {}, {}
    was, now = {}, {}   # (archive number, member id): gzip stream, for the ELF's own copies
    with open(ROM, "rb") as f:
        files = {path: (lba, size) for path, lba, size, _ in iso9660.listing(f)}

        def read(path):
            lba, size = files[path]
            f.seek(lba * 2048)
            return f.read(size)

        original = read(EBOOT)
        elf = eboot.decrypt(original)
        copied = {}
        for _, number, ident, _ in eboot.embedded(elf):
            copied.setdefault(number, set()).add(ident)
        for path in sorted(p for p in files if p.endswith(".uni")):
            data = read(path)
            name = path.rsplit("/", 1)[1]
            hook = (lambda p, leaf, name=name: edit(name, p, leaf)) if edit else None
            members = uni.split(data)
            new = {i: containers.repack(blob, hook, (i,)) for i, blob in members.items()}
            out[path] = uni.rebuild(data, new)
            for i in copied.get(int(name[:2]), ()):
                for streams, blob in ((was, members[i]), (now, new[i])):
                    streams[int(name[:2]), i] = blob[:containers.gunzip(blob)[1]]
            layouts[name] = [uni.table(d[:0xA000], 0xA000) for d in (data, out[path])]
        if patch_sfo:
            out[SFO] = patch_sfo(read(SFO))
        if patch_pic:
            out[PIC1] = patch_pic(read(PIC1))
    for name, (old, new) in layouts.items():
        elf = eboot.set_layout(elf, name, old, new, log)
    elf = eboot.set_copies(elf, was, now, log)
    elf = patch_elf(elf) if patch_elf else elf
    out[EBOOT] = eboot.pack(original, elf)
    if log:
        log.built = log.text(eboot.decrypt(original), elf)
    return out


def writes_of(iso):
    """Where build() leaves the ELF writes of the image `iso`."""
    return Path(f"{iso}.writes")


def build(out=OUT, edit=None, patch_elf=None, patch_sfo=None, patch_pic=None, files=None, log=None):
    """`files` {path on disc: bytes}: whole files that change beside the archives (the movies)."""
    check_rom.check()
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    iso9660.patch(str(ROM), str(out), replacements(edit, patch_elf, patch_sfo, patch_pic, log) | (files or {}))
    if log:
        writes_of(out).write_text(log.built, encoding="utf-8", newline="\n")
    return out


def both(first, second):
    """One edit() that runs `second` on what `first` made of the leaf."""
    def edit(name, path, leaf):
        new = first(name, path, leaf)
        return second(name, path, new or leaf) or new
    return edit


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
    import gfx
    import movies
    import pic1
    log = eboot.Log()
    edit, patch_elf, patch_sfo = text.apply(english, english=True, log=log)
    draw, todo, done = gfx.editor()
    path = build(args.out or OUT, both(edit, draw), patch_elf, patch_sfo, pic1.redraw, movies.patches(), log)
    if left := sorted(set(todo) - set(done)):
        sys.exit(f"graphics in gfx/ that are in no archive: {left}")
    print(f"built {path} ({path.stat().st_size} bytes, {len(english)} strings and {len(done)} textures in English)")
