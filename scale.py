"""Compare materialized in-memory inputs. Report medians, never gate on speed."""
import argparse
import gc
from statistics import median
from time import perf_counter

from featureguard import FeatureGuard


def measure(size, repeats, sql):
    rows = [(i % 100, i//100, i//100 + (i*17 % 13), i) for i in range(size)]
    queries = [(i, i % 100, (i*37) % (size//100+13)) for i in range(10000)]
    if sql:
        import duckdb
        import duckguard
        con = duckdb.connect(config={"threads": 1})
        con.execute("""
            CREATE TABLE revisions AS SELECT i%100 AS entity, i//100 AS event_tick,
              i//100 + i*17%13 AS available_tick, i AS feature_value
            FROM range(?) AS r(i)
        """, [size])
        con.execute("""
            CREATE TABLE requests AS SELECT i AS request_id, i%100 AS entity,
              i*37 % ? AS cutoff FROM range(10000) AS r(i)
        """, [size//100+13])
    samples = []
    for run in range(repeats+1):
        gc.collect()
        start = perf_counter()
        index = FeatureGuard(rows)
        built = perf_counter()
        expected = [(i, *(index.lookup(k, t) or (None, None, None))) for i, k, t in queries]
        times = [built-start, perf_counter()-built]
        del index
        if sql:
            start = perf_counter()
            duckguard.build(con)
            built = perf_counter()
            actual = duckguard.lookup(con)
            times.extend([built-start, perf_counter()-built])
            if actual != expected:
                raise AssertionError("SQL differs from Python")
        if run:
            samples.append(times)
    if sql:
        con.close()
    print(size, *(round(median(column)*1000, 2) for column in zip(*samples)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--duckdb", action="store_true")
    args = parser.parse_args()
    print("rows python_build_ms python_query_ms" +
          (" sql_build_ms sql_query_ms" if args.duckdb else ""))
    for n in (1000, 10000, 100000, 1000000):
        measure(n, 3, args.duckdb)
