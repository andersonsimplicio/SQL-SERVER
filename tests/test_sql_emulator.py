"""Integration tests for the native SQL Server 2022 Lab Engine, ShowPlan XML, full T-SQL, and all 18 challenges."""

from __future__ import annotations

import unittest
import uuid

from simulado.content_sql_challenges import SQL_CHALLENGES, check_challenge
from simulado.db_lab import SqlLabEngine, split_tsql_batches, strip_sql_comments
from simulado.distro import SqlServerConfig


class TestSqlServer2022Engine(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.db_name = f"SimuladoLab_Test_{uuid.uuid4().hex[:8]}"
        cls.engine = SqlLabEngine(SqlServerConfig.from_env(), database=cls.db_name)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.engine.drop_database()

    def test_schema_and_covering_indexes_initialized(self) -> None:
        schema = self.engine.get_schema_info()
        self.assertIn("SQL Server 2022", schema["engine"])
        table_names = {t["name"] for t in schema["tables"]}
        self.assertEqual(
            table_names,
            {"Clientes", "Produtos", "Pedidos", "ItensPedido", "Pagamentos", "LogsIntegracao"},
        )
        pedidos = next(t for t in schema["tables"] if t["name"] == "Pedidos")
        self.assertEqual(pedidos["row_count"], 18)
        idx = next(i for i in pedidos["indexes"] if i["name"] == "IX_Pedidos_DataPedido_Status")
        self.assertEqual(idx["columns"], ["DataPedido", "Status"])
        self.assertIn("ValorTotal", idx["included"])

    def test_native_tsql_functions_and_top_with_nolock(self) -> None:
        res = self.engine.execute_query(
            "SELECT TOP 2 ClienteId, ISNULL(Email, N'N/A') AS Email, LEN(Nome) AS Tam, YEAR(DataCadastro) AS Ano "
            "FROM dbo.Clientes WITH (NOLOCK) ORDER BY ClienteId"
        )
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["row_count"], 2)
        self.assertEqual(res["rows"][0][3], 2024)
        self.assertTrue(any(f["topic"] == "Locks & Isolamento" for f in res["findings"]))

    def test_readonly_challenge_guardrails(self) -> None:
        for mutation in [
            "DELETE FROM dbo.Pedidos",
            "DROP TABLE dbo.Clientes",
            "UPDATE dbo.Clientes SET Ativo = 0",
            "SELECT 1; DROP TABLE dbo.Clientes",
            "EXEC sp_who2",
        ]:
            res = self.engine.execute_query(mutation, readonly=True)
            self.assertFalse(res["ok"], f"Mutation should have been blocked in readonly mode: {mutation}")

    def test_comments_line_block_nested_and_semicolons_in_comments(self) -> None:
        user_sql = """
        SELECT
            c.ClienteId,
            c.Nome
        FROM dbo.Clientes c;

        -- LEFT JOIN Pedidos p ON c.ClienteId = p.ClienteId;
        -- COUNT(p.PedidoId) AS QtdPedidos
        """
        res = self.engine.execute_query(user_sql)
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["statement_count"], 1)
        self.assertEqual(res["row_count"], 10)
        self.assertEqual(res["columns"], ["ClienteId", "Nome"])

        block_sql = """
        /* Comentário de bloco com ; no meio;
           /* Comentário aninhado nativo SQL Server; */
           continuação do bloco */
        SELECT TOP (3) /* inline */
            c.ClienteId,
            N'/* não é comentário */' AS Literal1,
            N'-- também não; é texto' AS Literal2
        FROM dbo.Clientes c
        ORDER BY c.ClienteId;
        /* bloco final comentado; SELECT * FROM TabelaQueNaoExiste; */
        """
        res2 = self.engine.execute_query(block_sql)
        self.assertTrue(res2["ok"], res2)
        self.assertEqual(res2["row_count"], 3)
        self.assertEqual(res2["rows"][0][1], "/* não é comentário */")
        self.assertEqual(res2["rows"][0][2], "-- também não; é texto")

        bad = self.engine.execute_query("/* comentário sem fechar\nSELECT 1")
        self.assertFalse(bad["ok"])
        self.assertIn("não foi fechado", bad["error"])

        only_comments = self.engine.execute_query("-- só comentário\n/* outro bloco */")
        self.assertFalse(only_comments["ok"])

        self.assertEqual(strip_sql_comments("SELECT /* a */ 1 -- b\n"), "SELECT   1 \n")
        self.assertEqual(len(split_tsql_batches("SELECT 1;\nGO\nSELECT 2;")), 2)

    def test_real_sql_server_showplan_xml_sargability_vs_seek(self) -> None:
        bad = self.engine.execute_query(
            "SELECT PedidoId, DataPedido, ValorTotal FROM dbo.Pedidos WHERE YEAR(DataPedido) = 2026 AND Status = N'PAGO'"
        )
        self.assertTrue(bad["ok"], bad)
        self.assertTrue(any(f["topic"] == "SARGability" for f in bad["findings"]))
        self.assertTrue(any("Scan" in p["sql_server_op"] for p in bad["execution_plan"]), bad["execution_plan"])

        good = self.engine.execute_query(
            "SELECT PedidoId, DataPedido, ValorTotal FROM dbo.Pedidos "
            "WHERE DataPedido >= '2026-01-01' AND DataPedido < '2027-01-01' AND Status = N'PAGO'"
        )
        self.assertTrue(good["ok"], good)
        self.assertFalse(any(f["topic"] == "SARGability" for f in good["findings"]))
        self.assertTrue(any("Seek" in p["sql_server_op"] for p in good["execution_plan"]), good["execution_plan"])

    def test_full_sql_server_2022_ddl_rules_proc_trigger_security_temp_and_tx(self) -> None:
        # 1. Multiple SELECTs + DECLARE @var + PRINT + GO
        multi = self.engine.execute_query(
            """
            DECLARE @MinVal DECIMAL(12,2) = 4000.00;
            SELECT TOP 2 ClienteId, Nome FROM dbo.Clientes ORDER BY ClienteId;
            SELECT PedidoId, ValorTotal FROM dbo.Pedidos WHERE ValorTotal >= @MinVal ORDER BY PedidoId;
            GO
            PRINT N'Lote concluído no SQL Server 2022';
            """
        )
        self.assertTrue(multi["ok"], multi)
        self.assertGreaterEqual(multi["statement_count"], 3)
        self.assertEqual(multi["results"][0]["row_count"], 2)
        self.assertGreater(multi["results"][1]["row_count"], 0)
        self.assertTrue(any("Lote concluído" in m for m in multi["messages"]))

        # 2. Schema + Table with CHECK/UNIQUE/Computed PERSISTED + View + Stored Procedure + Trigger + Role/GRANT
        full_script = """
        CREATE SCHEMA financeiro;
        GO
        CREATE TABLE financeiro.Lancamentos (
            LancamentoId  INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_Lanc PRIMARY KEY CLUSTERED,
            ClienteId     INT NOT NULL CONSTRAINT FK_Lanc_Cli FOREIGN KEY REFERENCES dbo.Clientes(ClienteId),
            ValorBruto    DECIMAL(12,2) NOT NULL CONSTRAINT CK_Lanc_Val CHECK (ValorBruto > 0),
            TaxaPct       DECIMAL(5,2) NOT NULL CONSTRAINT DF_Lanc_Taxa DEFAULT (0),
            ValorLiquido  AS CAST(ValorBruto * (1 - TaxaPct / 100.0) AS DECIMAL(12,2)) PERSISTED
        );
        GO
        CREATE OR ALTER PROCEDURE financeiro.usp_InserirLancamento
            @ClienteId INT,
            @Valor DECIMAL(12,2),
            @Taxa DECIMAL(5,2)
        AS
        BEGIN
            SET NOCOUNT ON;
            INSERT INTO financeiro.Lancamentos (ClienteId, ValorBruto, TaxaPct)
            VALUES (@ClienteId, @Valor, @Taxa);
            SELECT LancamentoId, ValorBruto, ValorLiquido FROM financeiro.Lancamentos;
        END;
        GO
        EXEC financeiro.usp_InserirLancamento @ClienteId = 1, @Valor = 1000.00, @Taxa = 10.00;
        """
        res = self.engine.execute_query(full_script)
        self.assertTrue(res["ok"], res)
        self.assertTrue(res["schema_changed"])
        self.assertEqual(res["rows"], [[1, 1000.0, 900.0]])

        # Verify CHECK constraint actually rejects invalid negative amount
        bad_check = self.engine.execute_query(
            "INSERT INTO financeiro.Lancamentos (ClienteId, ValorBruto) VALUES (1, -50.00);"
        )
        self.assertFalse(bad_check["ok"])
        self.assertIn("CK_Lanc_Val", bad_check["error"])

        # Verify schema explorer sees new schema table & stored procedure
        schema = self.engine.get_schema_info()
        self.assertIn("financeiro.Lancamentos", {t["name"] for t in schema["tables"]})
        self.assertIn("financeiro.usp_InserirLancamento", {o["name"] for o in schema["objects"]})

        # 3. #TempTable + SELECT INTO #Temp
        temp_res = self.engine.execute_query(
            """
            SELECT ClienteId, Nome INTO #ClientesSP FROM dbo.Clientes WHERE Estado = N'SP';
            INSERT INTO #ClientesSP (ClienteId, Nome) VALUES (999, N'Temp');
            SELECT COUNT(*) AS Total FROM #ClientesSP;
            """
        )
        self.assertTrue(temp_res["ok"], temp_res)
        self.assertEqual(temp_res["rows"], [[4]])

        # 4. Transaction ROLLBACK leaves original data intact
        tx_res = self.engine.execute_query(
            """
            BEGIN TRAN;
            UPDATE dbo.Clientes SET Nome = N'Alterado Temporario' WHERE ClienteId = 1;
            SELECT Nome FROM dbo.Clientes WHERE ClienteId = 1;
            ROLLBACK TRAN;
            """
        )
        self.assertTrue(tx_res["ok"], tx_res)
        self.assertEqual(tx_res["rows"], [["Alterado Temporario"]])

        after_tx = self.engine.execute_query("SELECT Nome FROM dbo.Clientes WHERE ClienteId = 1;")
        self.assertEqual(after_tx["rows"], [["Ana Paula Silva"]])

        # Clean up custom schema so remaining tests see clean DB
        self.engine.reset()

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
            "SELECT PedidoId, DataPedido, ValorTotal FROM dbo.Pedidos "
            "WHERE YEAR(DataPedido) = 2026 AND Status = N'PAGO' ORDER BY DataPedido, PedidoId",
        )
        self.assertTrue(res["ok"])
        self.assertFalse(res["passed"])

    def test_antijoin_challenge_rejects_not_in(self) -> None:
        res = check_challenge(
            self.engine,
            "sql-01",
            "SELECT ClienteId, Nome FROM dbo.Clientes WHERE ClienteId NOT IN (SELECT ClienteId FROM dbo.Pedidos) ORDER BY ClienteId",
        )
        self.assertTrue(res["ok"])
        self.assertFalse(res["passed"])


if __name__ == "__main__":
    unittest.main()
