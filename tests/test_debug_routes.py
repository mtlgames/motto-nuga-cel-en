import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path += [str(TOOLS), str(TOOLS / "debug")]
import iso9660  # noqa: F401  the repo's own, before the skill's emulator scripts bring theirs
import pictures
import regen


def test_sweep_goes_through_hex_values():
    assert pictures.sweep("[9-b:poke X=~,look];6 up") == "poke X=9;look;poke X=a;look;poke X=b;look;6 up"
    assert pictures.sweep("6 up;look") == "6 up;look"


def test_sweep_inside_a_repeat():
    route = pictures.sweep("(6 down,[1-2:6 left,look])*2")
    assert regen.expand(route, {}) == ";".join(["6 down", "6 left", "look", "6 left", "look"] * 2)
