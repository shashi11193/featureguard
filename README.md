# FeatureGuard

[![Reproduce benchmark](https://github.com/shashi11193/featureguard/actions/workflows/checks.yml/badge.svg)](https://github.com/shashi11193/featureguard/actions/workflows/checks.yml)

**What could your model actually know when it made a prediction?**

A payment recorded at 09:00 first reaches the warehouse at 09:02. At 09:05, a correction doubles its value. If you rebuild a 09:03 training example from the latest table, the corrected amount looks valid because the event still says 09:00.

FeatureGuard keeps both clocks. This dependency-free Python reference implementation reconstructs the latest visible value for one feature per entity.

| Prediction time | Event-time-only lookup | FeatureGuard | Why |
|---|---:|---:|---|
| 09:01 | 20 | Missing | No version has arrived |
| 09:03 | 20 | 10 | Only the original is visible |
| 09:05 | 20 | 20 | The correction is now available |

## Try it in a minute

Use Python 3.12 from the repository root. No install, API keys or data downloads required.

```bash
git clone https://github.com/shashi11193/featureguard.git
cd featureguard
python -m unittest -v
python benchmark.py
```

Times below are minutes since 09:00. Each tuple holds an entity, event time, availability time and value.

```python
from featureguard import FeatureGuard

amount = FeatureGuard([
    ("order-42", 0, 2, 10),
    ("order-42", 0, 5, 20),
])

assert amount.lookup("order-42", 1) is None
assert amount.lookup("order-42", 3) == (0, 2, 10)
assert amount.lookup("order-42", 5) == (0, 5, 20)
```

## Correctness benchmark

**1,356 of 2,880** baseline lookups exposed future information. FeatureGuard exposed **0** and matched an independent exhaustive reference on every query. These are synthetic results for a deliberately vulnerable baseline.

| First arrival delay | Queries | Baseline leaks | FeatureGuard leaks | Reference mismatches |
|---|---:|---:|---:|---:|
| Immediate, no corrections | 960 | 0 | 0 | 0 |
| 0–3 ticks | 960 | 513 | 0 | 0 |
| 0–15 ticks | 960 | 843 | 0 | 0 |
| **All regimes** | **2,880** | **1,356** | **0** | **0** |

[Raw results](results.json) · [Benchmark runner](benchmark.py) · [Tests](test_featureguard.py)

**Design.** Seed 241 generates eight entities with an event every four ticks. Delayed regimes add a revision three ticks after first arrival for every third event. Both methods query the same shuffled records at each integer cutoff from 0 through 119. A leak means the returned revision arrived after the cutoff.

**Decision rule.** Require zero future exposures, zero mismatches against the exhaustive reference, exact agreement with the immediate control and at least a five percentage point reduction in exposure. Observed reduction was 47.08 percentage points. The test suite also checks all 1,024 subsets of ten valid event/arrival pairs over four ticks at six cutoffs each.

## How the index works

1. Group revisions by entity and sort each history by availability, then event time.
2. Keep an update if its event is newer than the current winner or revises that same event. A late older event cannot displace a newer one.
3. Binary-search the retained availability times for the rightmost entry at or before the prediction cutoff. This includes exact ties.

For **n** input rows the build takes O(n log n) time and O(n) space. A lookup takes O(log k) time for **k** retained updates for the entity after dictionary lookup. Rebuild the snapshot when new data arrives.

## Where it can fail

- Use the first time each revision was usable by the prediction system. Overwriting that timestamp during a backfill destroys the history needed for reconstruction.
- Use a common integer clock and unique (entity, event, availability) keys. Duplicate keys and availability before the event raise `ValueError`.
- Deletions, feature dependencies, clock skew and distributed serving are outside this model. The benchmark measures correctness on synthetic inputs. Production performance and downstream prediction quality remain untested.

## Reproduce or challenge the result

Run `python benchmark.py > actual.json` and `diff -u results.json actual.json`. CI runs the same comparison on pushes and pull requests. For a counterexample, include a minimal synthetic history, cutoff, expected tuple and actual output. Keep customer data out of issues.

Developed with AI assistance. The original benchmark above is synthetic. The separate release replay uses public observations.

## Real payroll revisions and DuckDB

In 16 of 308 months, the first and third growth estimates had opposite signs. [Replay both published datasets](REPLAY.md) and see how a revision changes the answer at a specific cutoff. The optional DuckDB implementation compares batch lookups with Python from 1,000 to 1,000,000 rows.

```bash
python replay.py
python -m pip install -r requirements-duckdb.txt
python -m unittest -v
python scale.py --duckdb
```
