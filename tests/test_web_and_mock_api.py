"""End-to-end HTTP integration tests for the Web UI, Simulado API, and Mock Integration API."""

from __future__ import annotations

import json
import re
import tempfile
import threading
import unittest
from unittest import mock
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Any

from simulado.db_lab import SqlLabEngine
from simulado.db_progress import ProgressStore
from simulado.distro import SqlServerConfig
from simulado.server import create_server


class TestWebAndMockApi(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.cfg = SqlServerConfig.from_env()
        cls.lab_db = f"SimuladoWebLab_{uuid.uuid4().hex[:8]}"
        cls.prog_db = f"SimuladoWebProg_{uuid.uuid4().hex[:8]}"
        cls.server = create_server(
            host="127.0.0.1",
            port=0,
            config=cls.cfg,
            lab_db=cls.lab_db,
            progress_db=cls.prog_db,
            verbose=False,
        )
        cls.port = cls.server.server_address[1]
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        SqlLabEngine(cls.cfg, database=cls.lab_db, ensure_exists=False).drop_database()
        ProgressStore(cls.cfg, database=cls.prog_db).drop_database()

    def setUp(self) -> None:
        self.request("POST", "/api/mock-api/reset")

    def request(
        self,
        method: str,
        path: str,
        headers: dict[str, str] | None = None,
        body: Any = None,
    ) -> tuple[int, dict[str, str], str]:
        data: bytes | None = None
        req_headers = dict(headers or {})
        if body is not None:
            if isinstance(body, (dict, list)):
                data = json.dumps(body).encode("utf-8")
                req_headers.setdefault("Content-Type", "application/json")
            else:
                data = str(body).encode("utf-8")

        req = urllib.request.Request(f"{self.base_url}{path}", data=data, headers=req_headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status, dict(resp.headers.items()), resp.read().decode("utf-8")
        except urllib.error.HTTPError as err:
            try:
                return err.code, dict(err.headers.items()), err.read().decode("utf-8")
            finally:
                err.close()

    def test_frontend_routes_and_health(self) -> None:
        st, _, html = self.request("GET", "/")
        self.assertEqual(st, 200)
        self.assertIn("Simulado Técnico: SQL Server 2022 & API", html)
        for sidebar_id in ("study", "sql-lab", "sql-arena", "api-lab"):
            self.assertIn(f'data-sidebar-id="{sidebar_id}"', html)
            self.assertIn(f'data-sidebar-toggle="{sidebar_id}"', html)
        self.assertIn('id="arena-concept-drawer"', html)

        st_css, _, css = self.request("GET", "/static/styles.css")
        self.assertEqual(st_css, 200)
        self.assertIn(".lab-layout.sidebar-collapsed", css)

        st_js, _, js = self.request("GET", "/static/app.js")
        self.assertEqual(st_js, 200)
        self.assertIn("startQuiz", js)
        self.assertIn("initCollapsibleSidebars", js)

        st_h, _, body = self.request("GET", "/api/health")
        self.assertEqual(st_h, 200)
        data = json.loads(body)
        self.assertEqual(data["status"], "ok")
        self.assertIn("SQL Server 2022", data["engine"])
        self.assertIn("distro", data)
        self.assertEqual(data["questions"], 38)
        self.assertEqual(data["sql_challenges"], 18)
        self.assertEqual(data["api_missions"], 8)

        st_env, _, env_body = self.request("GET", "/api/environment")
        self.assertEqual(st_env, 200)
        env_data = json.loads(env_body)
        self.assertIn("SQL Server 2022", env_data["engine"])

        st_sg, _, sg_body = self.request("GET", "/api/study-guides")
        self.assertEqual(st_sg, 200)
        guides = json.loads(sg_body)["guides"]
        self.assertEqual(len(guides), 6)
        self.assertEqual(guides[0]["id"], "00-aquecimento-sql-do-zero")
        self.assertEqual(guides[0]["expected_audio"], "estudo/audio/00-aquecimento-sql-do-zero.mp3")
        self.assertTrue(all(g["markdown"].strip() and g["title"].strip() for g in guides))

        # Verify every image referenced in study guides is served via /estudo/img/
        img_refs = set()
        for g in guides:
            for m in re.finditer(r"!\[[^\]]*\]\(\./img/([^)]+)\)", g["markdown"]):
                img_refs.add(m.group(1))
        self.assertGreaterEqual(len(img_refs), 6)
        self.assertIn("Gemini_Generated_Image_8016a9aca9894c49.jpeg", img_refs)
        for img_name in sorted(img_refs):
            req = urllib.request.Request(f"{self.base_url}/estudo/img/{img_name}", method="GET")
            with urllib.request.urlopen(req, timeout=5) as resp:
                self.assertEqual(resp.status, 200, img_name)
                self.assertTrue(resp.headers.get("Content-Type", "").startswith("image/"), img_name)
                self.assertGreater(len(resp.read()), 10_000, img_name)

    def test_quiz_and_sql_endpoints_over_http(self) -> None:
        st, _, body = self.request(
            "POST",
            "/api/quiz/submit",
            body={"mode": "study", "category": "sql_queries", "duration_sec": 45, "answers": {"q-sql-01": 1, "q-sql-02": 1}},
        )
        self.assertEqual(st, 200)
        res = json.loads(body)
        self.assertEqual(res["score_pct"], 100.0)

        st2, _, body2 = self.request(
            "POST",
            "/api/sql/challenge/check",
            body={
                "challenge_id": "sql-08",
                "sql": (
                    "/* teste com comentário de bloco */\n"
                    "SELECT PedidoId, DataPedido, ValorTotal FROM Pedidos "
                    "WHERE DataPedido >= '2026-01-01' AND DataPedido < '2027-01-01' AND Status = 'PAGO' "
                    "ORDER BY DataPedido, PedidoId;"
                ),
            },
        )
        self.assertEqual(st2, 200)
        self.assertTrue(json.loads(body2)["passed"])

        st3, _, body3 = self.request(
            "POST",
            "/api/sql/execute",
            body={
                "sql": (
                    "SELECT c.ClienteId, c.Nome FROM Clientes c;\n"
                    "-- LEFT JOIN Pedidos p ON c.ClienteId = p.ClienteId;\n"
                    "/* segunda query */\n"
                    "SELECT TOP 2 PedidoId FROM Pedidos ORDER BY PedidoId;"
                )
            },
        )
        self.assertEqual(st3, 200)
        exec_res = json.loads(body3)
        self.assertTrue(exec_res["ok"])
        self.assertEqual(exec_res["statement_count"], 2)
        self.assertEqual(exec_res["results"][0]["row_count"], 10)
        self.assertEqual(exec_res["results"][1]["row_count"], 2)

    def test_mock_api_auth_401_403_and_201(self) -> None:
        # Missing auth -> 401
        st, _, _ = self.request("GET", "/mock-api/v1/orders")
        self.assertEqual(st, 401)

        # Expired token -> 401
        st, _, body = self.request("GET", "/mock-api/v1/orders", headers={"Authorization": "Bearer tok-expired-2025"})
        self.assertEqual(st, 401)
        self.assertIn("token_expired", body)

        # Readonly token trying POST -> 403
        st, _, _ = self.request(
            "POST",
            "/mock-api/v1/orders",
            headers={"Authorization": "Bearer tok-readonly-2026"},
            body={"customer_id": 1, "amount": 500, "currency": "BRL"},
        )
        self.assertEqual(st, 403)

        # Admin token -> 201 Created
        st, hdrs, body = self.request(
            "POST",
            "/mock-api/v1/orders",
            headers={"Authorization": "Bearer tok-admin-2026"},
            body={"customer_id": 1, "amount": 500, "currency": "BRL"},
        )
        self.assertEqual(st, 201)
        self.assertIn("Location", hdrs)
        self.assertEqual(json.loads(body)["amount"], 500.0)

    def test_mock_api_400_vs_422_and_put_vs_patch_and_delete(self) -> None:
        admin = {"Authorization": "Bearer tok-admin-2026", "Content-Type": "application/json"}

        # Malformed JSON -> 400
        st, _, _ = self.request("POST", "/mock-api/v1/orders", headers=admin, body="{broken json")
        self.assertEqual(st, 400)

        # Business validation error -> 422
        st, _, _ = self.request("POST", "/mock-api/v1/orders", headers=admin, body={"customer_id": 1, "amount": -10, "currency": "ZZZ"})
        self.assertEqual(st, 422)

        # Partial PUT fails -> 422
        st, _, _ = self.request("PUT", "/mock-api/v1/orders/108", headers=admin, body={"status": "PAGO"})
        self.assertEqual(st, 422)

        # Partial PATCH succeeds -> 200
        st, _, body = self.request("PATCH", "/mock-api/v1/orders/108", headers=admin, body={"status": "PAGO"})
        self.assertEqual(st, 200)
        self.assertEqual(json.loads(body)["status"], "PAGO")

        # DELETE -> 204, second DELETE -> 404
        st1, _, _ = self.request("DELETE", "/mock-api/v1/orders/113", headers=admin)
        self.assertEqual(st1, 204)
        st2, _, _ = self.request("DELETE", "/mock-api/v1/orders/113", headers=admin)
        self.assertEqual(st2, 404)

    def test_mock_api_idempotency_replay_and_409_conflict(self) -> None:
        hdrs = {
            "Authorization": "Bearer tok-admin-2026",
            "Content-Type": "application/json",
            "Idempotency-Key": "idem-test-001",
        }
        payload = {"order_id": 105, "amount": 3200.0, "method": "PIX"}

        st1, h1, b1 = self.request("POST", "/mock-api/v1/payments", headers=hdrs, body=payload)
        self.assertEqual(st1, 201)
        self.assertEqual(h1.get("X-Idempotent-Replay"), "false")

        # Replay with identical payload -> same payment_id + replay header
        st2, h2, b2 = self.request("POST", "/mock-api/v1/payments", headers=hdrs, body=payload)
        self.assertEqual(st2, 201)
        self.assertEqual(h2.get("X-Idempotent-Replay"), "true")
        self.assertEqual(json.loads(b1)["payment_id"], json.loads(b2)["payment_id"])

        # Same Idempotency-Key with DIFFERENT payload -> 409 Conflict
        st3, _, _ = self.request("POST", "/mock-api/v1/payments", headers=hdrs, body={"order_id": 105, "amount": 9999.0, "method": "PIX"})
        self.assertEqual(st3, 409)

    def test_mock_api_cursor_pagination_xml_and_flaky_retry(self) -> None:
        # Cursor pagination
        st1, _, b1 = self.request("GET", "/mock-api/v1/orders?limit=2", headers={"Authorization": "Bearer tok-readonly-2026"})
        self.assertEqual(st1, 200)
        p1 = json.loads(b1)
        self.assertEqual(len(p1["items"]), 2)
        next_cursor = p1["next_cursor"]
        self.assertIsNotNone(next_cursor)

        st2, _, b2 = self.request(
            "GET",
            f"/mock-api/v1/orders?limit=2&cursor={next_cursor}",
            headers={"Authorization": "Bearer tok-readonly-2026"},
        )
        self.assertEqual(st2, 200)
        p2 = json.loads(b2)
        self.assertEqual(p2["pagination_mode"], "cursor")
        self.assertGreater(p2["items"][0]["id"], next_cursor)

        # XML + X-API-Key
        st_xml, h_xml, xml_body = self.request(
            "GET",
            "/mock-api/v1/orders/101",
            headers={"X-API-Key": "ak-partner-999", "Accept": "application/xml"},
        )
        self.assertEqual(st_xml, 200)
        self.assertIn("application/xml", h_xml.get("Content-Type", ""))
        self.assertIn("<Order>", xml_body)

        # Flaky endpoint: 1st call -> 503 + Retry-After, 2nd call -> 200
        admin = {"Authorization": "Bearer tok-admin-2026"}
        sf1, hf1, _ = self.request("POST", "/mock-api/v1/flaky/sync?job_id=j1", headers=admin, body={"batch": "x"})
        self.assertEqual(sf1, 503)
        self.assertEqual(hf1.get("Retry-After"), "2")

        sf2, _, bf2 = self.request("POST", "/mock-api/v1/flaky/sync?job_id=j1", headers=admin, body={"batch": "x"})
        self.assertEqual(sf2, 200)
        self.assertEqual(json.loads(bf2)["status"], "synced")

    def test_study_audio_detection_and_range_streaming(self) -> None:
        sample_mp3 = b"ID3" + (b"\x00\xff\xfb\x90" * 64)
        with tempfile.TemporaryDirectory() as audio_tmp:
            audio_dir = Path(audio_tmp)
            target = audio_dir / "00-aquecimento-sql-do-zero.mp3"
            target.write_bytes(sample_mp3)

            with mock.patch("simulado.server.STUDY_AUDIO_DIR", audio_dir):
                st, _, body = self.request("GET", "/api/study-guides")
                self.assertEqual(st, 200)
                guides = json.loads(body)["guides"]
                g0 = next(g for g in guides if g["id"] == "00-aquecimento-sql-do-zero")
                self.assertEqual(g0["audio_url"], "/estudo/audio/00-aquecimento-sql-do-zero.mp3")
                self.assertEqual(g0["audio_filename"], "00-aquecimento-sql-do-zero.mp3")

                # Full download -> 200 + Accept-Ranges: bytes
                req_full = urllib.request.Request(f"{self.base_url}{g0['audio_url']}", method="GET")
                with urllib.request.urlopen(req_full, timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertEqual(resp.headers.get("Accept-Ranges"), "bytes")
                    self.assertEqual(resp.headers.get("Content-Type"), "audio/mpeg")
                    self.assertEqual(resp.read(), sample_mp3)

                # HEAD request -> 200 with Accept-Ranges and Content-Length, empty body
                req_head = urllib.request.Request(f"{self.base_url}{g0['audio_url']}", method="HEAD")
                with urllib.request.urlopen(req_head, timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertEqual(resp.headers.get("Accept-Ranges"), "bytes")
                    self.assertEqual(resp.headers.get("Content-Length"), str(len(sample_mp3)))
                    self.assertEqual(resp.read(), b"")

                # Range request (browser audio seek) -> 206 Partial Content
                req_range = urllib.request.Request(
                    f"{self.base_url}{g0['audio_url']}",
                    headers={"Range": "bytes=0-15"},
                    method="GET",
                )
                with urllib.request.urlopen(req_range, timeout=5) as resp:
                    self.assertEqual(resp.status, 206)
                    self.assertEqual(resp.headers.get("Content-Range"), f"bytes 0-15/{len(sample_mp3)}")
                    self.assertEqual(resp.read(), sample_mp3[:16])

    def test_missions_proxy_validation(self) -> None:
        st, _, body = self.request(
            "POST",
            "/api/missions/proxy",
            body={
                "mission_id": "api-06",
                "method": "GET",
                "path": "/mock-api/v1/orders/101",
                "headers": {"X-API-Key": "ak-partner-999", "Accept": "application/xml"},
                "body": "",
            },
        )
        self.assertEqual(st, 200)
        data = json.loads(body)
        self.assertEqual(data["status"], 200)
        self.assertTrue(data["mission_result"]["passed"])


if __name__ == "__main__":
    unittest.main()
