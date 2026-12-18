"""SQLite persistence for study progress, quiz history, and completed lab challenges."""

from __future__ import annotations

import datetime as _dt
import json
import sqlite3
from pathlib import Path
from typing import Any


PROGRESS_SCHEMA = """
CREATE TABLE IF NOT EXISTS quiz_attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mode TEXT NOT NULL,
    category TEXT NOT NULL,
    total_questions INTEGER NOT NULL,
    correct_answers INTEGER NOT NULL,
    score_pct REAL NOT NULL,
    duration_sec INTEGER NOT NULL DEFAULT 0,
    details_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sql_challenge_progress (
    challenge_id TEXT PRIMARY KEY,
    solved INTEGER NOT NULL DEFAULT 0,
    attempts INTEGER NOT NULL DEFAULT 0,
    last_sql TEXT,
    solved_at TEXT
);

CREATE TABLE IF NOT EXISTS api_mission_progress (
    mission_id TEXT PRIMARY KEY,
    solved INTEGER NOT NULL DEFAULT 0,
    attempts INTEGER NOT NULL DEFAULT 0,
    solved_at TEXT
);

CREATE TABLE IF NOT EXISTS sql_arena_progress (
    challenge_id TEXT PRIMARY KEY,
    solved INTEGER NOT NULL DEFAULT 0,
    attempts INTEGER NOT NULL DEFAULT 0,
    last_sql TEXT,
    solved_at TEXT
);
"""


class ProgressStore:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = self._connect()
        try:
            conn.executescript(PROGRESS_SCHEMA)
            conn.commit()
        finally:
            conn.close()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=5.0)
        conn.row_factory = sqlite3.Row
        return conn

    def record_quiz_attempt(
        self,
        mode: str,
        category: str,
        total_questions: int,
        correct_answers: int,
        duration_sec: int,
        details: list[dict[str, Any]],
    ) -> int:
        score_pct = round((correct_answers / total_questions) * 100, 1) if total_questions else 0.0
        now = _dt.datetime.now().isoformat(timespec="seconds")
        conn = self._connect()
        try:
            cur = conn.execute(
                "INSERT INTO quiz_attempts "
                "(mode, category, total_questions, correct_answers, score_pct, duration_sec, details_json, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (mode, category, total_questions, correct_answers, score_pct, duration_sec, json.dumps(details), now),
            )
            conn.commit()
            return int(cur.lastrowid)
        finally:
            conn.close()

    def record_sql_attempt(self, challenge_id: str, passed: bool, sql_text: str) -> None:
        now = _dt.datetime.now().isoformat(timespec="seconds")
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT solved, attempts, solved_at FROM sql_challenge_progress WHERE challenge_id = ?",
                (challenge_id,),
            ).fetchone()
            if row:
                new_solved = 1 if (row["solved"] or passed) else 0
                solved_at = row["solved_at"] or (now if passed else None)
                conn.execute(
                    "UPDATE sql_challenge_progress SET solved=?, attempts=?, last_sql=?, solved_at=? WHERE challenge_id=?",
                    (new_solved, row["attempts"] + 1, sql_text, solved_at, challenge_id),
                )
            else:
                conn.execute(
                    "INSERT INTO sql_challenge_progress (challenge_id, solved, attempts, last_sql, solved_at) "
                    "VALUES (?, ?, 1, ?, ?)",
                    (challenge_id, 1 if passed else 0, sql_text, now if passed else None),
                )
            conn.commit()
        finally:
            conn.close()

    def record_api_mission(self, mission_id: str, passed: bool) -> None:
        now = _dt.datetime.now().isoformat(timespec="seconds")
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT solved, attempts, solved_at FROM api_mission_progress WHERE mission_id = ?",
                (mission_id,),
            ).fetchone()
            if row:
                new_solved = 1 if (row["solved"] or passed) else 0
                solved_at = row["solved_at"] or (now if passed else None)
                conn.execute(
                    "UPDATE api_mission_progress SET solved=?, attempts=?, solved_at=? WHERE mission_id=?",
                    (new_solved, row["attempts"] + 1, solved_at, mission_id),
                )
            else:
                conn.execute(
                    "INSERT INTO api_mission_progress (mission_id, solved, attempts, solved_at) VALUES (?, ?, 1, ?)",
                    (mission_id, 1 if passed else 0, now if passed else None),
                )
            conn.commit()
        finally:
            conn.close()

    def record_arena_attempt(self, challenge_id: str, passed: bool, sql_text: str) -> None:
        now = _dt.datetime.now().isoformat(timespec="seconds")
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT solved, attempts, solved_at FROM sql_arena_progress WHERE challenge_id = ?",
                (challenge_id,),
            ).fetchone()
            if row:
                new_solved = 1 if (row["solved"] or passed) else 0
                solved_at = row["solved_at"] or (now if passed else None)
                conn.execute(
                    "UPDATE sql_arena_progress SET solved=?, attempts=?, last_sql=?, solved_at=? WHERE challenge_id=?",
                    (new_solved, row["attempts"] + 1, sql_text, solved_at, challenge_id),
                )
            else:
                conn.execute(
                    "INSERT INTO sql_arena_progress (challenge_id, solved, attempts, last_sql, solved_at) "
                    "VALUES (?, ?, 1, ?, ?)",
                    (challenge_id, 1 if passed else 0, sql_text, now if passed else None),
                )
            conn.commit()
        finally:
            conn.close()

    def get_summary(self, total_sql: int, total_api: int, total_arena: int = 0) -> dict[str, Any]:
        conn = self._connect()
        try:
            quiz_rows = conn.execute(
                "SELECT id, mode, category, total_questions, correct_answers, score_pct, duration_sec, created_at "
                "FROM quiz_attempts ORDER BY id DESC LIMIT 20"
            ).fetchall()
            sql_rows = conn.execute("SELECT challenge_id, solved, attempts, solved_at FROM sql_challenge_progress").fetchall()
            arena_rows = conn.execute("SELECT challenge_id, solved, attempts, solved_at FROM sql_arena_progress").fetchall()
            api_rows = conn.execute("SELECT mission_id, solved, attempts, solved_at FROM api_mission_progress").fetchall()

            sql_solved = [r["challenge_id"] for r in sql_rows if r["solved"]]
            arena_solved = [r["challenge_id"] for r in arena_rows if r["solved"]]
            api_solved = [r["mission_id"] for r in api_rows if r["solved"]]
            avg_score = (
                round(sum(r["score_pct"] for r in quiz_rows) / len(quiz_rows), 1)
                if quiz_rows
                else 0.0
            )
            return {
                "quiz_attempts_count": len(quiz_rows),
                "quiz_avg_score": avg_score,
                "recent_quizzes": [dict(r) for r in quiz_rows],
                "sql_solved_ids": sql_solved,
                "sql_solved_count": len(sql_solved),
                "sql_total": total_sql,
                "arena_solved_ids": arena_solved,
                "arena_solved_count": len(arena_solved),
                "arena_total": total_arena,
                "api_solved_ids": api_solved,
                "api_solved_count": len(api_solved),
                "api_total": total_api,
            }
        finally:
            conn.close()

    def reset_progress(self) -> None:
        conn = self._connect()
        try:
            conn.execute("DELETE FROM quiz_attempts")
            conn.execute("DELETE FROM sql_challenge_progress")
            conn.execute("DELETE FROM sql_arena_progress")
            conn.execute("DELETE FROM api_mission_progress")
            conn.commit()
        finally:
            conn.close()
