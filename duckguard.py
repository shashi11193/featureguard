"""DuckDB batch lookup over revisions and requests, using a caller-owned connection."""

INDEX = """
CREATE OR REPLACE TEMP TABLE fg_index AS
WITH ranked AS (
    SELECT *, max(event_tick) OVER (
        PARTITION BY entity ORDER BY available_tick, event_tick
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS newest,
    row_number() OVER (
        PARTITION BY entity, available_tick ORDER BY event_tick DESC
    ) AS priority
    FROM revisions
)
SELECT entity, event_tick, available_tick, feature_value
FROM ranked WHERE event_tick = newest AND priority = 1
"""

LOOKUP = """
SELECT q.request_id, i.event_tick, i.available_tick, i.feature_value
FROM requests q ASOF LEFT JOIN fg_index i
ON q.entity = i.entity AND q.cutoff >= i.available_tick
ORDER BY q.request_id
"""


def build(con):
    invalid = con.execute("""
        SELECT 1 FROM revisions
        GROUP BY entity, event_tick, available_tick
        HAVING count(*) > 1 OR event_tick > available_tick
            OR entity IS NULL OR event_tick IS NULL OR available_tick IS NULL
        LIMIT 1
    """).fetchone()
    if invalid:
        raise ValueError("invalid or duplicate revision")
    con.execute(INDEX)


def lookup(con):
    return con.execute(LOOKUP).fetchall()
