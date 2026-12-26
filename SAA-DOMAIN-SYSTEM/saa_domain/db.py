import os, sqlite3, pathlib, json, time, threading
SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('admin','operator','viewer')), created_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, csrf TEXT NOT NULL, expires_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS login_throttle(username TEXT PRIMARY KEY, failures INTEGER NOT NULL, window_started INTEGER NOT NULL, locked_until INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS domains(id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, status TEXT NOT NULL DEFAULT 'pending', ownership_token TEXT NOT NULL, verified_at INTEGER, expires_on TEXT, notes TEXT NOT NULL DEFAULT '', created_at INTEGER NOT NULL, updated_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS zones(id INTEGER PRIMARY KEY, domain_id INTEGER NOT NULL UNIQUE REFERENCES domains(id) ON DELETE CASCADE, kind TEXT NOT NULL DEFAULT 'Master', serial INTEGER NOT NULL DEFAULT 1, created_at INTEGER NOT NULL, updated_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS records(id INTEGER PRIMARY KEY, zone_id INTEGER NOT NULL REFERENCES zones(id) ON DELETE CASCADE, name TEXT NOT NULL, type TEXT NOT NULL, content TEXT NOT NULL, ttl INTEGER NOT NULL DEFAULT 3600, priority INTEGER NOT NULL DEFAULT 0, disabled INTEGER NOT NULL DEFAULT 0, created_at INTEGER NOT NULL, updated_at INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS idx_records_zone ON records(zone_id);
CREATE TABLE IF NOT EXISTS managed_rrsets(zone_id INTEGER NOT NULL REFERENCES zones(id) ON DELETE CASCADE, name TEXT NOT NULL, type TEXT NOT NULL, PRIMARY KEY(zone_id,name,type));
CREATE TABLE IF NOT EXISTS sync_jobs(id INTEGER PRIMARY KEY, zone_id INTEGER NOT NULL REFERENCES zones(id) ON DELETE CASCADE, status TEXT NOT NULL CHECK(status IN ('pending','succeeded','failed')), attempts INTEGER NOT NULL DEFAULT 0, requested_by TEXT NOT NULL, requested_at INTEGER NOT NULL, completed_at INTEGER, next_retry_at INTEGER NOT NULL DEFAULT 0, error TEXT NOT NULL DEFAULT '', result TEXT NOT NULL DEFAULT '{}');
CREATE INDEX IF NOT EXISTS idx_sync_jobs_zone ON sync_jobs(zone_id, id DESC);
CREATE INDEX IF NOT EXISTS idx_sync_jobs_retry ON sync_jobs(status,next_retry_at);
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, actor TEXT NOT NULL, action TEXT NOT NULL, target TEXT NOT NULL, detail TEXT NOT NULL, created_at INTEGER NOT NULL);
"""
class Database:
    def __init__(self, path):
        self.path = path
        pathlib.Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        with self.lock:
            self.conn.execute("PRAGMA foreign_keys=ON")
            self.conn.execute("PRAGMA journal_mode=WAL")
            self.conn.executescript(SCHEMA)
            self.conn.commit()
    def execute(self, sql, args=()):
        with self.lock:
            cur = self.conn.execute(sql, args); self.conn.commit(); return cur
    def one(self, sql, args=()):
        with self.lock:
            return self.conn.execute(sql, args).fetchone()
    def all(self, sql, args=()):
        with self.lock:
            return self.conn.execute(sql, args).fetchall()
    def close(self):
        with self.lock: self.conn.close()
