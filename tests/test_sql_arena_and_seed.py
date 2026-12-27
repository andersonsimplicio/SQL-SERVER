"""Tests for the hintless SQL Arena (básico ao avançado) and portable SQL Server 2022 seed_db.py."""

from __future__ import annotations

import json
import threading
import unittest
import urllib.request
import uuid

from seed_db import populate_databases
from simulado.content_sql_arena import SQL_ARENA_CHALLENGES, check_arena_challenge
from simulado.db_lab import SqlLabEngine
from simulado.db_progress import ProgressStore
from simulado.distro import SqlServerConfig
from simulado.server import create_server


class TestSqlArenaAndSeed(unittest.TestCase):
    def test_seed_db_creates_and_populates_fresh_sql_server_databases(self) -> None:
        cfg = SqlServerConfig.from_env()
        lab_db = f"SimuladoSeedLab_{uuid.uuid4().hex[:8]}"
        prog_db = f"SimuladoSeedProg_{uuid.uuid4().hex[:8]}"
        try:
            summary = populate_databases(
                config=cfg,
                lab_db=lab_db,
                progress_db=prog_db,
                reset_progress=True,
                auto_start_container=False,
            )
            self.assertEqual(summary["total_tables"], 6)
            self.assertEqual(summary["total_rows"], 92)
            self.assertGreaterEqual(summary["total_indexes"], 12)
            self.assertIn("SQL Server 2022", summary["engine"])
        finally:
            SqlLabEngine(cfg, database=lab_db, ensure_exists=False).drop_database()
            ProgressStore(cfg, database=prog_db).drop_database()

    def test_all_15_arena_challenges_pass_and_enforce_constraints(self) -> None:
        cfg = SqlServerConfig.from_env()
        lab_db = f"SimuladoArena_{uuid.uuid4().hex[:8]}"
        engine = SqlLabEngine(cfg, database=lab_db)
        try:
            self.assertEqual(len(SQL_ARENA_CHALLENGES), 15)

            for ch in SQL_ARENA_CHALLENGES:
                with self.subTest(challenge=ch["id"]):
                    res = check_arena_challenge(engine, ch["id"], ch["solution_sql"])
                    self.assertTrue(res["ok"], f"{ch['id']} failed execution: {res}")
                    self.assertTrue(res["passed"], f"{ch['id']} did not pass: {res}")
                    self.assertGreater(res["execution"]["row_count"], 0, ch["id"])

            # Constraint checks: NOT IN rejected on arena-09
            bad_not_in = check_arena_challenge(
                engine,
                "arena-09",
                "SELECT PedidoId, ClienteId, Status, ValorTotal FROM dbo.Pedidos "
                "WHERE PedidoId NOT IN (SELECT PedidoId FROM dbo.Pagamentos WHERE StatusPagamento = N'APROVADO') "
                "ORDER BY PedidoId ASC",
            )
            self.assertFalse(bad_not_in["passed"])
            self.assertIn("NOT IN", bad_not_in["feedback"])

            # Constraint checks: missing ROWS BETWEEN rejected on arena-13
            bad_range = check_arena_challenge(
                engine,
                "arena-13",
                "SELECT PedidoId, DataPedido, ValorTotal, "
                "SUM(ValorTotal) OVER (ORDER BY DataPedido ASC, PedidoId ASC) AS Acumulado "
                "FROM dbo.Pedidos WHERE ClienteId = 7 AND Status = N'PAGO' ORDER BY DataPedido ASC, PedidoId ASC",
            )
            self.assertFalse(bad_range["passed"])
            self.assertIn("ROWS BETWEEN", bad_range["feedback"])

            # Constraint checks: non-SARGable YEAR() rejected on arena-14
            bad_sarg = check_arena_challenge(
                engine,
                "arena-14",
                "SELECT PedidoId, DataPedido, Status, ValorTotal FROM dbo.Pedidos "
                "WHERE YEAR(DataPedido) = 2026 AND Status = N'PAGO' AND ValorTotal >= 3500 "
                "ORDER BY DataPedido ASC, PedidoId ASC",
            )
            self.assertFalse(bad_sarg["passed"])
            self.assertIn("SARGability", bad_sarg["feedback"])
        finally:
            engine.drop_database()

    def test_arena_http_endpoints_do_not_leak_solutions_and_track_progress(self) -> None:
        cfg = SqlServerConfig.from_env()
        lab_db = f"SimuladoArenaHttpL_{uuid.uuid4().hex[:8]}"
        prog_db = f"SimuladoArenaHttpP_{uuid.uuid4().hex[:8]}"
        srv = create_server(host="127.0.0.1", port=0, config=cfg, lab_db=lab_db, progress_db=prog_db, verbose=False)
        port = srv.server_address[1]
        thread = threading.Thread(target=srv.serve_forever, daemon=True)
        thread.start()
        try:
            base = f"http://127.0.0.1:{port}"
            with urllib.request.urlopen(f"{base}/api/sql-arena/challenges", timeout=10) as resp:
                self.assertEqual(resp.status, 200)
                payload = json.loads(resp.read().decode("utf-8"))

            challenges = payload["challenges"]
            self.assertEqual(len(challenges), 15)
            self.assertGreaterEqual(len(payload["concepts_library"]), 6)

            for item in challenges:
                self.assertNotIn("solution_sql", item)
                self.assertNotIn("starter_sql", item)
                self.assertNotIn("hint", item)
                self.assertIn("concept", item)
                self.assertTrue(item["concept"]["syntax"])

            req = urllib.request.Request(
                f"{base}/api/sql-arena/challenge/check",
                data=json.dumps({
                    "challenge_id": "arena-01",
                    "sql": (
                        "SELECT ProdutoId, Nome, Categoria, PrecoUnitario "
                        "FROM dbo.Produtos WHERE Categoria = N'Software' AND PrecoUnitario >= 1000 "
                        "ORDER BY PrecoUnitario DESC"
                    ),
                }).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                check_res = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(check_res["passed"])

            with urllib.request.urlopen(f"{base}/api/progress", timeout=10) as resp:
                prog = json.loads(resp.read().decode("utf-8"))
            self.assertEqual(prog["arena_solved_count"], 1)
            self.assertEqual(prog["arena_total"], 15)
            self.assertEqual(prog["sql_solved_count"], 0)
        finally:
            srv.shutdown()
            srv.server_close()
            SqlLabEngine(cfg, database=lab_db, ensure_exists=False).drop_database()
            ProgressStore(cfg, database=prog_db).drop_database()


if __name__ == "__main__":
    unittest.main()
