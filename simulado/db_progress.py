"""SQL Server 2022 persistence for study progress, quiz history, and completed lab challenges."""

from __future__ import annotations

import datetime as _dt
import json
from typing import Any

import pytds

from simulado.distro import SqlServerConfig


PROGRESS_SCHEMA_SQL = """
IF OBJECT_ID(N'dbo.quiz_attempts', N'U') IS NULL
CREATE TABLE dbo.quiz_attempts (
    id              INT           IDENTITY(1,1) NOT NULL CONSTRAINT PK_quiz_attempts PRIMARY KEY CLUSTERED,
    mode            NVARCHAR(40)  NOT NULL,
    category        NVARCHAR(60)  NOT NULL,
    total_questions INT           NOT NULL,
    correct_answers INT           NOT NULL,
    score_pct       FLOAT         NOT NULL,
    duration_sec    INT           NOT NULL CONSTRAINT DF_quiz_attempts_duration DEFAULT (0),
    details_json    NVARCHAR(MAX) NOT NULL,
    created_at      NVARCHAR(32)  NOT NULL
);

IF OBJECT_ID(N'dbo.sql_challenge_progress', N'U') IS NULL
CREATE TABLE dbo.sql_challenge_progress (
    challenge_id NVARCHAR(64)  NOT NULL CONSTRAINT PK_sql_challenge_progress PRIMARY KEY CLUSTERED,
    solved       BIT           NOT NULL CONSTRAINT DF_sql_ch_solved DEFAULT (0),
    attempts     INT           NOT NULL CONSTRAINT DF_sql_ch_attempts DEFAULT (0),
    last_sql     NVARCHAR(MAX) NULL,
    solved_at    NVARCHAR(32)  NULL
);

IF OBJECT_ID(N'dbo.api_mission_progress', N'U') IS NULL
CREATE TABLE dbo.api_mission_progress (
    mission_id NVARCHAR(64) NOT NULL CONSTRAINT PK_api_mission_progress PRIMARY KEY CLUSTERED,
    solved     BIT          NOT NULL CONSTRAINT DF_api_ms_solved DEFAULT (0),
    attempts   INT          NOT NULL CONSTRAINT DF_api_ms_attempts DEFAULT (0),
    solved_at  NVARCHAR(32) NULL
);

IF OBJECT_ID(N'dbo.sql_arena_progress', N'U') IS NULL
CREATE TABLE dbo.sql_arena_progress (
    challenge_id NVARCHAR(64)  NOT NULL CONSTRAINT PK_sql_arena_progress PRIMARY KEY CLUSTERED,
    solved       BIT           NOT NULL CONSTRAINT DF_sql_arena_solved DEFAULT (0),
    attempts     INT           NOT NULL CONSTRAINT DF_sql_arena_attempts DEFAULT (0),
    last_sql     NVARCHAR(MAX) NULL,
    solved_at    NVARCHAR(32)  NULL
);
"""


def _quote_ident(name: str) -> str:
    return "[" + name.replace("]", "]]") + "]"


