from __future__ import annotations

import json
import sqlite3
import threading
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable


JobHandler = Callable[[dict], None]
ACTIVE_STATUSES = {"queued", "running"}


class JobStore:
    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def create(self, kind: str, payload: dict) -> int:
        now = _now()
        with self._connect() as db:
            cursor = db.execute(
                "insert into jobs(kind, status, payload, created_at, updated_at) values (?, ?, ?, ?, ?)",
                (kind, "queued", json.dumps(payload), now, now),
            )
            return int(cursor.lastrowid)

    def create_unique(self, kind: str, payload: dict, unique_keys: tuple[str, ...]) -> tuple[int, bool]:
        active = self.find_active(kind, payload, unique_keys)
        if active:
            return int(active["id"]), False
        return self.create(kind, payload), True

    def find_active(self, kind: str, payload: dict, unique_keys: tuple[str, ...]) -> dict | None:
        with self._connect() as db:
            rows = db.execute(
                """
                select id, kind, status, payload, message, created_at, updated_at
                from jobs
                where kind = ? and status in (?, ?)
                order by id desc
                """,
                (kind, "queued", "running"),
            ).fetchall()

        for row in rows:
            job = _row_to_dict(row)
            if _payload_matches(job["payload"], payload, unique_keys):
                return job
        return None

    def active_for_package(self, package_path: str, limit: int = 20) -> list[dict]:
        return [
            job
            for job in self.list(limit)
            if job["status"] in ACTIVE_STATUSES and job["payload"].get("package_path") == package_path
        ]

    def update(self, job_id: int, status: str, message: str = "") -> None:
        with self._connect() as db:
            db.execute(
                "update jobs set status = ?, message = ?, updated_at = ? where id = ?",
                (status, message, _now(), job_id),
            )

    def list(self, limit: int = 50) -> list[dict]:
        with self._connect() as db:
            rows = db.execute(
                "select id, kind, status, payload, message, created_at, updated_at from jobs order by id desc limit ?",
                (limit,),
            ).fetchall()
        return [_row_to_dict(row) for row in rows]

    def mark_interrupted_running_jobs(self) -> None:
        with self._connect() as db:
            db.execute(
                "update jobs set status = ?, message = ?, updated_at = ? where status = ?",
                ("failed", "Interrupted by server restart or worker shutdown", _now(), "running"),
            )

    def get(self, job_id: int) -> dict | None:
        with self._connect() as db:
            row = db.execute(
                "select id, kind, status, payload, message, created_at, updated_at from jobs where id = ?",
                (job_id,),
            ).fetchone()
        return _row_to_dict(row) if row else None

    def run_async(self, job_id: int, handler: JobHandler) -> None:
        thread = threading.Thread(target=self._run, args=(job_id, handler), daemon=True)
        thread.start()

    def _run(self, job_id: int, handler: JobHandler) -> None:
        job = self.get(job_id)
        if job is None:
            return
        self.update(job_id, "running")
        try:
            handler(job["payload"])
        except Exception:
            self.update(job_id, "failed", traceback.format_exc())
        else:
            self.update(job_id, "complete")

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path)
        db.execute("pragma journal_mode = wal")
        return db

    def _init_db(self) -> None:
        with self._connect() as db:
            db.execute(
                """
                create table if not exists jobs (
                    id integer primary key autoincrement,
                    kind text not null,
                    status text not null,
                    payload text not null,
                    message text not null default '',
                    created_at text not null,
                    updated_at text not null
                )
                """
            )


def _row_to_dict(row: tuple) -> dict:
    return {
        "id": row[0],
        "kind": row[1],
        "status": row[2],
        "payload": json.loads(row[3]),
        "message": row[4],
        "created_at": row[5],
        "updated_at": row[6],
    }


def _payload_matches(current: dict, requested: dict, unique_keys: tuple[str, ...]) -> bool:
    return all(current.get(key) == requested.get(key) for key in unique_keys)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
