"""Store only numerical telemetry, request IDs, mode and feedback in SQLite."""

import math
from uuid import uuid4


class Metrics:
    def __init__(self, library):
        self.db = library.connection
        with self.db() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS queries(
                    id TEXT PRIMARY KEY, created TEXT DEFAULT CURRENT_TIMESTAMP,
                    mode TEXT NOT NULL, ms REAL NOT NULL, cached INTEGER NOT NULL,
                    refused INTEGER NOT NULL, cost REAL, fallback INTEGER NOT NULL,
                    rating INTEGER CHECK (rating IN (-1,1)));
                CREATE TABLE IF NOT EXISTS counters(
                    name TEXT PRIMARY KEY, value INTEGER NOT NULL DEFAULT 0);
            """)

    def request(self, status):
        with self.db() as db:
            for name in (
                "requests",
                "errors" if status >= 500 else "rejected" if status >= 400 else "ok",
            ):
                db.execute(
                    """INSERT INTO counters VALUES(?,1)
                  ON CONFLICT(name) DO UPDATE SET value=value+1""",
                    (name,),
                )

    def record(self, mode, ms, cached, refused, cost, fallback):
        key = uuid4().hex
        with self.db() as db:
            db.execute(
                """INSERT INTO queries(id,mode,ms,cached,refused,cost,fallback)
                     VALUES(?,?,?,?,?,?,?)""",
                (key, mode, ms, cached, refused, cost, fallback),
            )
            db.execute(
                "DELETE FROM queries WHERE rowid <= (SELECT max(rowid)-10000 FROM queries)"
            )
        return key

    def rate(self, key, rating):
        with self.db() as db:
            return db.execute(
                "UPDATE queries SET rating=? WHERE id=?", (rating, key)
            ).rowcount

    def summary(self):
        with self.db() as db:
            counters = dict(db.execute("SELECT name,value FROM counters"))
            rows = db.execute(
                "SELECT * FROM queries ORDER BY rowid DESC LIMIT 500"
            ).fetchall()
        n = len(rows)
        times = sorted(r["ms"] for r in rows)
        p95 = times[math.ceil(n * 0.95) - 1] if n else 0
        votes = [r["rating"] for r in rows if r["rating"]]
        known = [r["cost"] for r in rows if r["cost"] is not None]
        errors = counters.get("errors", 0) / max(1, counters.get("requests", 0))
        alerts = []
        if p95 > 2000:
            alerts.append("p95 response time exceeds 2 seconds.")
        if len(votes) >= 5 and votes.count(1) / len(votes) < 0.8:
            alerts.append("Fewer than 80% of rated answers were helpful.")
        if errors > 0.05:
            alerts.append("More than 5% of API requests returned server errors.")
        return {
            "queries": n,
            "p95_ms": p95,
            "latencies": [r["ms"] for r in rows[:40]][::-1],
            "cache_rate": sum(r["cached"] for r in rows) / max(1, n),
            "abstentions": sum(r["refused"] for r in rows),
            "fallbacks": sum(r["fallback"] for r in rows),
            "cost_per_query": sum(known) / max(n, 1) if len(known) == n else None,
            "helpful": votes.count(1),
            "ratings": len(votes),
            "http": counters,
            "error_rate": errors,
            "alerts": alerts,
        }
