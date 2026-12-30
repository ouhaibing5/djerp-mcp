import sqlite3
from pathlib import Path

from erp_property_mcp.config import DATA_DIR, DB_PATH

DDL = """
CREATE TABLE IF NOT EXISTS listing_cache (
    id TEXT NOT NULL,
    number TEXT,
    listing_type_eng TEXT,
    scope_key TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    synced_date TEXT NOT NULL,
    PRIMARY KEY (id, scope_key)
);

CREATE INDEX IF NOT EXISTS idx_listing_cache_number
    ON listing_cache(scope_key, number);
CREATE INDEX IF NOT EXISTS idx_listing_cache_synced_date
    ON listing_cache(scope_key, synced_date);
CREATE INDEX IF NOT EXISTS idx_listing_cache_type
    ON listing_cache(scope_key, listing_type_eng);

CREATE TABLE IF NOT EXISTS listing_sync_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    biz_date TEXT NOT NULL,
    scope_key TEXT NOT NULL,
    listing_scope TEXT NOT NULL,
    record_count INTEGER NOT NULL DEFAULT 0,
    page_count INTEGER,
    status TEXT NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    error_msg TEXT,
    UNIQUE (biz_date, scope_key, listing_scope)
);

CREATE TABLE IF NOT EXISTS deal_cache (
    id TEXT NOT NULL,
    number TEXT,
    garden_id TEXT,
    garden_name TEXT,
    deal_time TEXT,
    scope_key TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    synced_date TEXT NOT NULL,
    PRIMARY KEY (id, scope_key)
);

CREATE INDEX IF NOT EXISTS idx_deal_cache_garden_id
    ON deal_cache(scope_key, garden_id, deal_time);
CREATE INDEX IF NOT EXISTS idx_deal_cache_garden_name
    ON deal_cache(scope_key, garden_name);
CREATE INDEX IF NOT EXISTS idx_deal_cache_deal_time
    ON deal_cache(scope_key, deal_time);
CREATE INDEX IF NOT EXISTS idx_deal_cache_synced_date
    ON deal_cache(scope_key, synced_date);
"""


def open_database(db_path: Path | None = None) -> sqlite3.Connection:
    path = db_path or DB_PATH
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL")
    conn.executescript(DDL)
    return conn