class ProgressStore:
    """Stores quiz attempts and solved challenges inside SQL Server 2022 (`SimuladoProgress`)."""

    def __init__(self, config: SqlServerConfig | None = None, database: str | None = None) -> None:
        self.config = config or SqlServerConfig.from_env()
        self.database = database or self.config.progress_db
        self._ensure_database_and_tables()

    def _connect(self, database: str | None = None, autocommit: bool = False) -> pytds.Connection:
        return pytds.connect(
            dsn=self.config.host,
            port=self.config.port,
            user=self.config.user,
            password=self.config.password,
            database=database or self.database,
            timeout=15,
            login_timeout=10,
            autocommit=autocommit,
        )

    def _ensure_database_and_tables(self) -> None:
        qdb = _quote_ident(self.database)
        conn_master = self._connect(database="master", autocommit=True)
        try:
            with conn_master.cursor() as cur:
                cur.execute(f"IF DB_ID(%s) IS NULL CREATE DATABASE {qdb}", (self.database,))
        finally:
            conn_master.close()

        conn = self._connect(database=self.database, autocommit=False)
        try:
            with conn.cursor() as cur:
                cur.execute(PROGRESS_SCHEMA_SQL)
            conn.commit()
        finally:
            conn.close()

    def drop_database(self) -> None:
        """Drop this progress database completely (used by isolated test cleanup)."""
        qdb = _quote_ident(self.database)
        conn_master = self._connect(database="master", autocommit=True)
        try:
            with conn_master.cursor() as cur:
                cur.execute(
                    f"IF DB_ID(%s) IS NOT NULL BEGIN "
                    f"ALTER DATABASE {qdb} SET SINGLE_USER WITH ROLLBACK IMMEDIATE; "
                    f"DROP DATABASE {qdb}; "
                    f"END",
                    (self.database,),
                )
        finally:
            conn_master.close()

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
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO dbo.quiz_attempts "
                    "(mode, category, total_questions, correct_answers, score_pct, duration_sec, details_json, created_at) "
                    "OUTPUT INSERTED.id "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                    (mode, category, total_questions, correct_answers, score_pct, duration_sec, json.dumps(details), now),
                )
                row = cur.fetchone()
            conn.commit()
            return int(row[0])
        finally:
            conn.close()

    def record_sql_attempt(self, challenge_id: str, passed: bool, sql_text: str) -> None:
        self._upsert_challenge("dbo.sql_challenge_progress", challenge_id, passed, sql_text)

    def record_arena_attempt(self, challenge_id: str, passed: bool, sql_text: str) -> None:
        self._upsert_challenge("dbo.sql_arena_progress", challenge_id, passed, sql_text)

    def _upsert_challenge(self, table_name: str, challenge_id: str, passed: bool, sql_text: str) -> None:
        now = _dt.datetime.now().isoformat(timespec="seconds")
        conn = self._connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    f"SELECT solved, attempts, solved_at FROM {table_name} WHERE challenge_id = %s",
                    (challenge_id,),
                )
                row = cur.fetchone()
                if row:
                    new_solved = 1 if (row[0] or passed) else 0
                    solved_at = row[2] or (now if passed else None)
                    cur.execute(
                        f"UPDATE {table_name} SET solved = %s, attempts = %s, last_sql = %s, solved_at = %s "
                        f"WHERE challenge_id = %s",
                        (new_solved, int(row[1]) + 1, sql_text, solved_at, challenge_id),
                    )
                else:
                    cur.execute(
                        f"INSERT INTO {table_name} (challenge_id, solved, attempts, last_sql, solved_at) "
                        f"VALUES (%s, %s, 1, %s, %s)",
                        (challenge_id, 1 if passed else 0, sql_text, now if passed else None),
                    )
            conn.commit()
        finally:
            conn.close()

    def record_api_mission(self, mission_id: str, passed: bool) -> None:
        now = _dt.datetime.now().isoformat(timespec="seconds")
        conn = self._connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT solved, attempts, solved_at FROM dbo.api_mission_progress WHERE mission_id = %s",
                    (mission_id,),
                )
                row = cur.fetchone()
                if row:
                    new_solved = 1 if (row[0] or passed) else 0
                    solved_at = row[2] or (now if passed else None)
                    cur.execute(
                        "UPDATE dbo.api_mission_progress SET solved = %s, attempts = %s, solved_at = %s "
                        "WHERE mission_id = %s",
                        (new_solved, int(row[1]) + 1, solved_at, mission_id),
                    )
                else:
                    cur.execute(
                        "INSERT INTO dbo.api_mission_progress (mission_id, solved, attempts, solved_at) "
                        "VALUES (%s, %s, 1, %s)",
                        (mission_id, 1 if passed else 0, now if passed else None),
                    )
            conn.commit()
        finally:
            conn.close()

    def get_summary(self, total_sql: int, total_api: int, total_arena: int = 0) -> dict[str, Any]:
        conn = self._connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT TOP (20) id, mode, category, total_questions, correct_answers, score_pct, duration_sec, created_at "
                    "FROM dbo.quiz_attempts ORDER BY id DESC"
                )
                quiz_rows = [
                    {
                        "id": int(r[0]),
                        "mode": r[1],
                        "category": r[2],
                        "total_questions": int(r[3]),
                        "correct_answers": int(r[4]),
                        "score_pct": float(r[5]),
                        "duration_sec": int(r[6]),
                        "created_at": r[7],
                    }
                    for r in cur.fetchall()
                ]
                cur.execute("SELECT challenge_id, solved FROM dbo.sql_challenge_progress")
                sql_solved = [r[0] for r in cur.fetchall() if r[1]]

                cur.execute("SELECT challenge_id, solved FROM dbo.sql_arena_progress")
                arena_solved = [r[0] for r in cur.fetchall() if r[1]]

                cur.execute("SELECT mission_id, solved FROM dbo.api_mission_progress")
                api_solved = [r[0] for r in cur.fetchall() if r[1]]

            avg_score = (
                round(sum(r["score_pct"] for r in quiz_rows) / len(quiz_rows), 1)
                if quiz_rows
                else 0.0
            )
            return {
                "quiz_attempts_count": len(quiz_rows),
                "quiz_avg_score": avg_score,
                "recent_quizzes": quiz_rows,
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
            with conn.cursor() as cur:
                cur.execute("DELETE FROM dbo.quiz_attempts")
                cur.execute("DELETE FROM dbo.sql_challenge_progress")
                cur.execute("DELETE FROM dbo.sql_arena_progress")
                cur.execute("DELETE FROM dbo.api_mission_progress")
            conn.commit()
        finally:
            conn.close()
