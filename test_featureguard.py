import unittest
import featureguard as study


class Reconstruction(unittest.TestCase):
    def test_revision_boundary(self):
        rows = [('a', 2, 3, 5), ('a', 2, 9, 7)]
        idx = study.FeatureGuard(rows)
        self.assertIsNone(idx.lookup('a', 2))
        self.assertEqual(idx.lookup('a', 3), (2, 3, 5))
        self.assertEqual(idx.lookup('a', 9), (2, 9, 7))
        self.assertEqual(study.baseline(rows, 'a', 3), (2, 9, 7))

    def test_late_old_event_and_ties(self):
        rows = [(1, 5, 6, 0), (1, 3, 9, 4), (1, 4, 6, 2)]
        self.assertEqual(study.FeatureGuard(rows).lookup(1, 9), (5, 6, 0))

    def test_invalid(self):
        for rows in [[(0, 1, 0, 5)], [(0, 0, 0, 1), (0, 0, 0, 2)]]:
            with self.assertRaises(ValueError):
                study.FeatureGuard(rows)

    def test_isolation(self):
        idx = study.FeatureGuard([(2, 3, 4, 1)])
        self.assertIsNone(idx.lookup(1, 10))

    def test_future_invariance(self):
        rows = study.fixture(15)
        idx = study.FeatureGuard(reversed(rows))
        for cutoff in range(120):
            visible = [row for row in rows if row[2] <= cutoff]
            self.assertEqual(idx.lookup(2, cutoff), study.baseline(visible, 2, cutoff))

    def test_exhaustive_small_histories(self):
        from itertools import combinations
        candidates = [(1, t, a, 10*t+a) for t in range(4) for a in range(t, 4)]
        for size in range(len(candidates)+1):
            for rows in combinations(candidates, size):
                idx = study.FeatureGuard(reversed(rows))
                for cutoff in range(-1, 5):
                    expected = study.oracle(rows, 1, cutoff)
                    self.assertEqual(idx.lookup(1, cutoff), expected)

    def test_benchmark(self):
        self.assertEqual(study.benchmark()['passes'], 1)
