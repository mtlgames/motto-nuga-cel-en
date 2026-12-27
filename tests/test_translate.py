"""The translation tools: wrap.py's stored form, the rules of batches.py, the redraws of gfx.py."""
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import batches
import build
import fit
import gfx
import wrap


def entry(jp, box="dialogue", **more):
    return {"id": "ev1:1", "jp": jp, "box": box, **more}


def test_lines_are_broken_to_the_box_and_stay_put():
    e = entry("#Kn[1,9999]ミナトの地を守りましょう")
    once = wrap.finish(e, "We have to protect the land of Minato, all of us together, Leia!")
    assert once.startswith("#Kn[1,9999]We have") and once.count("#n") == 1
    _, box = wrap.box_of(e)
    assert all(wrap.pixels(line, box) <= box[0] for line in once.split("#n"))
    assert wrap.finish(e, once) == once


def test_every_stored_line_is_in_its_final_form():
    moved = [e["id"] for e in fit.entries() if e.get("en") and wrap.finish(e, e["en"]) != e["en"]]
    assert not moved, moved[:10]


def test_glossary_rules_catch_wrong_names_and_lost_codes():
    terms = batches.glossary()

    def found(jp, en):
        return " ".join(batches.problems(entry(jp), en, terms))
    assert not found("レイア！", "Leia!")
    assert "glossary" in found("レイア！", "Reia!")
    assert "honorific" in found("レイアちゃん！", "Leia!")
    assert "control codes" in found("#Color[3]服#Color[0]だ", "Clothes.")
    assert "too big" in found("はい", "word " * 60)


def test_source_leaked_into_a_string_is_not_asked_for():
    assert not batches.problems(entry("直せないんです……},[cr][cr][lf]/*373*/{", "tll"), "I can't mend it...", [])


def test_styles_and_rows_of_the_redraws_parse():
    assert gfx.rows()
    for name, style in gfx.styles().items():
        assert (gfx.FONTS / style["font"]).is_file(), name


@pytest.mark.skipif(not build.ROM.is_file(), reason="needs the dump in rom/")
def test_a_redraw_changes_nothing_outside_its_boxes():
    key, labels = "dd14fd4a5c", gfx.rows()["dd14fd4a5c"]
    raw = gfx.raw_of(key)
    new, bad = gfx.redraw(raw, labels)
    assert not bad and len(new) == len(raw)
    before, after = gfx.load(raw), gfx.load(new)
    outside = np.ones(before.shape[:2], bool)
    for _, (x, y, w, h), *_ in labels:
        outside[y:y + h, x:x + w] = False
    assert (before[outside] == after[outside]).all() and (before != after).any()
