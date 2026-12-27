"""Zero-dependency ThreadingHTTPServer serving the Web UI, Simulado API, and Mock Integration API."""

from __future__ import annotations

import json
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from simulado.content_quiz import CATEGORIES, FLASHCARDS, QUESTIONS, get_questions
from simulado.content_sql_arena import (
    ARENA_CONCEPTS_LIBRARY,
    SQL_ARENA_CHALLENGES,
    check_arena_challenge,
    list_arena_challenges_public,
)
from simulado.content_sql_challenges import SQL_CHALLENGES, check_challenge
from simulado.db_lab import SqlLabEngine
from simulado.db_progress import ProgressStore
from simulado.distro import DistroProfile, SqlServerConfig, detect_distro, ensure_sqlserver_container
from simulado.mock_api import API_MISSIONS, MockApiService, check_api_mission


STATIC_DIR = Path(__file__).resolve().parent / "static"
STUDY_DIR = Path(__file__).resolve().parent.parent / "estudo"
STUDY_AUDIO_DIR = STUDY_DIR / "audio"
AUDIO_EXTENSIONS = (".mp3", ".m4a", ".wav", ".ogg")


def _find_guide_audio(stem: str, audio_dir: Path | None = None) -> Path | None:
    folder = audio_dir or STUDY_AUDIO_DIR
    if not folder.is_dir():
        return None
    for ext in AUDIO_EXTENSIONS:
        candidate = folder / f"{stem}{ext}"
        if candidate.is_file():
            return candidate
    return None


def _load_study_guides() -> list[dict[str, Any]]:
    if not STUDY_DIR.is_dir():
        return []
    guides: list[dict[str, Any]] = []
    for path in sorted(STUDY_DIR.glob("*.md")):
        content = path.read_text(encoding="utf-8")
        first_h1 = next((ln.lstrip("# ").strip() for ln in content.splitlines() if ln.startswith("# ")), path.stem)
        audio_file = _find_guide_audio(path.stem)
        guides.append({
            "id": path.stem,
            "filename": path.name,
            "title": first_h1,
            "markdown": content,
            "audio_url": f"/estudo/audio/{audio_file.name}" if audio_file else None,
            "audio_filename": audio_file.name if audio_file else None,
            "expected_audio": f"estudo/audio/{path.stem}.mp3",
        })
    return guides


class SimuladoContext:
    """Holds shared SQL Server 2022 engines & state attached to the HTTP server instance."""

    def __init__(
        self,
        config: SqlServerConfig | None = None,
        lab_db: str | None = None,
        progress_db: str | None = None,
        distro: DistroProfile | None = None,
    ) -> None:
        self.config = config or SqlServerConfig.from_env()
        self.distro = distro or detect_distro(
            preferred_engine=self.config.container_engine,
            container_name=self.config.container_name,
            image=self.config.image,
        )
        self.sql_engine = SqlLabEngine(self.config, database=lab_db or self.config.lab_db)
        self.progress = ProgressStore(self.config, database=progress_db or self.config.progress_db)
        self.mock_api = MockApiService()


class SimuladoHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True

    def __init__(self, server_address: tuple[str, int], context: SimuladoContext) -> None:
        self.ctx = context
        super().__init__(server_address, SimuladoHandler)


