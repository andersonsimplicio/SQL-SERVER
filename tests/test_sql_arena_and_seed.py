"""Tests for the hintless SQL Arena (básico ao avançado) and portable seed_db.py script."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

from seed_db import populate_databases
from simulado.content_sql_arena import SQL_ARENA_CHALLENGES, check_arena_challenge
from simulado.db_lab import SqlLabEngine
from simulado.server import create_server


class TestSqlArenaAndSeed(unittest.TestCase):
    def test_seed_db_creates_and_populates_fresh_directory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            summary = populate_databases(data_dir=tmp)
            self.assertEqual(summary["total_tables"], 6)
            self.assertEqual(summary["total_rows"], 92)
            self.assertGreaterEqual(summary["total_indexes"], 6)
            self.assertTrue((Path(tmp) / "lab_sql.db").is_file())
            self.assertTrue((Path(tmp) / "study_progress.db").is_file())

            # Verify CLI execution works standalone on a fresh data dir
            proc = subprocess.run(
                [sys.executable, "seed_db.py", "--data-dir", tmp, "--reset-progress"],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertIn("Base de dados populada com sucesso!", proc.stdout)
            self.assertIn("6 tabelas, 92 registros", proc.stdout)

    def test_all_15_arena_challenges_pass_and_enforce_constraints(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            engine = SqlLabEngine(Path(tmp) / "lab_sql.db")
            self.assertEqual(len(SQL_ARENA_CHALLENGES), 15)

            for ch in SQL_ARENA_CHALLENGES:
                res = check_arena_challenge(engine, ch["id"], ch["solution_sql"])
                self.assertTrue(res["ok"], f"{ch['id']} failed execution: {res}")
                self.assertTrue(res["passed"], f"{ch['id']} did not pass: {res}")
                self.assertGreater(res["execution"]["row_count"], 0, ch["id"])

            # Constraint checks: NOT IN rejected on arena-09
            bad_not_in = check_arena_challenge(
                engine,
                "arena-09",
                "SELECT PedidoId, ClienteId, Status, ValorTotal FROM Pedidos "
                "WHERE PedidoId NOT IN (SELECT PedidoId FROM Pagamentos WHERE StatusPagamento = 'APROVADO') "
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
                "FROM Pedidos WHERE ClienteId = 7 AND Status = 'PAGO' ORDER BY DataPedido ASC, PedidoId ASC",
            )
            self.assertFalse(bad_range["passed"])
            self.assertIn("ROWS BETWEEN", bad_range["feedback"])

            # Constraint checks: non-SARGable YEAR() rejected on arena-14
            bad_sarg = check_arena_challenge(
                engine,
                "arena-14",
                "SELECT PedidoId, DataPedido, Status, ValorTotal FROM Pedidos "
                "WHERE YEAR(DataPedido) = 2026 AND Status = 'PAGO' AND ValorTotal >= 3500 "
                "ORDER BY DataPedido ASC, PedidoId ASC",
            )
            self.assertFalse(bad_sarg["passed"])
            self.assertIn("SARGability", bad_sarg["feedback"])

    def test_arena_http_endpoints_do_not_leak_solutions_and_track_progress(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            srv = create_server(host="127.0.0.1", port=0, data_dir=Path(tmp), verbose=False)
            port = srv.server_address[1]
            thread = threading.Thread(target=srv.serve_forever, daemon=True)
            thread.start()
            try:
                base = f"http://127.0.0.1:{port}"
                with urllib.request.urlopen(f"{base}/api/sql-arena/challenges", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    payload = json.loads(resp.read().decode("utf-8"))

                challenges = payload["challenges"]
                self.assertEqual(len(challenges), 15)
                self.assertGreaterEqual(len(payload["concepts_library"]), 6)

                # Ensure NO hints, starter_sql, or solution_sql are exposed to the frontend
                for item in challenges:
                    self.assertNotIn("solution_sql", item)
                    self.assertNotIn("starter_sql", item)
                    self.assertNotIn("hint", item)
                    self.assertIn("concept", item)
                    self.assertTrue(item["concept"]["syntax"])

                # Submit a passing query for arena-01
                req = urllib.request.Request(
                    f"{base}/api/sql-arena/challenge/check",
                    data=json.dumps({
                        "challenge_id": "arena-01",
                        "sql": (
                            "SELECT ProdutoId, Nome, Categoria, PrecoUnitario "
                            "FROM Produtos WHERE Categoria = 'Software' AND PrecoUnitario >= 1000 "
                            "ORDER BY PrecoUnitario DESC"
                        ),
                    }).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=5) as resp:
                    check_res = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(check_res["passed"])

                # Verify independent progress tracking in /api/progress
                with urllib.request.urlopen(f"{base}/api/progress", timeout=5) as resp:
                    prog = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(prog["arena_solved_count"], 1)
                self.assertEqual(prog["arena_total"], 15)
                self.assertEqual(prog["sql_solved_count"], 0)
            finally:
                srv.shutdown()
                srv.server_close()


if __name__ == "__main__":
    unittest.main()
