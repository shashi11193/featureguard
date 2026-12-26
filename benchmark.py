"""Generate the committed accuracy breakdown, with no third-party packages."""
import json
from featureguard import FeatureGuard, baseline, benchmark, fixture, oracle


def breakdown():
    results = []
    for delay in (0, 3, 15):
        rows = fixture(delay)
        index = FeatureGuard(rows)
        leaks = guarded = errors = count = 0
        for entity in range(8):
            for cutoff in range(120):
                naive = baseline(rows, entity, cutoff)
                visible = index.lookup(entity, cutoff)
                count += 1
                leaks += int(naive is not None and naive[1] > cutoff)
                guarded += int(visible is not None and visible[1] > cutoff)
                errors += visible != oracle(rows, entity, cutoff)
        results.append(dict(max_delay=delay, rows=len(rows), queries=count,
                            baseline_leaks=leaks, guarded_leaks=guarded,
                            oracle_errors=errors))
    return dict(seed=241, regimes=results, aggregate=benchmark())


if __name__ == '__main__':
    print(json.dumps(breakdown(), indent=2, sort_keys=True))
