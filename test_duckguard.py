import unittest
from importlib.util import find_spec

import duckguard
from featureguard import oracle
from replay import inputs, replay


class ReleaseTests(unittest.TestCase):
    def test_revisions(self):
        self.assertEqual(replay("payroll.csv")["sign_reversals"], 16)
        self.assertEqual(replay("jobs.csv")["changed_values"], 12)


@unittest.skipUnless(find_spec("duckdb"), "install requirements-duckdb.txt")
class SQLTests(unittest.TestCase):
    def setUp(self):
        import duckdb
        self.con = duckdb.connect()
        self.addCleanup(self.con.close)
        self.con.execute("""
            CREATE TABLE revisions(entity VARCHAR, event_tick BIGINT,
                available_tick BIGINT, feature_value DOUBLE);
            CREATE TABLE requests(request_id BIGINT, entity VARCHAR, cutoff BIGINT)
        """)

    def compare(self, rows, queries):
        self.con.executemany("INSERT INTO revisions VALUES (?, ?, ?, ?)", rows)
        self.con.executemany("INSERT INTO requests VALUES (?, ?, ?)",
                             [(i, *q) for i, q in enumerate(queries)])
        duckguard.build(self.con)
        expected = [(i, *(oracle(rows, *q) or (None, None, None)))
                    for i, q in enumerate(queries)]
        self.assertEqual(duckguard.lookup(self.con), expected)

    def test_payroll(self):
        self.compare(*inputs("payroll.csv"))

    def test_jobs(self):
        self.compare(*inputs("jobs.csv"))

    def test_ties_and_late_revisions(self):
        self.compare([("a", 2, 4, 1), ("a", 3, 4, 0), ("a", 2, 5, 3),
                      ("a", 3, 6, 9)], [("a", i) for i in range(8)] + [("b", 6)])

    def test_invalid(self):
        for values in ("('a',2,1,0)", "('a',1,1,0),('a',1,1,1)"):
            self.con.execute("DELETE FROM revisions")
            self.con.execute("INSERT INTO revisions VALUES " + values)
            with self.assertRaises(ValueError):
                duckguard.build(self.con)