class SimuladoHandler(BaseHTTPRequestHandler):
    server: SimuladoHTTPServer  # type: ignore[assignment]

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        # Quiet logging during tests unless verbose env is set
        if getattr(self.server, "verbose", False):
            super().log_message(format, *args)

    def _read_body(self) -> str:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length <= 0:
            return ""
        raw = self.rfile.read(length)
        return raw.decode("utf-8", errors="replace")

    def _read_json(self) -> dict[str, Any] | None:
        text = self._read_body()
        if not text.strip():
            return {}
        try:
            data = json.loads(text)
            return data if isinstance(data, dict) else None
        except json.JSONDecodeError:
            return None

    def _send_json(self, status: int, payload: Any, extra_headers: dict[str, str] | None = None) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(raw)

    def _send_raw(self, status: int, headers: dict[str, str], body: str) -> None:
        raw = body.encode("utf-8")
        self.send_response(status)
        for k, v in headers.items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        if status != 204 and raw:
            self.wfile.write(raw)

    def _serve_file_under(
        self,
        base_dir: Path,
        rel_path: str,
        support_range: bool = False,
        head_only: bool = False,
        cache_control: str = "no-store",
    ) -> None:
        clean = rel_path.lstrip("/")
        target = (base_dir / clean).resolve()
        if not str(target).startswith(str(base_dir.resolve())) or not target.is_file():
            self._send_json(404, {"error": "not_found"})
            return
        mime, _ = mimetypes.guess_type(str(target))
        ext = target.suffix.lower()
        if ext == ".mp3":
            mime = "audio/mpeg"
        elif ext == ".m4a":
            mime = "audio/mp4"
        elif ext == ".wav":
            mime = "audio/wav"
        elif ext == ".ogg":
            mime = "audio/ogg"
        content_type = mime or "application/octet-stream"
        if content_type.startswith("text/") or content_type in ("application/javascript", "application/json"):
            content_type = f"{content_type}; charset=utf-8"

        file_size = target.stat().st_size
        range_header = self.headers.get("Range") if support_range else None

        start = 0
        end = file_size - 1
        status = 200

        if support_range and range_header and range_header.startswith("bytes="):
            spec = range_header[6:].split(",")[0].strip()
            start_s, _, end_s = spec.partition("-")
            try:
                if start_s == "":
                    suffix_len = int(end_s)
                    start = max(0, file_size - suffix_len)
                    end = file_size - 1
                else:
                    start = int(start_s)
                    end = int(end_s) if end_s else file_size - 1
            except ValueError:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{file_size}")
                self.end_headers()
                return

            if start < 0 or start >= file_size or end < start:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{file_size}")
                self.end_headers()
                return

            end = min(end, file_size - 1)
            status = 206

        chunk_total = (end - start + 1) if file_size > 0 else 0

        self.send_response(status)
        self.send_header("Content-Type", content_type)
        if support_range:
            self.send_header("Accept-Ranges", "bytes")
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
        self.send_header("Content-Length", str(chunk_total))
        self.send_header("Cache-Control", cache_control)
        self.end_headers()

        if head_only or chunk_total == 0:
            return

        # Stream in 64 KB chunks and ignore abrupt client disconnects during browser audio probing/seeking
        buf_size = 65536
        remaining = chunk_total
        try:
            with target.open("rb") as fh:
                fh.seek(start)
                while remaining > 0:
                    data = fh.read(min(buf_size, remaining))
                    if not data:
                        break
                    self.wfile.write(data)
                    remaining -= len(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _serve_static(self, rel_path: str, head_only: bool = False) -> None:
        self._serve_file_under(STATIC_DIR, rel_path.lstrip("/") or "index.html", head_only=head_only, cache_control="no-store")

    def _dispatch_mock_api(self, method: str) -> None:
        body = self._read_body()
        hdrs = {k: v for k, v in self.headers.items()}
        status, resp_headers, resp_body = self.server.ctx.mock_api.handle(method, self.path, hdrs, body)
        self._send_raw(status, resp_headers, resp_body)

    def do_HEAD(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path
        if path == "/" or path == "/index.html":
            self._serve_static("index.html", head_only=True)
            return
        if path.startswith("/static/"):
            self._serve_static(path[len("/static/"):], head_only=True)
            return
        if path.startswith("/estudo/img/"):
            self._serve_file_under(STUDY_DIR / "img", path[len("/estudo/img/"):], head_only=True, cache_control="public, max-age=3600")
            return
        if path.startswith("/estudo/audio/"):
            self._serve_file_under(STUDY_AUDIO_DIR, path[len("/estudo/audio/"):], support_range=True, head_only=True, cache_control="no-cache")
            return
        self.send_response(404)
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path

        if path.startswith("/mock-api/"):
            self._dispatch_mock_api("GET")
            return

        if path == "/" or path == "/index.html":
            self._serve_static("index.html")
            return
        if path.startswith("/static/"):
            self._serve_static(path[len("/static/"):])
            return
        if path.startswith("/estudo/img/"):
            self._serve_file_under(STUDY_DIR / "img", path[len("/estudo/img/"):], cache_control="public, max-age=3600")
            return
        if path.startswith("/estudo/audio/"):
            self._serve_file_under(STUDY_AUDIO_DIR, path[len("/estudo/audio/"):], support_range=True, cache_control="no-cache")
            return

        ctx = self.server.ctx

        if path == "/api/health":
            self._send_json(
                200,
                {
                    "status": "ok",
                    "engine": ctx.sql_engine.get_server_version(),
                    "database": ctx.sql_engine.database,
                    "progress_database": ctx.progress.database,
                    "distro": ctx.distro.to_dict(),
                    "questions": len(QUESTIONS),
                    "sql_challenges": len(SQL_CHALLENGES),
                    "sql_arena_challenges": len(SQL_ARENA_CHALLENGES),
                    "api_missions": len(API_MISSIONS),
                },
            )
            return

        if path == "/api/environment":
            self._send_json(
                200,
                {
                    "engine": ctx.sql_engine.get_server_version(),
                    "host": ctx.config.host,
                    "port": ctx.config.port,
                    "lab_db": ctx.sql_engine.database,
                    "progress_db": ctx.progress.database,
                    "distro": ctx.distro.to_dict(),
                },
            )
            return

        if path == "/api/quiz/questions":
            qs = parse_qs(parsed.query)
            category = (qs.get("category") or ["all"])[0]
            self._send_json(200, {"categories": list(CATEGORIES.values()), "questions": get_questions(category)})
            return

        if path == "/api/flashcards":
            self._send_json(200, {"categories": list(CATEGORIES.values()), "flashcards": FLASHCARDS})
            return

        if path == "/api/study-guides":
            self._send_json(200, {"guides": _load_study_guides()})
            return

        if path == "/api/sql/schema":
            self._send_json(200, ctx.sql_engine.get_schema_info())
            return

        if path == "/api/sql/challenges":
            summary = ctx.progress.get_summary(len(SQL_CHALLENGES), len(API_MISSIONS), len(SQL_ARENA_CHALLENGES))
            solved_set = set(summary["sql_solved_ids"])
            items = [{**c, "solved": c["id"] in solved_set} for c in SQL_CHALLENGES]
            self._send_json(200, {"challenges": items})
            return

        if path == "/api/sql-arena/challenges":
            summary = ctx.progress.get_summary(len(SQL_CHALLENGES), len(API_MISSIONS), len(SQL_ARENA_CHALLENGES))
            solved_set = set(summary["arena_solved_ids"])
            self._send_json(
                200,
                {
                    "challenges": list_arena_challenges_public(solved_set),
                    "concepts_library": ARENA_CONCEPTS_LIBRARY,
                },
            )
            return

        if path == "/api/missions":
            summary = ctx.progress.get_summary(len(SQL_CHALLENGES), len(API_MISSIONS), len(SQL_ARENA_CHALLENGES))
            solved_set = set(summary["api_solved_ids"])
            items = [{**m, "solved": m["id"] in solved_set} for m in API_MISSIONS]
            self._send_json(200, {"missions": items})
            return

        if path == "/api/progress":
            self._send_json(200, ctx.progress.get_summary(len(SQL_CHALLENGES), len(API_MISSIONS), len(SQL_ARENA_CHALLENGES)))
            return

        self._send_json(404, {"error": "not_found", "path": path})

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path

        if path.startswith("/mock-api/"):
            self._dispatch_mock_api("POST")
            return

        ctx = self.server.ctx

        if path == "/api/quiz/submit":
            payload = self._read_json()
            if payload is None:
                self._send_json(400, {"error": "invalid_json"})
                return
            mode = str(payload.get("mode", "study"))
            category = str(payload.get("category", "all"))
            duration_sec = int(payload.get("duration_sec", 0) or 0)
            answers: dict[str, int] = payload.get("answers") or {}

            q_by_id = {q["id"]: q for q in QUESTIONS}
            details = []
            correct_count = 0
            for qid, chosen in answers.items():
                q = q_by_id.get(qid)
                if not q:
                    continue
                is_right = int(chosen) == int(q["correct"])
                if is_right:
                    correct_count += 1
                details.append({"id": qid, "category": q["category"], "chosen": chosen, "correct": q["correct"], "is_right": is_right})

            total = len(details)
            attempt_id = ctx.progress.record_quiz_attempt(mode, category, total, correct_count, duration_sec, details)
            score_pct = round((correct_count / total) * 100, 1) if total else 0.0
            self._send_json(200, {"attempt_id": attempt_id, "total": total, "correct": correct_count, "score_pct": score_pct, "details": details})
            return

        if path == "/api/sql/execute":
            payload = self._read_json()
            if payload is None:
                self._send_json(400, {"error": "invalid_json"})
                return
            sql_text = str(payload.get("sql", ""))
            result = ctx.sql_engine.execute_query(sql_text)
            self._send_json(200, result)
            return

        if path == "/api/sql/challenge/check":
            payload = self._read_json()
            if payload is None:
                self._send_json(400, {"error": "invalid_json"})
                return
            cid = str(payload.get("challenge_id", ""))
            sql_text = str(payload.get("sql", ""))
            result = check_challenge(ctx.sql_engine, cid, sql_text)
            if result.get("ok"):
                ctx.progress.record_sql_attempt(cid, bool(result.get("passed")), sql_text)
            self._send_json(200, result)
            return

        if path == "/api/sql-arena/challenge/check":
            payload = self._read_json()
            if payload is None:
                self._send_json(400, {"error": "invalid_json"})
                return
            cid = str(payload.get("challenge_id", ""))
            sql_text = str(payload.get("sql", ""))
            result = check_arena_challenge(ctx.sql_engine, cid, sql_text)
            if result.get("ok"):
                ctx.progress.record_arena_attempt(cid, bool(result.get("passed")), sql_text)
            self._send_json(200, result)
            return

        if path == "/api/sql/reset":
            ctx.sql_engine.reset()
            self._send_json(200, {"ok": True, "message": f"Banco SQL Server 2022 ({ctx.sql_engine.database}) restaurado com sucesso."})
            return

        if path == "/api/mock-api/reset":
            ctx.mock_api.reset()
            self._send_json(200, {"ok": True, "message": "Estado da Mock API restaurado."})
            return

        if path == "/api/missions/proxy":
            # Executes a request against the local MockApiService and optionally validates a mission
            payload = self._read_json()
            if payload is None:
                self._send_json(400, {"error": "invalid_json"})
                return
            method = str(payload.get("method", "GET")).upper()
            target_path = str(payload.get("path", "/mock-api/v1/orders"))
            headers = payload.get("headers") or {}
            body_text = str(payload.get("body", ""))
            mission_id = payload.get("mission_id")

            if not target_path.startswith("/mock-api/"):
                self._send_json(400, {"error": "invalid_target", "message": "Use caminhos iniciando com `/mock-api/v1/...`."})
                return

            status, resp_headers, resp_body = ctx.mock_api.handle(method, target_path, headers, body_text)
            mission_result = None
            if mission_id:
                passed, feedback = check_api_mission(str(mission_id), method, target_path, status, resp_headers)
                ctx.progress.record_api_mission(str(mission_id), passed)
                mission_result = {"mission_id": mission_id, "passed": passed, "feedback": feedback}

            self._send_json(
                200,
                {
                    "status": status,
                    "headers": resp_headers,
                    "body": resp_body,
                    "mission_result": mission_result,
                },
            )
            return

        if path == "/api/progress/reset":
            ctx.progress.reset_progress()
            self._send_json(200, {"ok": True})
            return

        self._send_json(404, {"error": "not_found"})

    def do_PUT(self) -> None:  # noqa: N802
        if self.path.startswith("/mock-api/"):
            self._dispatch_mock_api("PUT")
            return
        self._send_json(405, {"error": "method_not_allowed"})

    def do_PATCH(self) -> None:  # noqa: N802
        if self.path.startswith("/mock-api/"):
            self._dispatch_mock_api("PATCH")
            return
        self._send_json(405, {"error": "method_not_allowed"})

    def do_DELETE(self) -> None:  # noqa: N802
        if self.path.startswith("/mock-api/"):
            self._dispatch_mock_api("DELETE")
            return
        self._send_json(405, {"error": "method_not_allowed"})


def create_server(
    host: str = "127.0.0.1",
    port: int = 8000,
    config: SqlServerConfig | None = None,
    lab_db: str | None = None,
    progress_db: str | None = None,
    auto_start_container: bool = False,
    verbose: bool = True,
) -> SimuladoHTTPServer:
    cfg = config or SqlServerConfig.from_env()
    distro = detect_distro(
        preferred_engine=cfg.container_engine,
        container_name=cfg.container_name,
        image=cfg.image,
    )
    if auto_start_container:
        ensure_sqlserver_container(cfg, distro=distro)
    ctx = SimuladoContext(config=cfg, lab_db=lab_db, progress_db=progress_db, distro=distro)
    srv = SimuladoHTTPServer((host, port), ctx)
    srv.verbose = verbose  # type: ignore[attr-defined]
    return srv
