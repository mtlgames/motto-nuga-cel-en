"""The bar of button help cuts each label out of its texture by a table in the ELF (docs/re/debug.md). Nine of the 21
labels come up in no scene, so this holds the English of all of them to the table."""
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import build
import eboot
import gfx
import iso9660

TABLE, COUNT, SHEET = 0x3955C8, 21, "21586d7bc8"


@pytest.mark.skipif(not build.ROM.is_file(), reason="needs the dump in rom/")
def test_every_help_label_lies_inside_what_the_game_cuts_out():
    with open(build.ROM, "rb") as f:
        lba, size = next((l, s) for p, l, s, _ in iso9660.listing(f) if p == build.EBOOT)
        f.seek(lba * 2048)
        elf = eboot.decrypt(f.read(size))
    cuts = [struct.unpack_from("<4i", elf, TABLE + 16 * n) for n in range(COUNT)]
    labels, wrong = 0, []
    for where, box, _, text, style in gfx.rows()[SHEET]:
        if not text:
            continue
        labels += 1
        x, y, w, h = gfx.ink((256, 256), box, text, style)
        u, v, cw, _ = min(cuts, key=lambda c: abs(c[0] - x) + 4 * abs(c[1] - box[1]))
        if x < u or x + w > u + cw:
            wrong.append(f"{where} {text}: ink {x}..{x + w}, cut {u}..{u + cw}")
    assert labels == COUNT and not wrong, wrong
