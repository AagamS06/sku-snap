# sku-snap benchmark

A hand-labelled set of **fictional** orders for a fictional food distributor (no real customers, prices or orders). It measures how often sku-snap gets an order line right, and how often it gets one wrong *without flagging it*, which is the number that matters for an order desk.

```bash
sku-snap bench bench                    # all 52 cases
sku-snap bench bench --cases 'h*'       # only the held-out cases
sku-snap bench bench --verbose          # list every mismatch
sku-snap bench bench --format json      # machine-readable
sku-snap bench bench --min-sku-accuracy 0.97 --max-unsafe 1   # what CI runs; exit 1 if it regresses
```

## What's in it

| File | What it is |
|---|---|
| `catalog.csv` | 33 SKUs: produce, dry goods, seafood, cheese, dairy, oil, meat; pack sizes, multilingual aliases, 2 out of stock |
| `aliases.csv` | per-customer phrases (`tavola`, `pho-saigon`) and one global alias |
| `history.jsonl` | confirmed past orders for three customers (repeat orders, tie-breaks) |
| `cases/<id>.txt` | the raw order text, as a customer would send it |
| `cases/<id>.json` | what a careful rep expects for each line: `sku` (or `null`), `qty`, `unit`, the exact flag ids, and how many chatter lines should be ignored |

**Two groups of cases, kept apart on purpose:**

- `01`–`26` (85 lines): the development set, written first. Running it found two real bugs, which v0.2.0 fixes ("fresh" made "mozzarella" silently prefer *Fresh* Mozzarella; "Could you send 2 cs romaine" was dropped as chatter).
- `h01`–`h14` (38 lines): the first held-out set, written **after** those fixes and scored once against v0.2.0. Its misses were then fixed in v0.3.0, so it is now a regression set, not an honest estimate.
- `n01`–`n12` (26 lines): the second held-out set, written **before** the v0.3.0 fixes were coded and not tuned against. Its v0.3.0 numbers are the current honest estimate. Its remaining miss (numbered lists) will be fixed next, after which a new held-out batch is needed.

## Metrics

Expected and predicted lines are aligned by SKU sequence, so one dropped line does not shift every later comparison.

- **sku accuracy**: the predicted SKU equals the label (`null` = "should not be matched").
- **line accuracy**: SKU, quantity, unit and the exact flag set all match.
- **status accuracy**: ok vs review agrees.
- **unsafe lines**: lines marked `ok` whose SKU, quantity or unit is wrong, or that should have been reviewed, plus lines silently missing from the output. (v0.3.0 added the quantity and unit part: before, `10 lb` read as `3 lb` without a flag did not count as unsafe.) An unsafe line is an item that ships wrong (or not at all) without anyone looking.
- **per-rule precision / recall** for every flag id.

## Results (v0.3.0)

| Set | Cases | Lines | SKU acc. | Line acc. | Status acc. | Unsafe |
|---|---|---|---|---|---|---|
| Development (`01`–`26`) | 26 | 85 | 100.0% | 100.0% | 100.0% | 0 |
| First held-out (`h01`–`h14`), now regression | 14 | 38 | 100.0% | 100.0% | 100.0% | 0 |
| **Second held-out (`n01`–`n12`)** | 12 | 26 | **96.2%** | 84.6% | 88.5% | **1** |
| All | 52 | 149 | 99.3% | 97.3% | 98.0% | 1 |

The second held-out set scored 73.1% SKU accuracy and 6 unsafe lines on v0.2.0 (with the stricter metric), and 96.2% / 1 on v0.3.0. Every review rule that fired was right (precision 100% for SS001 to SS009 and SS014).

What v0.3.0 fixed (all v0.2.0 held-out misses):

| Order text | v0.2.0 | v0.3.0 |
|---|---|---|
| `qty 2 cs iceberg`, `Qty: 3 cs avocados` | **dropped as chatter** | 2 cs / 3 cs |
| `a couple bags of rice`, `a couple of cases iceberg` | **dropped as chatter** | 2 bag / 2 cs |
| `a few cases of limes`, `several bags of rice` | **dropped as chatter** | SS003 "how many?" ('a few' is not a number) |
| `2 1/2 cs lemons`, `3 ½ cs romaine` | 2 cs / 3 cs, SS010 | 2.5 cs / 3.5 cs, SS009 "round?" |
| `3-4 cs romaine`, `2 to 3 bags flour` | 3 cs / unknown item | SS003 "how many?" (a range (3-4) was given) |
| `tres bolsas harina` | right SKU, SS010 | 3 bag, no flag (bolsa, botella, libra, docena, manojo, galón added) |

Still open (second held-out set, not tuned against):

| Case | Order text | What happens | Planned fix |
|---|---|---|---|
| n11 | `3) 10 lb atlantic salmon` | **read as 3 lb, no review flag** (unsafe) | strip list markers (`1)`, `2.`, `#3`) before reading the quantity |
| n11 | `1) 2 cs romaine` | read as 1 cs with SS010 (flagged, so not unsafe) | same |
| n07 | `order #4471` | an extra SS001 review line instead of being ignored | treat `order #`, phone numbers and dates as chatter |

## Adding a case

1. Write the order as `cases/<id>.txt` (fictional names only).
2. Write `cases/<id>.json` with what a careful rep would want, **before** running the tool:

```json
{"customer": "tavola", "ignored": 1,
 "lines": [{"sku": "PRD-ROM-24", "qty": 3, "unit": "cs", "flags": []},
           {"sku": null, "qty": 5, "unit": "lb", "flags": ["SS002"]}]}
```

3. Run `sku-snap bench bench --cases '<id>' --verbose`. If the tool disagrees, decide whether the label or the tool is wrong; only fix the label if *it* was the mistake.
