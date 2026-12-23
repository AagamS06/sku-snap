# Memory (handoff)

Build status: active

**sku-snap**: offline Python CLI that turns messy B2B order texts/emails into catalog-matched lines, flags what needs a human (SS001 to SS014), drafts the clarification message, exports ERP-ready CSV. Stdlib only. v0.3.0.

## Decisions (and why)
- **Rules, not an LLM, in the core**: deterministic, explainable, offline, free. LLM is a roadmap opt-in.
- **Flag over guess**: ambiguity → SS002 with candidates; history may break a tie only when exactly one candidate was ordered before (SS011).
- **Plain files as state** (catalog.csv, aliases.csv, history.jsonl): reps can read and edit them; no DB.
- **Exit codes 0/1/2**: 1 = needs review (not an error) so pipelines can route it.
- **Multilingual via aliases only**: no translation model; honest about it.
- **Benchmark with a held-out split** (`bench/`): dev cases 01-26 may drive fixes; held-out h01-h14 were written after the v0.2.0 fixes; their misses were fixed in v0.3.0, so they are now regression cases. n01-n12 (second held-out) were written before the v0.3.0 fixes were coded and must not be tuned against until the next batch exists. Report each set. "Unsafe lines" (ok-but-wrong + silently dropped) is the headline metric.
- **"fresh" is a soft word, not a stopword** (v0.2.0): it was hiding the difference between Fresh and Shredded Mozzarella. In a phrase it only counts if the target has it.
- **Catalog checks are a separate id space** (CC001-CC008, error|warn) so the SS rule ids and JSON contract of `match` stay unchanged.
- **Ranges and vague amounts are never guessed** (v0.3.0): `3-4 cs`, `2 to 3 bags`, "a few", "several", "some" keep qty None, carry a `qty_hint`, are never dropped as chatter and get SS003 with the reason. "a couple" = 2 (common order-desk usage).
- **Unsafe includes wrong qty/unit** (v0.3.0): an ok line with the right SKU but wrong quantity ships wrong, so the bench counts it.
- **Agent Skill shipped** at `skills/sku-snap/SKILL.md`, zipped as `sku-snap-skill.zip` on each release.

## Status
- **Done**: Phase 0 + Phase 1 (v0.1.0). v0.2.0 (build session 2026-11-18): `bench` command + 40-case fictional benchmark (all 98.4% SKU acc., held-out 94.7%, 2 unsafe), `check-catalog` (CC001-CC008), polite-request filler fix ("could you send ..."), soft-word scoring fix (fresh), seeded fuzz test (1,000 orders), ruff in CI, CI runs check-catalog + bench gate (`--min-sku-accuracy 0.97 --max-unsafe 2`). 52 tests.
- v0.3.0 (build session 2026-12-23, project resumed): fixed all five v0.2.0 held-out misses (qty marker, a couple / a few / several, mixed fractions, ranges → SS003, Spanish units bolsa/botella/libra/docena/manojo/galón); new held-out batch n01-n12 (v0.2.0: 73.1% SKU, 6 unsafe → v0.3.0: 96.2%, 1 unsafe); bench unsafe metric counts wrong qty/unit; CI gate `--max-unsafe 1`. 73 tests.
- **In progress**: nothing.
- **Next**: numbered-list markers (n11 `3) 10 lb salmon` read as 3 lb = unsafe) and `order #4471` / phone numbers as chatter (n07); then write a THIRD held-out batch before claiming better numbers and tighten CI to `--max-unsafe 0`. Then configurable thresholds per catalog, CJK number words, then Phase 3 web review queue.
- **Backlog**: web review queue, OCR extra, ERP export profiles, substitutions, PyPI.

## Needs Aagam
- Publish to PyPI (his account); feedback from 3 real order desks.

## Open questions
- Default for bare counts ("120 eggs"): keep SS014 review, or infer pack units when qty ≥ pack size?
- Should `learn` also write history, or keep history to confirmed orders only?
- Which ERP import formats matter most to small distributors?

## Links
[PRD](PRD.md) · [Architecture](Architecture.md) · [Rules](Rules.md) · [Phases](Phases.md) · [Design](Design.md) · [README](README.md) · [Skill](skills/sku-snap/SKILL.md)
