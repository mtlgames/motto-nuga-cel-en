"""Build the English ISO: python -X utf8 tools/build.py [--out FILE]

Reads the dump named in rom.sha1 (checked first), swaps in every file replacements() returns, writes build/nugacel_en.iso.
"""
import argparse
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))
import check_rom
import iso9660

ROOT = Path(__file__).resolve().parents[1]
ROM = ROOT / "rom" / "Motto Nuga Cel.iso"
OUT = ROOT / "build" / "nugacel_en.iso"


def replacements():
    """{path on disc: new bytes}. Empty until the insert phase."""
    return {}


def build(out=OUT):
    check_rom.check()
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    iso9660.patch(str(ROM), str(out), replacements())
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default=OUT)
    path = build(ap.parse_args().out)
    print(f"built {path} ({path.stat().st_size} bytes)")
