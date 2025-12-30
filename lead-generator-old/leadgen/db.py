import sqlite3
import json
from datetime import datetime
from pathlib import Path
from contextlib import contextmanager
from typing import Optional, Generator

from .config import cfg
from .utils import utc_now_iso

def get_db_path() -> Path:
    return Path(cfg.get("database.path", "leads.db"))

def init_db():
    """Idempotent initialization of the database schema."""
    db_path = get_db_path()
    
    # Ensure parent directory exists
    if db_path.parent != Path("."):
        db_path.parent.mkdir(parents=True, exist_ok=True)
        
    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    
    # 1. lead_pool
    c.execute("""
    CREATE TABLE IF NOT EXISTS lead_pool (
        id INTEGER PRIMARY KEY,
        source TEXT NOT NULL,
        source_id TEXT NOT NULL,
        name TEXT NOT NULL,
        address_raw TEXT,
        address_norm TEXT,  -- JSON
        lat REAL,
        lon REAL,
        phone TEXT,
        website TEXT,
        industry TEXT,
        status TEXT DEFAULT 'new',
        created_at TEXT,
        updated_at TEXT,
        UNIQUE(source, source_id)
    );
    """)
    
    # 2. offreg_cursor
    c.execute("""
    CREATE TABLE IF NOT EXISTS offreg_cursor (
        cursor_name TEXT PRIMARY KEY,
        last_rowid INTEGER DEFAULT 0,
        updated_at TEXT
    );
    """)
    
    # 3. osm_tiles
    c.execute("""
    CREATE TABLE IF NOT EXISTS osm_tiles (
        tile_id INTEGER PRIMARY KEY,
        min_lat REAL,
        min_lon REAL,
        max_lat REAL,
        max_lon REAL,
        depth INTEGER,
        status TEXT DEFAULT 'pending', -- pending, processing, done, split, failed
        leads_found INTEGER DEFAULT 0,
        attempts INTEGER DEFAULT 0,
        last_error TEXT,
        updated_at TEXT
    );
    """)

    # 4. geocode_jobs
    c.execute("""
    CREATE TABLE IF NOT EXISTS geocode_jobs (
        job_id INTEGER PRIMARY KEY,
        address_hash TEXT UNIQUE,
        address_raw TEXT,
        provider TEXT,
        status TEXT DEFAULT 'pending', -- pending, doing, done, failed
        attempts INTEGER DEFAULT 0,
        next_run_at TEXT,
        result_lat REAL,
        result_lon REAL,
        result_meta TEXT, -- JSON
        created_at TEXT,
        updated_at TEXT
    );
    """)
    
    # 5. http_cache (Optional, but good for resilience)
    c.execute("""
    CREATE TABLE IF NOT EXISTS http_cache (
        cache_key TEXT PRIMARY KEY,
        url TEXT,
        status_code INTEGER,
        response_body BLOB,
        fetched_at TEXT
    );
    """)

    # 6. system_control
    c.execute("""
    CREATE TABLE IF NOT EXISTS system_control (
        key TEXT PRIMARY KEY,
        value TEXT,
        updated_at TEXT
    );
    """)
    # Ensure default status is running
    c.execute("INSERT OR IGNORE INTO system_control (key, value, updated_at) VALUES ('global_status', 'running', ?)", (utc_now_iso(),))

    conn.commit()
    conn.close()

def get_system_status() -> str:
    """Get global system status: running, paused, stopped."""
    with get_db() as conn:
        row = conn.execute("SELECT value FROM system_control WHERE key='global_status'").fetchone()
        return row["value"] if row else "running"

def set_system_status(status: str):
    """Set global system status."""
    if status not in ("running", "paused", "stopped"):
        raise ValueError(f"Invalid status: {status}")
    with get_db() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO system_control (key, value, updated_at) VALUES ('global_status', ?, ?)",
            (status, utc_now_iso())
        )


@contextmanager
def get_db() -> Generator[sqlite3.Connection, None, None]:
    """Provide a transactional scope around a series of operations."""
    path = get_db_path()
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row # Access columns by name
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def nuclear_reset():
    """Wipe the database completely and re-init."""
    path = get_db_path()
    if path.exists():
        try:
            path.unlink()
        except PermissionError:
            # If standard unlink fails (locked files), try truncating tables
            with get_db() as conn:
                tables = ["lead_pool", "osm_tiles", "geocode_jobs", "offreg_cursor", "http_cache", "system_control"]
                for t in tables:
                    try:
                        conn.execute(f"DELETE FROM {t}")
                    except Exception:
                        pass # Table might not exist yet
                
                # Skip sqlite_sequence update to avoid locking/missing table errors.
                # It is not strictly necessary for functionality.
                pass


    init_db()
