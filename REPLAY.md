# Replaying revised payroll data

Run `python replay.py` with the standard library. Each observation month is a separate entity so we can ask how estimates for that same month changed.

| Source and measure | Months | First vs third differed | Opposite signs | Lookup checks |
|---|---:|---:|---:|---:|
| Philadelphia Fed, annualized growth | 308 | 308 | 16 | 1,540 |
| BLS, change in thousands of jobs | 12 | 12 | 0 | 60 |

In October 2024 the BLS first estimate was +12 thousand jobs. The second was +36 thousand and the third was +43 thousand. A training example built at first release would overstate the change by 31 thousand if it used the third estimate.

## Data provenance and limits

- [Philadelphia Fed EMPLOY](https://www.philadelphiafed.org/surveys-and-data/real-time-data-research/employ), monthly seasonally adjusted nonfarm payroll growth at annual rates in percentage points. [Frozen extract](data/payroll.csv) from the Axiom payroll study, January 2000 through December 2025. Four months without complete first/third pairs are excluded. Values are recorded to four decimal places.
- [BLS CES revisions](https://www.bls.gov/web/empsit/cesnaicsrev.htm), seasonally adjusted monthly changes in nonfarm payroll employment. [2024 extract](data/jobs.csv) uses the first three estimates in thousands, excluding later benchmark revisions.

These are overlapping views of US payrolls. They do not establish generalization to other domains. Values are observed, timing is modeled. Event tick 0 denotes the reference month. Ticks 1–3 represent release order, not calendar dates. Where the second estimate is absent the first remains visible until tick 3. Tests compare cutoffs 0 through 4 against the exhaustive reference. A reversal requires strictly opposite signs.

## DuckDB batch example

In a virtual environment run `python -m pip install -r requirements-duckdb.txt`. The Python reference remains dependency-free.

```python
import duckdb
import duckguard

with duckdb.connect() as con:
    con.execute("""
        CREATE TABLE revisions AS
        SELECT month AS entity, 0 AS event_tick, r AS available_tick, v AS feature_value
        FROM read_csv_auto('data/jobs.csv', all_varchar=true),
        LATERAL (VALUES (1, "first"::INTEGER), (2, "second"::INTEGER),
                        (3, "third"::INTEGER)) AS releases(r, v)
    """)
    con.execute("""
        CREATE TABLE requests AS
        SELECT i AS request_id, '2024-10' AS entity, i AS cutoff
        FROM range(5) t(i)
    """)
    duckguard.build(con)
    print(duckguard.lookup(con))
```

Expected values in request order are missing, 12, 36, 43, 43. Use unique request IDs. The builder replaces the connection's temporary fg_index table. Rebuild after source changes. Stop on validation errors. At each availability tick, the window keeps the newest event seen so far. This prevents a late older observation from winning a naive availability join. An ASOF LEFT JOIN then preserves missing matches.

## Scaling methodology

Run `python scale.py --duckdb` or omit the flag for Python alone. Each size uses 100 entities, deterministic delays of 0–12 ticks and 10,000 requests. One warmup precedes three measured runs. Reported wall-clock medians separate index construction (including validation) from batch lookup (including result materialization). Inputs are already resident in memory. DuckDB uses one thread and sorts results into request order. Every SQL batch must exactly match Python. No timing threshold is enforced. Timing varies with hardware, memory and runtime. This measures a fixed query batch as history grows, not concurrent serving or disk I/O.

### Reference run

[GitHub Actions run 51895529192](https://github.com/shashi11193/featureguard/actions/runs/51895529192) · Ubuntu 24.04 hosted runner · Python 3.12 · DuckDB 1.3.2 · milliseconds, lower is faster.

| Rows | Python build | Python 10k lookups | DuckDB build | DuckDB 10k lookups |
|---:|---:|---:|---:|---:|
| 1,000 | 0.45 | 3.83 | 3.78 | 8.51 |
| 10,000 | 4.63 | 4.05 | 7.42 | 8.92 |
| 100,000 | 60.60 | 11.32 | 48.64 | 12.40 |
| 1,000,000 | 886.80 | 119.06 | 495.14 | 36.59 |

Python returned the batch faster through 100,000 rows. At one million rows DuckDB returned identical results in about 31% of the Python time. These four samples do not establish a universal crossover. For a deployment decision, repeat with representative entity skew, query volume, input conversion and memory limits.
