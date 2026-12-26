"""FeatureGuard: reconstruct what a model could have known."""
import json
import random
from bisect import bisect_right


class FeatureGuard:
    """Immutable input snapshot. Rows are (entity, event, available, value)."""

    def __init__(self, rows):
        self.index = {}
        seen = set()
        for entity, event, available, value in rows:
            key = entity, event, available
            if available < event or key in seen:
                raise ValueError("invalid availability or duplicate revision")
            seen.add(key)
            self.index.setdefault(entity, []).append((available, event, value))
        for entity, entries in self.index.items():
            times, winners = [], []
            for available, event, value in sorted(entries):
                if not winners or event >= winners[-1][0]:
                    times.append(available)
                    winners.append((event, available, value))
            self.index[entity] = times, winners

    def lookup(self, entity, cutoff):
        times, winners = self.index.get(entity, ([], []))
        pos = bisect_right(times, cutoff)
        return winners[pos - 1] if pos else None


def baseline(rows, entity, cutoff):
    return max(((t, a, v) for k, t, a, v in rows
                if k == entity and t <= cutoff), default=None)


def oracle(rows, entity, cutoff):
    eligible = {}
    for key, event, available, value in rows:
        if key == entity and event <= cutoff and available <= cutoff:
            eligible.setdefault(event, {})[available] = value
    if eligible:
        event = max(eligible)
        revision = max(eligible[event])
        return event, revision, eligible[event][revision]
    return None


def fixture(delay):
    rng = random.Random(241)
    rows = []
    for key in range(8):
        for t in range(0, 120, 4):
            arrival = t + rng.randint(0, delay)
            rows.append((key, t, arrival, rng.randrange(100)))
            if delay and t % 12 == 0:
                rows.append((key, t, arrival + 3, rng.randrange(100)))
    rng.shuffle(rows)
    return rows


def benchmark():
    count = leaked = exposed = errors = control = 0
    for delay in (0, 3, 15):
        rows = fixture(delay)
        index = FeatureGuard(rows)
        for key in range(8):
            for cutoff in range(120):
                naive = baseline(rows, key, cutoff)
                actual = index.lookup(key, cutoff)
                count += 1
                leaked += int(naive is not None and naive[1] > cutoff)
                exposed += int(actual is not None and actual[1] > cutoff)
                errors += actual != oracle(rows, key, cutoff)
                control += delay == 0 and actual != naive
    gain = (leaked - exposed) / count
    return dict(queries=count, baseline_leaks=leaked, guarded_leaks=exposed,
                oracle_errors=errors, control_errors=control, reduction=gain,
                passes=int(not (errors or exposed or control) and gain >= 0.05))


if __name__ == "__main__":
    print(json.dumps(benchmark(), sort_keys=True))
