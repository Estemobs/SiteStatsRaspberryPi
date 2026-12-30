import sqlite3
from contextlib import contextmanager

from config import settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS data (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    temperature REAL,
    cpu_usage REAL,
    ram_usage REAL,
    ping_time REAL,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    host TEXT
);
CREATE INDEX IF NOT EXISTS idx_data_timestamp ON data(timestamp);
"""


# Measurement columns, in display order
METRICS = ("temperature", "cpu_usage", "ram_usage", "ping_time")


@contextmanager
def get_connection():
    conn = sqlite3.connect(settings.db_path)
    try:
        yield conn
    finally:
        conn.close()


def init_db():
    with get_connection() as conn:
        conn.executescript(SCHEMA)
        # Databases created before version 1.1: their rows keep host = NULL, because nothing
        # says which machine they come from.
        conn.execute("BEGIN IMMEDIATE")
        if "host" not in [column[1] for column in conn.execute("PRAGMA table_info(data)")]:
            conn.execute("ALTER TABLE data ADD COLUMN host TEXT")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_data_host ON data(host, id)")
        conn.commit()


def insert_measurement(host, temperature, cpu_usage, ram_usage, ping_time):
    """Insert a measurement and purge those older than the retention period."""
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO data (host, temperature, cpu_usage, ram_usage, ping_time) VALUES (?, ?, ?, ?, ?)",
            (host, temperature, cpu_usage, ram_usage, ping_time),
        )
        if settings.retention_days > 0:
            conn.execute(
                "DELETE FROM data WHERE timestamp < datetime('now', ?)",
                (f"-{settings.retention_days} days",),
            )
        conn.commit()


def get_latest():
    """Last measurement of each machine, by name.

    Old rows without a name are only used until a named machine has sent a measurement.
    """
    with get_connection() as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT host, temperature, cpu_usage, ram_usage, ping_time, timestamp FROM data"
            " WHERE id IN (SELECT MAX(id) FROM data GROUP BY host) ORDER BY host"
        ).fetchall()
    return [row for row in rows if row["host"] is not None] or rows


def get_history(seconds, bucket):
    """Averages over the last ``seconds`` seconds, per machine and per slice of ``bucket`` seconds.

    Returns ``{host: [(slice start in Unix seconds, temperature, cpu, ram, ping), ...]}``.
    """
    # Old versions may have written an error message in a column: AVG would count it as 0
    averages = ", ".join(
        f"AVG(CASE WHEN typeof({column}) IN ('integer', 'real') THEN {column} END)" for column in METRICS
    )
    query = (
        f"SELECT host, CAST(strftime('%s', timestamp) AS INTEGER) / :bucket * :bucket AS start, {averages}"  # nosec B608
        " FROM data WHERE timestamp >= datetime('now', :since) GROUP BY host, start ORDER BY host, start"
    )
    history = {}
    with get_connection() as conn:
        for host, *point in conn.execute(query, {"bucket": bucket, "since": f"-{seconds} seconds"}):
            history.setdefault(host, []).append(point)
    return history
