import pytest

from skusnap.parse import parse_order, parse_segment, parse_segment_ex, strip_noise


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


@pytest.mark.parametrize("text,qty,unit,phrase", [
    ("1) 2 cs romaine", 2, "cs", "romaine"),
    ("3) 10 lb atlantic salmon", 10, "lb", "atlantic salmon"),
    ("2. 4 bags flour", 4, "bag", "flour"),
    ("(3) 6 dz eggs", 6, "dz", "eggs"),
    ("- 2) 2 cs avocado", 2, "cs", "avocado"),
    ("1) 10# atlantic salmon", 10, "lb", "atlantic salmon"),
    ("2) a dozen eggs", 1, "dz", "eggs"),
    ("1) romaine", None, None, "romaine"),         # marker only: no quantity, so SS003 later
    ("1.5 lb albacore", 1.5, "lb", "albacore"),     # a decimal is not a list marker
    ("PO 5521: 2 cs cherry tomatoes", 2, "cs", "cherry tomatoes"),
    ("PO#77810 - 3 bags rice", 3, "bag", "rice"),
    ("2 cs romaine for 19/12", 2, "cs", "romaine"),
    ("10 lb 16/20 shrimp", 10, "lb", "16/20 shrimp"),  # shrimp size is not a date
    ("1/2 cs lemons", 0.5, "cs", "lemons"),         # a fraction is not a date
])
def test_list_markers_references_and_dates_are_not_quantities(text, qty, unit, phrase):
    assert parse_segment(text) == (qty, unit, phrase)


@pytest.mark.parametrize("text", [
    "order #4471", "order no. 88", "PO 5521", "Ref: TV-2291", "invoice 3310", "acct 30217",
])
def test_reference_lines_become_chatter(text):
    assert strip_noise(text) == ""
    assert parse_segment(text) == (None, None, "")


@pytest.mark.parametrize("text,left", [
    ("ring 0412 345 678", "ring"),
    ("Call (02) 9555 0100 when you're 10 min away", "Call when you're 10 min away"),
    ("call 0400000000", "call"),
    ("deliver before 7am pls", "deliver pls"),
    ("need by 6:30am thurs", "need thurs"),
    ("Order for 22/12/2026", "Order"),
    ("for Fri 19/12:", ""),
    ("delivery 12/19 if possible", "if possible"),
    ("10-12 lb shrimp", "10-12 lb shrimp"),          # a range keeps its numbers (SS003 later)
    ("2 1/2 cs lemons", "2 1/2 cs lemons"),
    ("order 2 cs romaine", "order 2 cs romaine"),    # "order" without a 2+ digit id is not a reference
])
def test_phone_numbers_dates_and_times_are_removed(text, left):
    assert strip_noise(text) == left


def test_numbered_order_and_chatter_end_to_end():
    from pathlib import Path

    from skusnap.catalog import load_catalog
    from skusnap.match import match_lines
    root = Path(__file__).resolve().parents[1] / "bench"
    catalog = load_catalog(root / "catalog.csv")
    text = "Hi it's Marco, order #4471\n1) 2 cs romaine\n2) 10 lb atlantic salmon\nring 0412 345 678"
    lines, ignored = match_lines(parse_order(text), catalog, {}, [])
    assert [(ln.sku, ln.qty, ln.unit, [f.id for f in ln.flags]) for ln in lines] == [
        ("PRD-ROM-24", 2, "cs", []), ("SEA-SAL-ATL", 10, "lb", [])]
    assert len(ignored) == 3


# v0.5.0: dash- and hash-numbered lists, pack sizes, +country-code phones, trailing references
def test_dash_numbered_list_is_a_list_not_ranges():
    lines = parse_order("Morning!\n1 - 3 cs romaine\n2 - 2 cs lemons\n3 - 4 bags rice")
    got = [(ln.qty, ln.unit, ln.phrase) for ln in lines if ln.phrase and ln.qty]
    assert got == [(3, "cs", "romaine"), (2, "cs", "lemons"), (4, "bag", "rice")]
    assert lines[1].raw == "1 - 3 cs romaine"          # raw keeps the marker


@pytest.mark.parametrize("text", [
    "1 - 2 cs iceberg",                                # a lone spaced range
    "1-2 cs lemons\n2-3 cs limes",                     # unspaced dashes stay ranges even in sequence
    "2 - 3 cs lemons\n3 - 4 cs limes",                 # not numbered from 1
])
def test_dash_ranges_outside_a_numbered_list_stay_ranges(text):
    for ln in parse_order(text):
        assert ln.qty is None and ln.qty_hint and ln.qty_hint.startswith("a range")


@pytest.mark.parametrize("text,qty,unit,phrase", [
    ("#1 2 cs iceberg", 2, "cs", "iceberg"),
    ("#3 two cs romaine", 2, "cs", "romaine"),
])
def test_hash_marker_before_a_quantity(text, qty, unit, phrase):
    (ln,) = parse_order(text)
    assert (ln.qty, ln.unit, ln.phrase) == (qty, unit, phrase)


def test_hash_numbered_sequence_and_lone_can_size():
    a, b = parse_order("#1 romaine 2 cs\n#2 lemons 1 cs")
    assert (a.qty, a.phrase, b.qty, b.phrase) == (2, "romaine", 1, "lemons")
    (c,) = parse_order("#10 can tomatoes")
    assert c.qty is None and "#10" in c.phrase            # a can size, not a list marker


@pytest.mark.parametrize("text,qty,unit,phrase,pack", [
    ("2 x 50lb flour", 2, None, "flour", (50, "lb")),
    ("2x50# flour", 2, None, "flour", (50, "lb")),
    ("3 x 5 lb bags shredded mozz", 3, "bag", "shredded mozz", (5, "lb")),
    ("1 x 25kg flour", 1, None, "flour", (25, "kg")),
    ("2 x 24 ct romaine", 2, None, "romaine", (24, "ea")),
    ("2 x romaine", 2, None, "romaine", None),
    ("2 extra cs cilantro", 2, "cs", "cilantro", None),
    ("1 more cs romaine", 1, "cs", "romaine", None),
])
def test_pack_size_and_extra_words(text, qty, unit, phrase, pack):
    (ln,) = parse_order(text)
    assert (ln.qty, ln.unit, ln.phrase, ln.pack) == (qty, unit, phrase, pack)


@pytest.mark.parametrize("text", [
    "Call Sam on +61 2 9555 0199 re invoice 5521",
    "ring me on +61 412 555 019 if short",
    "ref job 4471",
])
def test_intl_phones_and_trailing_refs_are_chatter(text):
    lines = parse_order(text)
    assert len(lines) == 1 and lines[0].qty is None and not any(c.isdigit() for c in lines[0].phrase)


def test_plus_still_splits_items():
    got = [(ln.qty, ln.phrase) for ln in parse_order("2 cs limes+1 cs lemons + 3 cs avocado")]
    assert got == [(2, "limes"), (1, "lemons"), (3, "avocado")]
