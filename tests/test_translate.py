"""The translation tools: wrap.py's stored form, the rules of batches.py, the redraws of gfx.py."""
import re
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import batches
import build
import engine
import fit
import gfx
import movies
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


def test_the_page_heart_covers_no_letter_of_the_right_balloon():
    e = entry("ミナトの地を守りましょう", balloon="right")
    once = wrap.finish(e, "They snatch people from Ota Ward and areas nearby, so nobody ever notices.")
    _, box = wrap.box_of(e)
    first, *low = once.split("#n")
    assert low and wrap.pixels(first, box) <= 228 and all(wrap.pixels(line, box) <= 204 for line in low)
    wide = "Weird or not, it cannot be helped! Yes"      # 227 px
    assert not fit.too_big(wide, box) and "under the first line" in fit.too_big(f"Yes.#n{wide}", box)


def test_the_rim_of_a_shout_leaves_its_first_line_less_room():
    wide = "Weird or not, it cannot be helped! Yes"      # 227 px
    for side in ({}, {"balloon": "right"}):
        _, oval = wrap.box_of(entry("", **side))
        _, shout = wrap.box_of(entry("", shout=True, **side))
        assert not fit.too_big(wide, oval) and fit.too_big(wide, shout)


def test_every_stored_line_is_in_its_final_form():
    moved = [e["id"] for e in fit.entries() if e.get("en") and wrap.finish(e, e["en"]) != e["en"]]
    assert not moved, moved[:10]


def test_hero_names_fit_the_owner_line_together():
    names, (_, owner) = batches.index(), wrap.box_of(entry("", "OriginArmy.0"))
    pairs = [(e["en"], names[f"{key[:-2]}:8"]["en"]) for key, e in names.items() if re.fullmatch(r"OriginHeroRandName:\d+:0", key)]
    # the pen's last step ends a pixel after the letter
    wide = [pair for pair in pairs if wrap.pixels(" ".join(pair), owner) > owner[0] + 1]
    assert len(pairs) > 100 and not wide, wide


def test_the_widest_names_that_can_be_typed_fit_the_ruler_line():
    _, (owner, *_) = wrap.box_of(entry("", "OriginArmy.0"))
    typed = [chr(c) for c in range(0x21, 0x7F) if chr(c).isalnum() or chr(c) in ".'@"]
    table = engine.advances()
    widest = max(typed, key=lambda c: table[ord(c)])
    for name in (widest * 6, "W" * 6, "あ" * 3):
        width, units = engine.fitted(f"{name} {name}", 0.9)
        assert units * 0.75 <= owner, (name, width, units)
    assert engine.fitted("Leia Sato", 0.9)[0] == 100      # ordinary names keep their width


def test_no_two_captions_of_the_prologue_share_a_frame():
    for (a, ref_a), (b, _) in zip(movies.SHOWN, movies.SHOWN[1:]):
        assert a[0] <= ref_a <= a[1] < b[0], (a, b)


def test_every_line_was_in_a_line_review_or_repeats_one(monkeypatch):
    book = {"ev1:1": entry("おはようございます", en="Good morning"), "ev1:2": entry("………", en="..."),
            "ev2:1": entry("おはようございます", en="Good morning"), "ev2:2": entry("おはようございます", en="Morning"),
            "elf:1": entry("戻る", en="Back"), "elf:2": entry("戻る", en="Back")}
    monkeypatch.setattr(batches, "index", lambda: book)
    monkeypatch.setattr(batches, "reviewed_ids", lambda: {"ev1:1"})
    assert batches.unreviewed() == (["ev2:2", "elf:1"], {"ev2:1": "ev1:1", "elf:2": "elf:1"})


def test_quad_clears_only_inside_its_corners():
    image = np.full((8, 8, 4), 200, np.uint8)
    out = gfx.clean(image, image, (0, 0, 8, 8), "quad:#102030/2,2/6,2/6,6/2,6")
    assert (out[2:6, 2:6] == (16, 32, 48, 255)).all() and (out[:2] == 200).all() and (out[:, 6:] == 200).all()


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


@pytest.mark.skipif(not build.ROM.is_file(), reason="needs the dump in rom/")
@pytest.mark.parametrize("key, full", [("7d305d1638", 255), ("a8b41b2a17", 255), ("dd14fd4a5c", 128)])
def test_lettering_is_as_opaque_as_the_picture(key, full):
    """An opaque tutorial picture holds alpha 255: lettering stored with 128 let the picture under it show through."""
    raw = gfx.raw_of(key)
    new, _ = gfx.redraw(raw, gfx.rows()[key])
    alpha = np.asarray(gfx.art2.decode(new))[..., 3]
    assert gfx.opaque(raw) == full
    if key == "7d305d1638":
        assert (alpha == 255).all()
    assert (alpha[(gfx.load(new) != gfx.load(raw)).any(axis=2)] == full).any()
