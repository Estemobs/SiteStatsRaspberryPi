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
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_data_timestamp ON data(timestamp);
"""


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
        conn.commit()


def insert_measurement(temperature, cpu_usage, ram_usage, ping_time):
    """Insère une mesure et purge celles qui dépassent la durée de rétention."""
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO data (temperature, cpu_usage, ram_usage, ping_time) VALUES (?, ?, ?, ?)",
            (temperature, cpu_usage, ram_usage, ping_time),
        )
        if settings.retention_days > 0:
            conn.execute(
                "DELETE FROM data WHERE timestamp < datetime('now', ?)",
                (f"-{settings.retention_days} days",),
            )
        conn.commit()


def get_latest():
    with get_connection() as conn:
        cursor = conn.execute(
            "SELECT temperature, cpu_usage, ram_usage, ping_time FROM data ORDER BY timestamp DESC, id DESC LIMIT 1"
        )
        return cursor.fetchone()
