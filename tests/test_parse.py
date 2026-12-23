import pytest

from skusnap.parse import parse_order, parse_segment, parse_segment_ex


@pytest.mark.parametrize("text,qty,unit,phrase", [
    ("2 cs romaine", 2, "cs", "romaine"),
    ("alb x3", 3, None, "alb"),
    ("10# yellow onions", 10, "lb", "yellow onions"),
    ("half case lemons", 0.5, "cs", "lemons"),
    ("4 dozen eggs", 4, "dz", "eggs"),
    ("salmon 10", 10, None, "salmon"),
    ("2 cajas de tomate roma", 2, "cs", "tomate roma"),
    ("- Romaine hearts x 2 cs", 2, "cs", "Romaine hearts"),
    ("also need parm", None, None, "parm"),
    ("3 kg yellow onions", 3, "kg", "yellow onions"),
    ("1/2 cs lemons", 0.5, "cs", "lemons"),
    ("Could you send 2 cs romaine", 2, "cs", "romaine"),
    ("can u pls get 3 bags flour", 3, "bag", "flour"),
    ("I'd like 2 cs lemons", 2, "cs", "lemons"),
    ("Could you call me", None, None, "Could you call me"),
    # v0.3.0: quantity markers, mixed fractions, "a couple", Spanish units
    ("qty 2 cs iceberg", 2, "cs", "iceberg"),
    ("Qty: 3 cs avocados", 3, "cs", "avocados"),
    ("quantity 2 bags sugar", 2, "bag", "sugar"),
    ("2 1/2 cs lemons", 2.5, "cs", "lemons"),
    ("2-1/2 cs lemons", 2.5, "cs", "lemons"),
    ("3 \u00bd cs romaine", 3.5, "cs", "romaine"),
    ("1\u00bd lb albacore", 1.5, "lb", "albacore"),
    ("a couple bags of rice", 2, "bag", "rice"),
    ("a couple of cases iceberg", 2, "cs", "iceberg"),
    ("tres bolsas harina", 3, "bag", "harina"),
    ("dos botellas aceite", 2, "btl", "aceite"),
    ("cinco libras camarones", 5, "lb", "camarones"),
    ("2 docenas huevos", 2, "dz", "huevos"),
    ("4 manojos cilantro", 4, "bunch", "cilantro"),
])
def test_parse_segment(text, qty, unit, phrase):
    q, u, p = parse_segment(text)
    assert q == qty
    assert u == unit
    assert p == phrase


def test_splits_lines_commas_and_quantities():
    lines = parse_order("Hi Sam, 2 cs romaine and 1 case lemons\n3 lb basil")
    phrases = [ln.phrase for ln in lines]
    assert phrases == ["Hi Sam", "romaine", "lemons", "basil"]


def test_keeps_and_inside_item_names():
    lines = parse_order("2 cs mac and cheese")
    assert [ln.phrase for ln in lines] == ["mac and cheese"]


def test_detects_repeat_with_weekday():
    lines = parse_order("Same as last Friday please")
    assert lines[0].repeat == {"weekday": "friday"}


@pytest.mark.parametrize("text,unit,phrase,hint", [
    ("3-4 cs romaine", "cs", "romaine", "a range (3-4) was given"),
    ("2 to 3 bags flour", "bag", "flour", "a range (2-3) was given"),
    ("10\u201312 lb shrimp", "lb", "shrimp", "a range (10-12) was given"),
    ("a few cases of limes", "cs", "limes", "'a few' is not a number"),
    ("several bags of rice", "bag", "rice", "'several' is not a number"),
    ("some lemons", None, "lemons", "'some' is not a number"),
])
def test_ranges_and_vague_amounts_are_never_guessed(text, unit, phrase, hint):
    q, u, p, h = parse_segment_ex(text)
    assert q is None
    assert (u, p, h) == (unit, phrase, hint)


def test_ranges_and_vague_lines_are_not_dropped_as_chatter():
    from pathlib import Path

    from skusnap.catalog import load_catalog
    from skusnap.match import match_lines
    root = Path(__file__).resolve().parents[1] / "bench"
    catalog = load_catalog(root / "catalog.csv")
    lines, ignored = match_lines(parse_order("3-4 cs romaine\na few cases of limes\nthanks!"), catalog, {}, [])
    assert [(ln.sku, ln.qty, [f.id for f in ln.flags]) for ln in lines] == [
        ("PRD-ROM-24", None, ["SS003"]), ("PRD-LIM-200", None, ["SS003"])]
    assert "a range (3-4) was given" in lines[0].flags[0].message
    assert len(ignored) == 1
