"""The disc layout the tools rely on. Skips without the dump."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import build
import iso9660

pytestmark = pytest.mark.skipif(not build.ROM.is_file(), reason="needs the dump in rom/")


def test_disc_files():
    with open(build.ROM, "rb") as f:
        files = {p: size for p, _, size, _ in iso9660.listing(f)}
    assert files["/PSP_GAME/USRDIR/Data/05_Event.uni"] == 3153920
    assert files["/PSP_GAME/SYSDIR/EBOOT.BIN"] == 4696352
