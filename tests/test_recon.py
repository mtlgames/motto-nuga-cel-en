"""The format facts in docs/re/, checked against the dump. Skips without it."""
import struct
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import art2
import uni

DATA = ROOT / "work" / "disc" / "PSP_GAME" / "USRDIR" / "Data"
pytestmark = pytest.mark.skipif(not DATA.is_dir(), reason="needs work/disc (tools/iso9660.py x)")


@pytest.mark.parametrize("path", sorted(DATA.glob("*.uni")), ids=lambda p: p.name)
def test_uni_header_covers_the_file(path):
    with open(path, "rb") as f:
        head = f.read(0xA000)
    assert 0xA000 + sum(n for _, n in uni.table(head, 0xA000)) * uni.SECTOR == path.stat().st_size


def test_event_scripts_walk_to_the_export_table():
    scripts = 0
    for _, _, member in uni.members(str(DATA / "05_Event.uni")):
        assert member[:4] == b"CLC2"
        _, offset, size = struct.unpack_from("<III", member, 8)
        script = member[offset:offset + size]
        assert script.startswith(b"STCM2L")
        export = struct.unpack_from("<I", script, 0x20)[0]
        at = script.index(b"CODE_START_") + 12
        while at < export - 12:
            length = struct.unpack_from("<I", script, at + 12)[0]
            assert length >= 16
            at += length
        assert at == export - 12
        scripts += 1
    assert scripts == 239


def test_art2_decodes():
    pixels = bytes([1, 0, 0, 1])
    palette = bytes([0, 0, 0, 0, 255, 0, 0, 255]) + bytes(254 * 4)
    image = art2.decode(struct.pack("<4sIII16s", b"ART2", 8, 2, 2, b"t") + pixels + palette)
    assert image.getpixel((0, 0)) == (255, 0, 0, 255)
    assert image.getpixel((1, 0)) == (0, 0, 0, 0)


def test_art2_palette_is_in_ps2_order():
    stored = np.arange(256, dtype=np.uint8)[:, None].repeat(4, 1)
    texture = struct.pack("<4sIII16s", b"ART2", 8, 4, 1, b"t") + bytes([7, 8, 16, 40]) + stored.tobytes()
    assert [art2.decode(texture).getpixel((x, 0))[0] for x in range(4)] == [7, 16, 8, 48]
    assert (art2.ordered(art2.ordered(stored)) == stored).all()


def test_graphics_survey_is_recorded():
    for name in ("graphics_ui.tsv", "graphics_cg.tsv"):
        rows = (ROOT / "docs" / "re" / name).read_text(encoding="utf-8").splitlines()
        assert len(rows) > 90
        assert all(r.count("\t") >= 3 for r in rows)
