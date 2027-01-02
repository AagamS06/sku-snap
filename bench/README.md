# sku-snap benchmark

A hand-labelled set of **fictional** orders for a fictional food distributor (no real customers, prices or orders). It measures how often sku-snap gets an order line right, and how often it gets one wrong *without flagging it*, which is the number that matters for an order desk.

```bash
sku-snap bench bench                    # all 91 cases
sku-snap bench bench --cases 'w*'       # only the newest held-out batch
sku-snap bench bench --verbose          # list every mismatch
sku-snap bench bench --format json      # machine-readable
sku-snap bench bench --min-sku-accuracy 0.97 --max-unsafe 0   # what CI runs; exit 1 if it regresses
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
- `n01`–`n12` (25 lines): the second held-out set, written **before** the v0.3.0 fixes were coded and scored once on v0.3.0 (96.2% SKU, 1 unsafe). Its misses were fixed in v0.4.0, so it is now a regression set.
- `t01`–`t12` (27 lines): the third held-out set, written **before** the v0.4.0 fixes and scored once on v0.3.0 (78.1% SKU accuracy, 3 unsafe lines: numbered lists read the list number as the quantity). The v0.4.0 fixes were written with it in view, so it is now a regression set too.
- `u01`–`u08` (16 lines): the fourth held-out set, written **after** the v0.4.0 fixes were coded and scored once on v0.4.0 (93.8% SKU, 0 unsafe; one label fixed afterwards: `u01` has one chatter line, not two). Its misses were fixed in v0.5.0, so it is now a regression set.
- `v01`–`v10` (22 lines): the fifth held-out set, written **before** the v0.5.0 fixes were coded and scored once on v0.4.0 (91.3% SKU, 65.2% line accuracy, 0 unsafe). The v0.5.0 fixes were written with it in view, so it is now a regression set.
- `w01`–`w09` (16 lines): the sixth held-out set, written **after** the v0.5.0 fixes were coded and scored once. Its numbers are the current honest estimate; do not tune against it until a seventh batch exists.

## Metrics

Expected and predicted lines are aligned by SKU sequence, so one dropped line does not shift every later comparison.

- **sku accuracy**: the predicted SKU equals the label (`null` = "should not be matched").
- **line accuracy**: SKU, quantity, unit and the exact flag set all match.
- **status accuracy**: ok vs review agrees.
- **unsafe lines**: lines marked `ok` whose SKU, quantity or unit is wrong, or that should have been reviewed, plus lines silently missing from the output. (v0.3.0 added the quantity and unit part: before, `10 lb` read as `3 lb` without a flag did not count as unsafe.) An unsafe line is an item that ships wrong (or not at all) without anyone looking.
- **per-rule precision / recall** for every flag id.

## Results (v0.5.0)

| Set | Cases | Lines | SKU acc. | Line acc. | Status acc. | Unsafe |
|---|---|---|---|---|---|---|
| Development (`01`–`26`) | 26 | 85 | 100.0% | 100.0% | 100.0% | 0 |
| Held-out `h`, `n`, `t` (regression) | 38 | 90 | 100.0% | 100.0% | 100.0% | 0 |
| Fourth held-out (`u01`–`u08`), now regression | 8 | 15 | 100.0% | 100.0% | 100.0% | 0 |
| Fifth held-out (`v01`–`v10`), now regression | 10 | 22 | 100.0% | 100.0% | 100.0% | 0 |
| **Sixth held-out (`w01`–`w09`)** | 9 | 16 | **100.0%** | 93.8% | 93.8% | **0** |
| All | 91 | 228 | 100.0% | 99.6% | 99.6% | 0 |

The fifth set scored 91.3% SKU accuracy on v0.4.0 (one line, `1 x 25lb bag sugar`, matched Grated Parmesan, but with a review flag), with 0 unsafe lines; the fourth scored 93.8% / 0. CI still fails on any unsafe line.

What v0.5.0 fixed:

| Order text | v0.4.0 | v0.5.0 |
|---|---|---|
| `1 - 3 cs romaine` / `2 - 2 cs lemons` (numbered 1, 2) | no qty, SS003 "range" | 3 cs / 2 cs (a lone `1 - 2 cs iceberg` is still SS003) |
| `#1 2 cs iceberg`, `#1 romaine 2 cs` / `#2 ...` | no qty, SS003 + SS010 | 2 cs (`#10 can tomatoes` alone is left alone) |
| `2 x 50lb flour`, `3 x 5lb bags shredded mozz` | right qty, SS010 + SS012 | 2 bag / 3 bag, no flag |
| `2 x 25lb flour` (catalog: 50 lb bag) | SS010 + SS012 | **SS015** "ordered 25 lb packs; DRY-FLR-50 is 50 lb per bag" |
| `1 x 25lb bag sugar` | **Grated Parmesan**, SS010 | Granulated Sugar 25lb, no flag |
| `Call Sam on +61 2 9555 0199 re invoice 5521`, `ref job 4471` | extra SS001 line (qty 61 / 4471) | ignored as chatter |
| `also 1 more cs romaine` | SS010 + SS012 | 1 cs (SS007: romaine is on two lines) |

Still open (sixth held-out set, not tuned against):

| Case | Order text | What happens | Planned fix |
|---|---|---|---|
| w08 | `2 x 2lb smoked salmon` (catalog: `Smoked Salmon Sliced 2lb`, sold `ea`, no `pack_size`) | SS015 review (flagged, safe) | read a size from the catalog name, or have `check-catalog` warn when a name has a size but `pack_size` is empty |

### What v0.4.0 fixed

| Order text | v0.3.0 | v0.4.0 |
|---|---|---|
| `3) 10 lb atlantic salmon`, `1) 10# atlantic salmon` | **3 lb / 1 lb, marked ok** (unsafe) | 10 lb |
| `1. 2 cs romaine`, `(1) 4 bags flour` | 1 cs + SS010 / no qty + SS003 | 2 cs / 4 bag |
| `- 1) romaine` | **1 cs, marked ok** (unsafe) | SS003 "how many?" |
| `order #4471`, `order no. 88`, `Ref: TV-2291`, `acct 30217` | SS001 line with qty 4471 / 88 / 2291 | ignored as chatter |
| `PO 5521: 2 cs cherry tomatoes` | no qty, SS003 + SS010 | 2 cs |
| `ring 0412 345 678`, `for Fri 19/12:`, `Order for 22/12/2026` | SS001 line with qty 678 / 1.58 / 0.006 | ignored as chatter |

Open after v0.4.0 (fourth held-out set; all fixed in v0.5.0):

| Case | Order text | What happens | Planned fix |
|---|---|---|---|
| u01 | `1 - 3 cs romaine` (dash-numbered list) | read as the range 1-3, SS003 (flagged, safe) | read `N - ` as a list marker when every line in the message starts that way |
| u04 | `#1 2 cs iceberg` | no qty, SS003 + SS010 (flagged) | `#N` followed by a quantity is a list marker (`10#` stays pounds) |
| u07 | `3. 2 x 50lb flour` | right qty, SS010 + SS012 (flagged) | read `x 50lb` as the pack size |
| u08 | `Call Sam on +61 2 9555 0199 re invoice 5521` | split at `+`, extra SS001 line | don't split on `+` inside a phone number |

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

Open after v0.3.0 (second held-out set; all fixed in v0.4.0):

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
