"""Replay published payroll estimates on a modeled release clock."""
import csv
from pathlib import Path
from featureguard import FeatureGuard, baseline, oracle


def inputs(name):
    rows, queries = [], []
    with (Path(__file__).parent / "data" / name).open() as f:
        for record in csv.DictReader(f):
            month = record["month"]
            for tick, field in enumerate(("first", "second", "third"), 1):
                if field in record:
                    rows.append((month, 0, tick, float(record[field])))
            queries.extend((month, tick) for tick in range(5))
    return rows, queries


def replay(name):
    rows, queries = inputs(name)
    idx = FeatureGuard(rows)
    changes = reversals = 0
    for key, cutoff in queries:
        actual = idx.lookup(key, cutoff)
        if actual != oracle(rows, key, cutoff):
            raise AssertionError((key, cutoff))
        if cutoff == 1:
            hindsight = baseline(rows, key, cutoff)
            changes += actual[2] != hindsight[2]
            reversals += actual[2] * hindsight[2] < 0
    return dict(months=len(queries)//5, queries=len(queries),
                changed_values=changes, sign_reversals=reversals)


if __name__ == "__main__":
    for filename in ("payroll.csv", "jobs.csv"):
        print(filename, replay(filename))
