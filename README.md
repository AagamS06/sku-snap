# sku-snap

**Turn messy B2B orders into clean, catalog-matched lines, and flag only what needs a human.**

[![CI](https://github.com/AagamS06/sku-snap/actions/workflows/ci.yml/badge.svg)](https://github.com/AagamS06/sku-snap/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-3776AB)
![Dependencies](https://img.shields.io/badge/runtime%20deps-0-7BD389)
![License](https://img.shields.io/badge/license-MIT-blue)
![Release](https://img.shields.io/github/v/release/AagamS06/sku-snap)

## The problem

Restaurants text their distributor "alb x3, salmon 10, half case lemons, 2 cajas de tomate roma". Someone on the order desk then re-types every line into the ERP, guessing which of ten salmon SKUs was meant, converting "48 heads" into cases, and remembering what *this* customer means by "parm". Startups in the current YC batches are attacking this from both sides (distributors' order entry, restaurants' purchasing; see [PRD.md](PRD.md)), but there was no small, open, offline tool that shows *why* each line was matched or flagged.

sku-snap is that tool. It helps **order-desk reps at small and mid-size distributors**, **developers** building order-intake automation who need a deterministic baseline, and **buyers** checking an order against a supplier catalog before sending it.

## Features

- **Parses real order text**: digits, fractions and mixed fractions (`2 1/2`, `3 ½`), "half", "a couple", word numbers, `10#`, `x3`, `qty 2`, trailing quantities, units like cs/case/caja/box, lb, kg, heads, dozen, bag/bolsa, bunch.
- **Reads numbered lists and ignores reference numbers** (new in v0.4.0): `1) 2 cs romaine`, `2. 4 bags flour`, `(3) 6 dz eggs` use the real quantity, not the list number; order / PO / invoice / account references (`order #4471`, `PO 5521: 2 cs ...`), phone numbers, dates (`for Fri 19/12`, `22/12/2026`) and clock times (`before 7am`) are never read as quantities. Fractions (`1/2 cs`) and shrimp sizes (`16/20`) are left alone.
- **Reads dash- and hash-numbered lists and pack sizes** (new in v0.5.0): lines numbered `1 - 3 cs romaine`, `2 - ...` are a list (a lone `1 - 2 cs` is still a range), `#1 2 cs iceberg` uses 2, and `2 x 50lb flour` reads `50lb` as the pack size and checks it against the catalog: a mismatch (`2 x 25lb flour` when the catalog sells 50 lb bags) gets the new review flag **SS015**. `+61 2 9555 0199` and `... re invoice 5521` at the end of a line are ignored.
- **Never guesses an amount** (v0.3.0): ranges (`3-4 cs`, `2 to 3 bags`) and vague words ("a few", "several", "some") become SS003 "how many?" with the reason, instead of a guess or a dropped line.
- **Matches to your catalog**: customer aliases → catalog aliases (any language you list) → fuzzy scoring with shorthand ("alb" → albacore) and typo tolerance.
- **Handles ambiguity honestly**: shows candidates; breaks a tie only when the customer's history points to exactly one.
- **Fits units**: 48 ea → 2 cs from pack sizes; kg → lb; flags half cases and bare counts.
- **Repeats orders**: "same as last Friday" / "the usual" expands from history.
- **15 flag rules** (SS001 to SS015) with info vs review levels; `sku-snap rules` lists them.
- **Outputs** a table, a stable JSON contract, or an ERP-import CSV; `--clarify` drafts the message to the customer.
- **Learns**: `sku-snap learn` stores "this customer's phrase = this SKU".
- **Checks your catalog** (new in v0.2.0): `sku-snap check-catalog` finds aliases shared by two SKUs, customer aliases pointing at deleted SKUs, conflicting alias rows, unknown units and duplicate names (CC001 to CC008), the things that quietly make matching worse.
- **Measures itself** (v0.2.0, extended in every release since): `sku-snap bench` scores the matcher against a labelled benchmark ([`bench/`](bench/README.md): 91 fictional orders, 228 lines, six held-out batches) and reports SKU accuracy, **unsafe lines** (marked ok but wrong, or silently dropped) and per-rule precision/recall. CI fails on a single unsafe line.
- **Offline, zero runtime dependencies**, exit codes `0` clean / `1` review / `2` error.

## Launch video

**Built It. Bragging About It. · Ep. 3**: two clips that run as one episode.

[![sku-snap launch video](docs/media/sku-snap-cover.jpg)](docs/media/sku-snap.mp4)

- Full episode (31.5s, 1080p): [docs/media/sku-snap.mp4](docs/media/sku-snap.mp4)
- Clip 1, the problem (13.5s, cinematic): [docs/media/sku-snap-clip1.mp4](docs/media/sku-snap-clip1.mp4)
- Clip 2, the solution (18s): [docs/media/sku-snap-clip2.mp4](docs/media/sku-snap-clip2.mp4)
- Social cut with a rotate-your-phone intro: [social-sku-snap.mp4 (release asset)](https://github.com/AagamS06/sku-snap/releases/download/v0.1.0/social-sku-snap.mp4)

## Tech stack

Python 3.10+ standard library (`csv`, `json`, `difflib`, `unicodedata`, `argparse`), pytest, GitHub Actions. Why: see [Architecture.md](Architecture.md#tech-stack).

## Getting started

```bash
pip install "git+https://github.com/AagamS06/sku-snap.git@v0.5.0"
git clone https://github.com/AagamS06/sku-snap.git && cd sku-snap   # for the examples

sku-snap match examples/orders/luigis-text.txt --catalog examples/catalog.csv \
  --customer luigis --aliases examples/aliases.csv --history examples/history.jsonl --clarify
```

```text
#   STATUS  QTY  UNIT  SKU           ITEM                       FLAGS
3   ok      2    cs    PRD-ROM-24    Romaine Hearts 24ct        SS005
4   ok      3    lb    SEA-TUN-ALB   Albacore Tuna Loin         SS012
5   ok      10   lb    PRD-ONY-JMB   Yellow Onions Jumbo        -
6   REVIEW  0.5  cs    PRD-LEM-115   Lemons 115ct               SS009
7   ok      4    dz    DRY-EGG-LG    Large Eggs                 -
8   ok      10   lb    SEA-SAL-ATL   Atlantic Salmon Fillet     SS011,SS012
9   REVIEW  -    lb    CHE-PARM-WHL  Parmigiano Reggiano Wedge  SS003
10  ok      2    cs    PRD-TOM-ROMA  Roma Tomatoes 25lb         -
11  REVIEW  1    cs    -             1 bx micro greens          SS001

9 lines, 6 ok, 3 need review, 3 ignored (chatter)  [customer: luigis]
  line 6 SS009 Quantity is not a whole selling unit: 0.5 cs is not a whole unit; round to 1?
  line 9 SS003 No quantity given: how many lb of Parmigiano Reggiano Wedge?
  line 11 SS001 Unknown item: no catalog match: nothing in the catalog looks like 'micro greens'

--- clarification draft ---
Hi luigis,
Thanks for the order. A few quick checks before we confirm:
- "half case lemons": Lemons 115ct comes in whole cs. Round up to 1?
- "also need parm": how many lb of Parmigiano Reggiano Wedge?
- "1 bx micro greens": we couldn't find this item. Can you describe it or send a photo?
Everything else is good to go.
```

### Check a catalog before you use it

```bash
sku-snap check-catalog --catalog examples/catalog.csv --aliases my-aliases.csv
```

```text
CC005  ERROR  my-aliases.csv line 3: luigis 'parm' -> CHE-PARM-GRT, but line 2 maps it to CHE-PARM-WHL (the later row wins)
CC004  ERROR  my-aliases.csv line 4: luigis 'micro' -> PRD-MIC-01, which is not in the catalog (the alias is ignored)

13 items checked: 2 error(s), 0 warning(s)
```

Exit `0` when there are no errors (warnings allowed; `--strict` fails on warnings too), `1` on errors, `2` on bad input. `--format json` for scripts.

### Benchmark

```bash
sku-snap bench bench
```

```text
sku-snap bench: 91 cases, 228 lines
  sku accuracy     100.0%
  line accuracy    99.6%   (sku + qty + unit + exact flags)
  status accuracy  99.6%   (ok vs review)
  unsafe lines     0        (marked ok but wrong or should be reviewed)
  exact cases      90/91
```

The honest number is the newest **held-out** batch (`w01`–`w09`, written after the v0.5.0 fixes were coded and scored once): 100% SKU accuracy, 93.8% line accuracy and **0 unsafe lines**. Its one miss is flagged, not shipped wrong: `2 x 2lb smoked salmon` gets SS015 because the 2 lb pack is only in the catalog *name*, not in `pack_size`. The fifth batch (`v01`–`v10`) was written before the fixes and scored once on v0.4.0: 91.3% SKU, 0 unsafe. Full per-rule table, the list of misses and how to add cases: [bench/README.md](bench/README.md).

### Dash-numbered lists and pack sizes (v0.5.0)

```bash
sku-snap match examples/orders/luigis-dash-list.txt --catalog examples/catalog.csv \
  --customer luigis --aliases examples/aliases.csv --history examples/history.jsonl --clarify
```

```text
Morning Sam, for Tues:
1 - 3 cs romaine
2 - 2 x 10lb grated parmesan
3 - 2 x 25lb roma tomatoes
4 - 1 - 2 cs lemons
Call me on +61 2 9555 0199 re invoice 5521
```

```text
#  STATUS  QTY  UNIT  SKU           ITEM                     FLAGS
3  ok      3    cs    PRD-ROM-24    Romaine Hearts 24ct      -
4  REVIEW  2    bag   CHE-PARM-GRT  Parmesan Grated 5lb Bag  SS015
5  ok      2    cs    PRD-TOM-ROMA  Roma Tomatoes 25lb       -
6  REVIEW  -    cs    PRD-LEM-115   Lemons 115ct             SS003

4 lines, 2 ok, 2 need review, 3 ignored (chatter)  [customer: luigis]
```

```text
Hi luigis,
Thanks for the order. A few quick checks before we confirm:
- "2 - 2 x 10lb grated parmesan": ordered 10 lb packs; CHE-PARM-GRT is 5 lb per bag. Which size did you mean?
- "4 - 1 - 2 cs lemons": how many cs of Lemons 115ct?
Everything else is good to go.
```

v0.4.0 put all 5 lines on review: every list line read as a range (`1 - 3` → SS003, no quantity), and the phone number was split at `+` into an unknown item with quantity 61.

### Numbered orders with reference numbers (v0.4.0)

```bash
sku-snap match examples/orders/luigis-numbered-po.txt --catalog examples/catalog.csv \
  --customer luigis --aliases examples/aliases.csv --history examples/history.jsonl
```

```text
Hi Sam, PO 5521 from Luigi's
1) 2 cs romaine
2) 10 lb atlantic salmon
3) 4 dozen eggs
4) half case lemons
for Fri 19/12, deliver before 7am
ring 0400 000 000 if anything's short
```

```text
#  STATUS  QTY  UNIT  SKU          ITEM                    FLAGS
3  ok      2    cs    PRD-ROM-24   Romaine Hearts 24ct     -
4  ok      10   lb    SEA-SAL-ATL  Atlantic Salmon Fillet  -
5  ok      4    dz    DRY-EGG-LG   Large Eggs              -
6  REVIEW  0.5  cs    PRD-LEM-115  Lemons 115ct            SS009

4 lines, 3 ok, 1 need review, 5 ignored (chatter)  [customer: luigis]
```

v0.3.0 read the same message as 1 cs romaine, **2 lb salmon marked ok**, 3 dz eggs, an unknown item `4) half case lemons` and a line `for Fri 19/12` with quantity 1.58.

More: `--format json` (contract in [Architecture.md](Architecture.md#key-apis--integrations)), `--format csv --out order.csv` for an ERP import, `sku-snap learn ...` to remember a correction. Development: `pip install -e ".[dev]" && ruff check . && python -m pytest -q`.

## Use it with Claude (skill)

sku-snap ships an Agent Skill so Claude (or any agent that reads skills) can run it for you and explain the result.

1. Download **`sku-snap-skill.zip`** from the [latest release](https://github.com/AagamS06/sku-snap/releases/latest) (or copy the [`skills/sku-snap/`](skills/sku-snap/SKILL.md) folder).
2. Unzip it and add the `sku-snap` folder as a skill.
3. Paste an order and say "match this against my catalog".

## Project structure

```
src/skusnap/   cli.py · parse.py · units.py · catalog.py · match.py · report.py · check.py · bench.py
tests/         parser, matcher, CLI contract, catalog checks, benchmark, seeded fuzz (1,000 orders)
examples/      catalog.csv · aliases.csv · history.jsonl · orders/
bench/         labelled benchmark: catalog, aliases, history, cases/*.txt + *.json
skills/        sku-snap/SKILL.md
docs/media/    launch video and cover
```

## Roadmap

Phase 0 setup and Phase 1 MVP are done; Phase 2 hardening is mostly done (v0.2.0 benchmark, catalog validator, fuzz tests, lint; v0.3.0 held-out fixes, ranges/vague amounts, Spanish units, stricter unsafe metric; v0.4.0 numbered lists, reference numbers, phones, dates and times, CI gate at 0 unsafe lines; v0.5.0 dash- and hash-numbered lists, pack sizes with SS015, `+61` phones, trailing references). Next: pack sizes written in catalog names, per-catalog thresholds and Chinese/Korean/Japanese number words; then a local review queue, OCR extra and ERP export profiles. Details in [Phases.md](Phases.md).

## Docs

| Doc | What's in it |
|---|---|
| [PRD.md](PRD.md) | problem, observed gaps and where, users, stories, MVP vs later, metrics |
| [Architecture.md](Architecture.md) | flow diagram, modules, data model, scoring, CLI/JSON contract |
| [Rules.md](Rules.md) | conventions, AI-contributor boundaries, errors, tests, security |
| [Phases.md](Phases.md) | phases with checkboxes and exit criteria |
| [Design.md](Design.md) | palette, themes, type scale, components, accessibility |
| [Memory.md](Memory.md) | short handoff: decisions, status, open questions |
| [skills/sku-snap/SKILL.md](skills/sku-snap/SKILL.md) | Agent Skill for Claude |

## Contributing

Issues and PRs welcome. Read [Rules.md](Rules.md) first: stdlib only, flag rather than guess, a test for every change, and no real customer data in examples.

## Licence

[MIT](LICENSE) © 2026 Aagam Shah. Independent student project; not affiliated with any company mentioned in the docs.
