"""Unit tests for the SQLite-backed SQL Server emulator, SARGability analyzer, and all 12 SQL challenges."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from simulado.content_sql_challenges import SQL_CHALLENGES, check_challenge
from simulado.db_lab import SqlLabEngine, translate_tsql


class TestSqlEmulator(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.engine = SqlLabEngine(Path(self.tmpdir.name) / "lab_test.db")

    def tearDown(self) -> None:
        self.tmpdir.cleanup()

    def test_schema_and_indexes_initialized(self) -> None:
        schema = self.engine.get_schema_info()
        table_names = {t["name"] for t in schema["tables"]}
        self.assertEqual(
            table_names,
            {"Clientes", "Produtos", "Pedidos", "ItensPedido", "Pagamentos", "LogsIntegracao"},
        )
        pedidos = next(t for t in schema["tables"] if t["name"] == "Pedidos")
        self.assertGreaterEqual(pedidos["row_count"], 18)
        idx_names = {i["name"] for i in pedidos["indexes"]}
        self.assertIn("IX_Pedidos_DataPedido_Status", idx_names)

    def test_tsql_translation_top_dbo_and_nolock(self) -> None:
        translated, notes = translate_tsql("SELECT TOP 3 PedidoId FROM dbo.Pedidos WITH (NOLOCK) ORDER BY PedidoId")
        self.assertIn("LIMIT 3", translated)
        self.assertNotIn("dbo.", translated)
        self.assertNotIn("NOLOCK", translated.upper())
        self.assertEqual(len(notes), 3)

    def test_tsql_functions_execution(self) -> None:
        res = self.engine.execute_query(
            "SELECT TOP 2 ClienteId, ISNULL(Email, 'N/A') AS Email, LEN(Nome) AS Tam, YEAR(DataCadastro) AS Ano "
            "FROM Clientes ORDER BY ClienteId"
        )
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["row_count"], 2)
        self.assertEqual(res["rows"][0][3], 2024)

    def test_readonly_and_safety_guardrails(self) -> None:
        for dangerous in [
            "DELETE FROM Pedidos",
            "DROP TABLE Clientes",
            "UPDATE Clientes SET Ativo = 0",
            "SELECT 1; DROP TABLE Clientes",
        ]:
            res = self.engine.execute_query(dangerous)
            self.assertFalse(res["ok"], f"Query should have been blocked: {dangerous}")

    def test_sargability_warning_vs_index_seek(self) -> None:
        bad = self.engine.execute_query(
            "SELECT PedidoId, DataPedido, ValorTotal FROM Pedidos WHERE YEAR(DataPedido) = 2026 AND Status = 'PAGO'"
        )
        self.assertTrue(bad["ok"])
        self.assertTrue(any(f["topic"] == "SARGability" for f in bad["findings"]))

        good = self.engine.execute_query(
            "SELECT PedidoId, DataPedido, ValorTotal FROM Pedidos "
            "WHERE DataPedido >= '2026-01-01' AND DataPedido < '2027-01-01' AND Status = 'PAGO'"
        )
        self.assertTrue(good["ok"])
        self.assertFalse(any(f["topic"] == "SARGability" for f in good["findings"]))
        self.assertTrue(any("Seek" in p["sql_server_op"] for p in good["execution_plan"]))

    def test_all_18_sql_challenges_pass_with_reference_solution(self) -> None:
        self.assertEqual(len(SQL_CHALLENGES), 18)
        warmup = [c for c in SQL_CHALLENGES if c.get("track") == "aquecimento"]
        self.assertEqual(len(warmup), 6)
        for ch in SQL_CHALLENGES:
            with self.subTest(challenge=ch["id"]):
                res = check_challenge(self.engine, ch["id"], ch["solution_sql"])
                self.assertTrue(res["ok"], res)
                self.assertTrue(res["passed"], f"Challenge {ch['id']} failed: {res.get('feedback')}")

    def test_sargability_challenge_rejects_year_function(self) -> None:
        res = check_challenge(
            self.engine,
            "sql-08",
            "SELECT PedidoId, DataPedido, ValorTotal FROM Pedidos "
            "WHERE YEAR(DataPedido) = 2026 AND Status = 'PAGO' ORDER BY DataPedido, PedidoId",
        )
        self.assertTrue(res["ok"])
        self.assertFalse(res["passed"])

    def test_antijoin_challenge_rejects_not_in(self) -> None:
        res = check_challenge(
            self.engine,
            "sql-01",
            "SELECT ClienteId, Nome FROM Clientes WHERE ClienteId NOT IN (SELECT ClienteId FROM Pedidos) ORDER BY ClienteId",
        )
        self.assertTrue(res["ok"])
        self.assertFalse(res["passed"])


if __name__ == "__main__":
    unittest.main()
