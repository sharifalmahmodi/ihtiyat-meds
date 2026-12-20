"""SQLite store: snapshots, formulary plans, jobs, audit log.

No patient data is ever stored: formularies are aggregate demand lines,
plans are buffer-day allocations, snapshots are public regulator lists.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import time

SCHEMA = """
CREATE TABLE IF NOT EXISTS snapshots(
  id INTEGER PRIMARY KEY, name TEXT, n_substances INTEGER,
  n_in_shortage INTEGER, fingerprint TEXT, created REAL);
CREATE TABLE IF NOT EXISTS substances(
  snapshot_id INTEGER, name TEXT, payload TEXT);
CREATE INDEX IF NOT EXISTS idx_sub ON substances(snapshot_id, name);
CREATE TABLE IF NOT EXISTS jobs(
  id INTEGER PRIMARY KEY, kind TEXT, payload TEXT, status TEXT,
  result TEXT, created REAL, finished REAL);
CREATE TABLE IF NOT EXISTS audit(
  id INTEGER PRIMARY KEY, action TEXT, detail TEXT, created REAL);
"""


class Store:
    def __init__(self, path="ihtiyat.db"):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    def audit(self, action, detail=""):
        self.db.execute(
            "INSERT INTO audit(action,detail,created) VALUES(?,?,?)",
            (action, detail, time.time()))
        self.db.commit()

    def add_snapshot(self, name, substances) -> int:
        payloads = [s.to_dict() for s in substances]
        fingerprint = hashlib.sha256(
            json.dumps(payloads, sort_keys=True).encode()).hexdigest()[:16]
        cur = self.db.execute(
            "INSERT INTO snapshots(name,n_substances,n_in_shortage,"
            "fingerprint,created) VALUES(?,?,?,?,?)",
            (name, len(substances),
             sum(1 for s in substances if s.in_current_shortage),
             fingerprint, time.time()))
        sid = cur.lastrowid
        self.db.executemany(
            "INSERT INTO substances(snapshot_id,name,payload) VALUES(?,?,?)",
            [(sid, p["name"], json.dumps(p)) for p in payloads])
        self.db.commit()
        self.audit("snapshot.add", f"{name} n={len(substances)} fp={fingerprint}")
        return sid

    def list_snapshots(self):
        return [dict(r) for r in self.db.execute(
            "SELECT * FROM snapshots ORDER BY id DESC")]

    def substances(self, snapshot_id=None):
        if snapshot_id is None:
            row = self.db.execute(
                "SELECT MAX(id) AS id FROM snapshots").fetchone()
            snapshot_id = row["id"]
        if snapshot_id is None:
            return []
        return [json.loads(r["payload"]) for r in self.db.execute(
            "SELECT payload FROM substances WHERE snapshot_id=? ORDER BY name",
            (snapshot_id,))]

    def enqueue(self, kind, payload) -> int:
        cur = self.db.execute(
            "INSERT INTO jobs(kind,payload,status,created) VALUES(?,?,?,?)",
            (kind, json.dumps(payload), "queued", time.time()))
        self.db.commit()
        return cur.lastrowid

    def finish_job(self, job_id, result, status="done"):
        self.db.execute(
            "UPDATE jobs SET status=?, result=?, finished=? WHERE id=?",
            (status, json.dumps(result, ensure_ascii=False), time.time(),
             job_id))
        self.db.commit()

    def job(self, job_id):
        row = self.db.execute("SELECT * FROM jobs WHERE id=?",
                              (job_id,)).fetchone()
        return dict(row) if row else None

    def list_jobs(self, limit=20):
        return [dict(r) for r in self.db.execute(
            "SELECT * FROM jobs ORDER BY id DESC LIMIT ?", (limit,))]

    def audit_log(self, limit=50):
        return [dict(r) for r in self.db.execute(
            "SELECT * FROM audit ORDER BY id DESC LIMIT ?", (limit,))]
