from pathlib import Path
import sqlite3

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "urban_pulse.db"

def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_connection() as conn:
        conn.execute("""
        CREATE TABLE IF NOT EXISTS measurements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            latitude REAL NOT NULL,
            longitude REAL NOT NULL,
            temperature REAL NOT NULL,
            humidity REAL NOT NULL
        )
        """)
        conn.commit()

def insert_measurement(m):
    with get_connection() as conn:
        cur = conn.execute("""
            INSERT INTO measurements
            (device_id, timestamp, latitude, longitude, temperature, humidity)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (m["device_id"], m["timestamp"], m["latitude"], m["longitude"],
              m["temperature"], m["humidity"]))
        conn.commit()
        return cur.lastrowid

def get_measurements(limit=1000):
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT * FROM measurements
            ORDER BY timestamp DESC
            LIMIT ?
        """, (limit,)).fetchall()
        return [dict(r) for r in rows]
