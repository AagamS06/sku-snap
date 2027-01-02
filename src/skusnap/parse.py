"""Turn free-text order messages into candidate order lines.

The parser is deliberately rule-based and explainable: every line keeps
its raw text, and nothing is guessed silently. Quantity and unit are
pulled out; whatever is left is the item phrase that the matcher scores.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .units import normalise_unit

WORD_NUMBERS = {
    "a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11,
    "twelve": 12, "fifteen": 15, "twenty": 20, "half": 0.5, "couple": 2,
    "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5,
}
UNICODE_FRACTIONS = {"½": 0.5, "¼": 0.25, "¾": 0.75}

REPEAT_PATTERNS = [
    re.compile(r"\b(same as|repeat|copy)\b.*\b(last|previous|usual)\b", re.I),
    re.compile(r"\bthe usual\b", re.I),
    re.compile(r"\busual order\b", re.I),
]
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]

_NUM = r"(?:\d+(?:\.\d+)?(?:/\d+)?|[½¼¾])"
_LEAD = re.compile(rf"^(?P<x>x\s*)?(?P<qty>{_NUM})\s*(?P<x2>x\b)?\s*(?P<rest>.*)$", re.I)
_TRAIL = re.compile(rf"^(?P<rest>.*?)\s*(?:x\s*|-\s*|:\s*)?(?P<qty>{_NUM})\s*(?P<unit>[a-z#]+)?\s*$", re.I)
_QTY_MARKER = re.compile(r"^(?:qty|quantity|qnty)\b[\s:.#=-]*", re.I)
_MIXED = re.compile(r"^(?P<whole>\d+)(?:\s+|-)?(?P<frac>\d+/\d+|[½¼¾])(?=\s|$)(?P<rest>.*)$")
_RANGE = re.compile(r"^(?P<a>\d+(?:\.\d+)?)\s*(?:-|–|to)\s*(?P<b>\d+(?:\.\d+)?)(?![\d/])\s*(?P<rest>.*)$", re.I)
_VAGUE = re.compile(r"^(?P<w>a\s+few|few|several|some)\b(?:\s+of\b)?\s*(?P<rest>.*)$", re.I)
_COUPLE = re.compile(r"^(?:a\s+)?couple\b(?:\s+of\b)?\s*(?P<rest>.*)$", re.I)
_SPLIT = re.compile(r"[\n;]+")
# Message-level list markers (v0.5.0). "1 - 3 cs romaine" on its own is a range (SS003), but
# lines "1 - ...", "2 - ...", "3 - ..." numbered 1, 2, 3 are a list: the number is a marker.
# Only a spaced dash counts ("1-3 cs" stays a range). "#1 2 cs iceberg" is a marker when a
# quantity follows or the hash lines are numbered 1, 2, 3; a lone "#10 can tomatoes" is left alone.
_DASH_MARK = re.compile(r"^[-*•]?\s*(?P<n>\d{1,2})\s+[-–]\s+(?=\S)")
_HASH_MARK = re.compile(r"^[-*•]?\s*#(?P<n>\d{1,3})\s+(?=\S)")
_QTY_START = re.compile(r"^(?:\d|[½¼¾]|(?:a|an|one|two|three|four|five|six|half|couple)\b)", re.I)
# Pack size after the quantity: "2 x 50lb flour", "3 x 5 lb bags mozz", "2x50# flour".
_PACK = re.compile(rf"^x\s*(?P<n>{_NUM})\s*(?P<u>[a-z]+\b|#)\s*(?P<rest>.*)$", re.I)
_PACK_UNITS = {"lb", "kg", "oz", "ea"}
_EXTRA_WORDS = {"more", "extra"}

# Numbered-list markers: "1) ", "2. ", "(3) ". A dot only counts when a space follows,
# so "1.5 lb" keeps its decimal.
_LIST_MARKER = re.compile(r"^(?:\(\d{1,2}\)|\d{1,2}[.)])\s+(?=\S)")
# Order / PO / invoice references. A whole line like "order #4471" is chatter; a prefix
# like "PO 5521: 2 cs ..." is dropped and the rest is parsed. The id needs 2+ digits, so
# "order 2 cs romaine" is still an order line.
_REF_WORD = r"(?:order|po|p\.o\.|purchase\s+order|invoice|inv|ref|reference|acct|account|job)"
_REF_ID = r"[a-z]{0,4}-?\d{2,}[\w/-]*"
_REF_LINE = re.compile(rf"^(?:re\s+)?(?:{_REF_WORD}\s+)?{_REF_WORD}\s*(?:no\.?|num(?:ber)?|#)?\s*[:#]?\s*{_REF_ID}$",
                       re.I)
# A reference at the END of a line ("call Sam re invoice 5521", "ref job 4471") is dropped too;
# inline it needs 3+ digits so "romaine order 22" style typos are not eaten.
_REF_TAIL = re.compile(rf"(?:^|\s)(?:re\s+)?(?:{_REF_WORD}\s+)?{_REF_WORD}\s*(?:no\.?|num(?:ber)?|#)?\s*[:#]?\s*"
                       rf"[a-z]{{0,4}}-?\d{{3,}}[\w/-]*\s*$", re.I)
_REF_PREFIX = re.compile(rf"^{_REF_WORD}\s*(?:no\.?|num(?:ber)?|#)?\s*[:#]?\s*{_REF_ID}\s*[:\-–]\s+(?=\S)", re.I)
# Phone numbers: digit groups (optionally "+61", "(02)") with 8+ digits in total.
# After a "+61" country code the area code may be one digit ("+61 2 9555 0199").
_PHONE = re.compile(r"(?<![\w/.])(?:\+\d{1,3}[\s-]?\d{1,4}|(?:\(\d{2,4}\)[\s-]?)?\d{2,4})(?:[\s-]\d{2,4}){1,3}(?![\w/])"
                    r"|(?<![\w/.])\+?\d{8,}(?![\w/])")
_DAYS = r"(?:mon|tue|tues|wed|thu|thur|thurs|fri|sat|sun)[a-z]*\.?"
_DATE_CTX = r"(?:for|on|by|due|delivery|deliver|del|date|dated)"
# Dates: always "22/12/2026"; "19/12" or "12/19" only after a date word or a weekday,
# so "1/2 cs" stays a fraction and "16/20 shrimp" stays a shrimp size.
_DATE = re.compile(
    rf"(?:\b{_DATE_CTX}\s+)?(?:\b{_DAYS}\s+)?\b\d{{1,2}}[/.-]\d{{1,2}}[/.-]\d{{2,4}}\b"
    rf"|\b{_DATE_CTX}\s+(?:{_DAYS}\s+)?\d{{1,2}}/\d{{1,2}}\b"
    rf"|\b{_DAYS}\s+\d{{1,2}}/\d{{1,2}}\b",
    re.I,
)
# Clock times: "7am", "6:30 pm", "before 7am", "by 10:30".
_TIME = re.compile(r"(?:\b(?:by|before|after|at|around|until)\s+)?\b\d{1,2}(?::\d{2})?\s*(?:am|pm)\b"
                   r"|(?:\b(?:by|before|after|at|around|until)\s+)?\b\d{1,2}:\d{2}\b", re.I)
_SUBSPLIT = re.compile(r"\s*(?:,|\band\b|&|\+)\s*(?=(?:\d|[½¼¾]|a\s|an\s|one\s|two\s|three\s|half\s|x\d))", re.I)
_FILLER = re.compile(
    r"^(?:(?:could|can|would|will)\s+(?:you|we|i|ya|u)\s+(?:please\s+|pls\s+)?(?:send|get|add|grab|bring|do)"
    r"|also|plus|pls|please|and|i need|we need|need|i'?d like|we'?d like|get|send|add)\b[\s,:]*",
    re.I,
)


@dataclass
class ParsedLine:
    line_no: int
    raw: str
    qty: float | None
    unit: str | None
    phrase: str
    repeat: dict | None = None  # {"weekday": "friday"} or {} for "last order"
    notes: list[str] = field(default_factory=list)
    qty_hint: str | None = None  # why qty is None although the line asks for an amount ("3-4", "a few")
    pack: tuple[float, str] | None = None  # pack size the customer wrote ("2 x 50lb" -> (50.0, "lb"))


def _to_number(tok: str) -> float | None:
    tok = tok.strip().lower()
    if tok in UNICODE_FRACTIONS:
        return UNICODE_FRACTIONS[tok]
    if tok in WORD_NUMBERS:
        return float(WORD_NUMBERS[tok])
    try:
        if "/" in tok:
            a, b = tok.split("/", 1)
            return float(a) / float(b)
        return float(tok)
    except (ValueError, ZeroDivisionError):
        return None


def _strip_filler(text: str) -> str:
    prev = None
    while prev != text:
        prev = text
        text = _FILLER.sub("", text).strip()
    return text


def strip_noise(segment: str) -> str:
    """Remove list markers, order references, phone numbers, dates and times.

    These carry numbers that are not quantities. Returns "" when the whole
    segment is a reference line ("order #4471", "PO 5521"), so it is ignored
    as chatter instead of becoming an order line.
    """
    text = segment.strip(" -*•\t:.,")
    text = _LIST_MARKER.sub("", text).strip(" -*•\t")
    if _REF_LINE.match(text):
        return ""
    text = _REF_PREFIX.sub("", text)
    text = _REF_TAIL.sub("", text)
    for pat in (_DATE, _TIME):
        text = pat.sub(" ", text)
    text = _PHONE.sub(lambda m: " " if sum(c.isdigit() for c in m.group(0)) >= 8 else m.group(0), text)
    return " ".join(text.split()).strip(" -*•\t:.,")


def parse_segment(segment: str) -> tuple[float | None, str | None, str]:
    """Return (qty, unit, phrase) for one order segment."""
    qty, unit, phrase, _ = parse_segment_ex(segment)
    return qty, unit, phrase


def parse_segment_ex(segment: str) -> tuple[float | None, str | None, str, str | None]:
    """Return (qty, unit, phrase, qty_hint) for one order segment.

    qty_hint is set when the line clearly asks for an amount that cannot be
    read as one number: a range ("3-4 cs") or a vague word ("a few bags").
    Such lines keep qty None so they are flagged SS003, never guessed.
    """
    qty, unit, phrase, hint, _ = parse_segment_full(segment)
    return qty, unit, phrase, hint


def parse_segment_full(segment: str) -> tuple[float | None, str | None, str, str | None, tuple[float, str] | None]:
    """Like parse_segment_ex, plus the pack size written after the quantity ("2 x 50lb flour")."""
    text = strip_noise(segment)
    if not text:
        return None, None, "", None, None
    text = _strip_filler(text)
    text = _QTY_MARKER.sub("", text).strip()          # "qty 2 cs iceberg", "Qty: 3 cs"
    text = re.sub(r"(\d)#", r"\1 #", text)          # "10#" -> "10 #"
    text = re.sub(r"(\d)([a-z]{2,})\b", r"\1 \2", text, flags=re.I)  # "2cs" -> "2 cs"
    words = text.split()
    if not words:
        return None, None, "", None, None

    qty: float | None = None
    unit: str | None = None
    hint: str | None = None
    pack: tuple[float, str] | None = None
    lead_read = False  # a quantity (or an explicit non-quantity) was read at the start

    m_mixed, m_range = _MIXED.match(text), _RANGE.match(text)
    m_vague, m_couple = _VAGUE.match(text), _COUPLE.match(text)
    first = words[0].lower()
    if m_mixed:                                        # "2 1/2 cs", "2-1/2 cs", "3 ½ cs", "1½ lb"
        qty = float(m_mixed.group("whole")) + (_to_number(m_mixed.group("frac")) or 0.0)
        words, lead_read = m_mixed.group("rest").split(), True
    elif m_range:                                      # "3-4 cs", "2 to 3 bags"
        hint = f"a range ({_fmt_num(m_range.group('a'))}-{_fmt_num(m_range.group('b'))}) was given"
        words, lead_read = m_range.group("rest").split(), True
    elif m_couple:                                     # "a couple (of) bags"
        qty, words, lead_read = 2.0, m_couple.group("rest").split(), True
    elif m_vague:                                      # "a few cases", "several bags of"
        hint = f"'{m_vague.group('w').lower()}' is not a number"
        words, lead_read = m_vague.group("rest").split(), True
    # word-number lead ("two cases", "half case", "a dozen")
    elif first in WORD_NUMBERS or first in UNICODE_FRACTIONS:
        if not (first in ("a", "an") and len(words) > 1 and normalise_unit(words[1]) is None):
            qty = _to_number(first)
            words = words[1:]
    else:
        m = _LEAD.match(text)
        if m and _to_number(m.group("qty")) is not None:
            qty = _to_number(m.group("qty"))
            words = m.group("rest").split()
            if m.group("x2"):                           # "2 x 50 lb flour": keep the x for the pack check
                words = ["x", *words]

    if qty is not None and words:
        m_pack = _PACK.match(" ".join(words))
        pu = normalise_unit(m_pack.group("u")) if m_pack else None
        if m_pack and pu in _PACK_UNITS and _to_number(m_pack.group("n")):
            pack, words = (float(_to_number(m_pack.group("n")) or 0), pu), m_pack.group("rest").split()
        if words and words[0].lower() in _EXTRA_WORDS:      # "1 more cs romaine"
            words = words[1:]

    if (qty is not None or lead_read) and words:
        u = normalise_unit(words[0])
        if u:
            unit, words = u, words[1:]
            if words and words[0].lower() in ("of", "de", "del"):
                words = words[1:]
        elif len(words) > 1 and words[0].lower() == "x":
            words = words[1:]

    if qty is None and not lead_read:
        # trailing quantity: "salmon 2", "alb x3", "lemons - 2 cs"
        m = _TRAIL.match(" ".join(words))
        if m and _to_number(m.group("qty")) is not None and m.group("rest").strip():
            u = normalise_unit(m.group("unit")) if m.group("unit") else None
            if m.group("unit") is None or u:
                qty = _to_number(m.group("qty"))
                unit = u
                words = m.group("rest").split()

    phrase = " ".join(words).strip(" -:,.x")
    # "dozen eggs" with qty -> unit dz
    if unit is None and phrase.lower().startswith("dozen "):
        unit, phrase = "dz", phrase[6:]
    return qty, unit, phrase, hint, pack


def _fmt_num(tok: str) -> str:
    x = float(tok)
    return str(int(x)) if x == int(x) else str(x)


def detect_repeat(text: str) -> dict | None:
    for pat in REPEAT_PATTERNS:
        if pat.search(text):
            low = text.lower()
            for day in WEEKDAYS:
                if day in low:
                    return {"weekday": day}
            return {}
    return None


def parse_order(text: str) -> list[ParsedLine]:
    """Split a message into ParsedLines (line numbers are 1-based segments)."""
    out: list[ParsedLine] = []
    n = 0
    chunks = [c.strip() for c in _SPLIT.split(text) if c.strip()]
    markers = _list_markers(chunks)
    for ci, chunk in enumerate(chunks):
        body = chunk[markers[ci]:] if ci in markers else chunk
        prefix = chunk[: len(chunk) - len(body)]
        for si, seg in enumerate(_split_commas(body)):
            seg = seg.strip()
            if not seg:
                continue
            n += 1
            raw = (prefix + seg) if si == 0 and prefix else seg
            rep = detect_repeat(seg)
            if rep is not None:
                out.append(ParsedLine(n, raw, None, None, "", repeat=rep))
                continue
            qty, unit, phrase, hint, pack = parse_segment_full(seg)
            out.append(ParsedLine(n, raw, qty, unit, phrase, qty_hint=hint, pack=pack))
    return out


def _is_sequence(nums: list[int]) -> bool:
    return len(nums) >= 2 and nums == list(range(1, len(nums) + 1))


def _list_markers(chunks: list[str]) -> dict[int, int]:
    """Return {chunk index: marker length} for dash- and hash-numbered list lines."""
    found: dict[int, int] = {}
    dash = {i: m for i, c in enumerate(chunks) if (m := _DASH_MARK.match(c))}
    if _is_sequence([int(m.group("n")) for m in dash.values()]):
        found.update({i: m.end() for i, m in dash.items()})
    hashed = {i: m for i, c in enumerate(chunks) if (m := _HASH_MARK.match(c))}
    seq = _is_sequence([int(m.group("n")) for m in hashed.values()])
    for i, m in hashed.items():
        if seq or _QTY_START.match(chunks[i][m.end():]):
            found[i] = m.end()
    return found


def _split_commas(chunk: str) -> list[str]:
    # split on commas always (greetings like "Hey Sam, for tmrw:" become chatter),
    # and on and/&/+ only when the next part starts with a quantity
    # A "+" inside a phone number ("+61 2 9555 0199") is not an "and".
    def keep_plus(m: re.Match) -> str:
        return m.group(0).replace("+", _PLUS) if sum(c.isdigit() for c in m.group(0)) >= 8 else m.group(0)

    parts: list[str] = []
    for piece in chunk.split(","):
        piece = _PHONE.sub(keep_plus, piece)
        parts.extend(p.replace(_PLUS, "+") for p in _SUBSPLIT.split(piece))
    return parts


_PLUS = "\ue000"
