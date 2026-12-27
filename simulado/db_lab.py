"""Native Microsoft SQL Server 2022 Lab Engine (via pure-Python python-tds).

Provides:
- Real SQL Server 2022 database (`SimuladoLab`) with realistic ERP/E-commerce schema,
  CLUSTERED / NONCLUSTERED Covering Indexes (`INCLUDE`), CHECK / UNIQUE / FK constraints,
  and NULL edge cases.
- Full native T-SQL execution: multi-batch (`GO`), multi-statement (`;`), `--` and nested
  `/* /* ... */ */` comments, DDL, DML, TCL, `#TempTable`, Stored Procedures, Functions,
  Triggers, Views, Schemas, Roles, Permissions, `PRINT`, `SET STATISTICS IO/TIME`.
- Real SQL Server Query Optimizer ShowPlan XML parsing (`SET SHOWPLAN_XML ON`) including
  Index Seek/Scan, Key Lookup, Sort, Estimated Cost, Warnings (`CONVERT_IMPLICIT`), and
  Missing Index recommendations.
- Static SARGability & OLTP best-practices analyzer.
"""

from __future__ import annotations

import datetime as _dt
import decimal
import re
import uuid
import xml.etree.ElementTree as ET
from typing import Any

import pytds

from simulado.distro import SqlServerConfig


SHOWPLAN_NS = {"sp": "http://schemas.microsoft.com/sqlserver/2004/07/showplan"}


SCHEMA_BATCHES: list[str] = [
    """
    CREATE TABLE dbo.Clientes (
        ClienteId    INT           NOT NULL CONSTRAINT PK_Clientes PRIMARY KEY CLUSTERED,
        Nome         NVARCHAR(120) NOT NULL,
        Email        NVARCHAR(160) NULL,
        Segmento     NVARCHAR(40)  NULL,
        Estado       NVARCHAR(2)   NOT NULL,
        Ativo        BIT           NOT NULL CONSTRAINT DF_Clientes_Ativo DEFAULT (1),
        DataCadastro DATE          NOT NULL
    );

    CREATE TABLE dbo.Produtos (
        ProdutoId     INT           NOT NULL CONSTRAINT PK_Produtos PRIMARY KEY CLUSTERED,
        SKU           NVARCHAR(30)  NOT NULL CONSTRAINT UQ_Produtos_SKU UNIQUE,
        Nome          NVARCHAR(120) NOT NULL,
        Categoria     NVARCHAR(60)  NOT NULL,
        PrecoUnitario DECIMAL(12,2) NOT NULL CONSTRAINT CK_Produtos_PrecoUnitario CHECK (PrecoUnitario >= 0),
        CustoUnitario DECIMAL(12,2) NULL,
        Estoque       INT           NOT NULL CONSTRAINT DF_Produtos_Estoque DEFAULT (0)
                                             CONSTRAINT CK_Produtos_Estoque CHECK (Estoque >= 0)
    );

    CREATE TABLE dbo.Pedidos (
        PedidoId   INT           NOT NULL CONSTRAINT PK_Pedidos PRIMARY KEY CLUSTERED,
        ClienteId  INT           NOT NULL CONSTRAINT FK_Pedidos_Clientes FOREIGN KEY REFERENCES dbo.Clientes(ClienteId),
        DataPedido DATE          NOT NULL,
        Status     NVARCHAR(20)  NOT NULL CONSTRAINT CK_Pedidos_Status CHECK (Status IN (N'PAGO', N'PENDENTE', N'CANCELADO')),
        ValorTotal DECIMAL(12,2) NOT NULL CONSTRAINT CK_Pedidos_ValorTotal CHECK (ValorTotal >= 0),
        Desconto   DECIMAL(12,2) NULL     CONSTRAINT CK_Pedidos_Desconto CHECK (Desconto IS NULL OR Desconto >= 0),
        Canal      NVARCHAR(20)  NOT NULL
    );

    CREATE TABLE dbo.ItensPedido (
        ItemId        INT           NOT NULL CONSTRAINT PK_ItensPedido PRIMARY KEY CLUSTERED,
        PedidoId      INT           NOT NULL CONSTRAINT FK_ItensPedido_Pedidos FOREIGN KEY REFERENCES dbo.Pedidos(PedidoId),
        ProdutoId     INT           NOT NULL CONSTRAINT FK_ItensPedido_Produtos FOREIGN KEY REFERENCES dbo.Produtos(ProdutoId),
        Quantidade    INT           NOT NULL CONSTRAINT CK_ItensPedido_Quantidade CHECK (Quantidade > 0),
        PrecoAplicado DECIMAL(12,2) NOT NULL CONSTRAINT CK_ItensPedido_PrecoAplicado CHECK (PrecoAplicado >= 0)
    );

    CREATE TABLE dbo.Pagamentos (
        PagamentoId     INT           NOT NULL CONSTRAINT PK_Pagamentos PRIMARY KEY CLUSTERED,
        PedidoId        INT           NOT NULL CONSTRAINT FK_Pagamentos_Pedidos FOREIGN KEY REFERENCES dbo.Pedidos(PedidoId),
        Metodo          NVARCHAR(20)  NOT NULL,
        StatusPagamento NVARCHAR(20)  NOT NULL,
        ValorPago       DECIMAL(12,2) NULL,
        DataPagamento   DATE          NULL,
        IdempotencyKey  NVARCHAR(80)  NOT NULL CONSTRAINT UQ_Pagamentos_IdempotencyKey UNIQUE
    );

    CREATE TABLE dbo.LogsIntegracao (
        LogId       INT           NOT NULL CONSTRAINT PK_LogsIntegracao PRIMARY KEY CLUSTERED,
        Endpoint    NVARCHAR(120) NOT NULL,
        MetodoHttp  NVARCHAR(10)  NOT NULL,
        StatusCode  INT           NOT NULL,
        TempoMs     INT           NOT NULL,
        Tentativa   INT           NOT NULL CONSTRAINT DF_LogsIntegracao_Tentativa DEFAULT (1),
        CriadoEm    DATETIME2(0)  NOT NULL,
        ErroDetalhe NVARCHAR(250) NULL
    );
    """,
    """
    -- Nonclustered Covering Indexes (SQL Server 2022 INCLUDE) for OLTP SARGability labs
    CREATE NONCLUSTERED INDEX IX_Pedidos_DataPedido_Status
        ON dbo.Pedidos (DataPedido, Status)
        INCLUDE (ValorTotal, ClienteId);

    CREATE NONCLUSTERED INDEX IX_Pedidos_ClienteId_DataPedido
        ON dbo.Pedidos (ClienteId, DataPedido)
        INCLUDE (Status, ValorTotal, Desconto);

    CREATE NONCLUSTERED INDEX IX_ItensPedido_PedidoId
        ON dbo.ItensPedido (PedidoId)
        INCLUDE (ProdutoId, Quantidade, PrecoAplicado);

    CREATE NONCLUSTERED INDEX IX_Pagamentos_PedidoId_Status
        ON dbo.Pagamentos (PedidoId, StatusPagamento)
        INCLUDE (ValorPago, Metodo);

    CREATE NONCLUSTERED INDEX IX_Clientes_Estado_Ativo
        ON dbo.Clientes (Estado, Ativo)
        INCLUDE (Nome, Email, Segmento);

    CREATE NONCLUSTERED INDEX IX_LogsIntegracao_CriadoEm_Status
        ON dbo.LogsIntegracao (CriadoEm, StatusCode)
        INCLUDE (Endpoint, TempoMs);
    """,
]


def _seed_data(conn: pytds.Connection) -> None:
    clientes = [
        (1, "Ana Paula Silva", "ana.silva@empresa.com", "Enterprise", "SP", 1, "2024-01-15"),
        (2, "Bruno Costa", "bruno.costa@loja.com", "SMB", "RJ", 1, "2024-03-10"),
        (3, "Carla Mendes", None, "Enterprise", "SP", 1, "2024-05-22"),
        (4, "Diego Ferreira", "diego@tech.io", None, "MG", 1, "2024-07-01"),
        (5, "Eduarda Lima", "eduarda@corp.com", "Mid-Market", "PR", 1, "2024-08-19"),
        (6, "Felipe Rocha", None, "SMB", "RS", 0, "2024-09-05"),
        (7, "Gabriela Alves", "gabi.alves@mail.com", "Enterprise", "SP", 1, "2025-01-11"),
        (8, "Henrique Souza", "henrique@startup.dev", None, "BA", 1, "2025-02-20"),
        (9, "Isabela Martins", "isabela@retail.com", "Mid-Market", "RJ", 1, "2025-04-03"),
        (10, "João Pedro Nunes", "jp.nunes@ind.com", "SMB", "SC", 0, "2025-06-14"),
    ]
    produtos = [
        (1, "SKU-SQL-01", "Licença SQL Enterprise", "Software", 2500.00, 800.00, 50),
        (2, "SKU-API-02", "Gateway API Pro", "Software", 1200.00, 350.00, 120),
        (3, "SKU-MON-03", "Monitor APM Cloud", "Observabilidade", 950.00, 300.00, 80),
        (4, "SKU-CON-04", "Consultoria Tuning 10h", "Servicos", 3200.00, None, 999),
        (5, "SKU-BKP-05", "Backup Automatizado 5TB", "Infraestrutura", 600.00, 210.00, 200),
        (6, "SKU-SEC-06", "WAF + Rate Limit", "Seguranca", 1500.00, 450.00, 60),
        (7, "SKU-ETL-07", "Conector ERP XML", "Integracao", 1800.00, None, 40),
        (8, "SKU-SUP-08", "Suporte 24x7 SLA", "Servicos", 1100.00, 400.00, 999),
    ]
    pedidos = [
        (101, 1, "2025-11-10", "PAGO", 3700.00, 200.00, "API"),
        (102, 2, "2025-11-25", "PAGO", 1200.00, None, "WEB"),
        (103, 3, "2025-12-05", "CANCELADO", 2500.00, 0.00, "API"),
        (104, 1, "2025-12-18", "PAGO", 4150.00, 150.00, "API"),
        (105, 1, "2026-01-12", "PAGO", 3200.00, None, "API"),
        (106, 2, "2026-01-20", "PAGO", 2150.00, 100.00, "WEB"),
        (107, 3, "2026-02-04", "PAGO", 4300.00, 300.00, "API"),
        (108, 4, "2026-02-14", "PENDENTE", 1800.00, None, "WEB"),
        (109, 5, "2026-03-02", "PAGO", 2700.00, 50.00, "ERP"),
        (110, 1, "2026-03-15", "PAGO", 5000.00, 500.00, "API"),
        (111, 7, "2026-04-08", "PAGO", 3600.00, None, "API"),
        (112, 3, "2026-04-22", "PAGO", 2950.00, 150.00, "ERP"),
        (113, 5, "2026-05-10", "CANCELADO", 1500.00, None, "WEB"),
        (114, 7, "2026-05-19", "PAGO", 4400.00, 200.00, "API"),
        (115, 2, "2026-06-01", "PAGO", 1800.00, None, "WEB"),
        (116, 9, "2026-06-18", "PENDENTE", 2500.00, 100.00, "API"),
        (117, 7, "2026-07-05", "PAGO", 3100.00, None, "API"),
        (118, 4, "2026-07-21", "PAGO", 1550.00, 50.00, "WEB"),
    ]
    itens = [
        (1, 101, 1, 1, 2500.00),
        (2, 101, 2, 1, 1200.00),
        (3, 102, 2, 1, 1200.00),
        (4, 103, 1, 1, 2500.00),
        (5, 104, 4, 1, 3200.00),
        (6, 104, 3, 1, 950.00),
        (7, 105, 4, 1, 3200.00),
        (8, 106, 2, 1, 1200.00),
        (9, 106, 3, 1, 950.00),
        (10, 107, 1, 1, 2500.00),
        (11, 107, 7, 1, 1800.00),
        (12, 108, 7, 1, 1800.00),
        (13, 109, 5, 2, 600.00),
        (14, 109, 6, 1, 1500.00),
        (15, 110, 1, 2, 2500.00),
        (16, 111, 7, 2, 1800.00),
        (17, 112, 2, 1, 1200.00),
        (18, 112, 3, 1, 950.00),
        (19, 112, 5, 1, 800.00),
        (20, 113, 6, 1, 1500.00),
        (21, 114, 4, 1, 3200.00),
        (22, 114, 2, 1, 1200.00),
        (23, 115, 7, 1, 1800.00),
        (24, 116, 1, 1, 2500.00),
        (25, 117, 6, 1, 1500.00),
        (26, 117, 8, 1, 1600.00),
        (27, 118, 3, 1, 950.00),
        (28, 118, 5, 1, 600.00),
    ]
    pagamentos = [
        (1, 101, "PIX", "APROVADO", 3500.00, "2025-11-10", "idem-101-a"),
        (2, 102, "CARTAO", "APROVADO", 1200.00, "2025-11-25", "idem-102-a"),
        (3, 103, "BOLETO", "RECUSADO", None, None, "idem-103-a"),
        (4, 104, "PIX", "APROVADO", 4000.00, "2025-12-18", "idem-104-a"),
        (5, 105, "BOLETO", "APROVADO", 3200.00, "2026-01-13", "idem-105-a"),
        (6, 106, "CARTAO", "RECUSADO", None, "2026-01-20", "idem-106-a"),
        (7, 106, "PIX", "APROVADO", 2050.00, "2026-01-20", "idem-106-b"),
        (8, 107, "CARTAO", "APROVADO", 4000.00, "2026-02-04", "idem-107-a"),
        (9, 109, "PIX", "APROVADO", 2650.00, "2026-03-02", "idem-109-a"),
        (10, 110, "PIX", "APROVADO", 4500.00, "2026-03-15", "idem-110-a"),
        (11, 111, "CARTAO", "APROVADO", 3600.00, "2026-04-08", "idem-111-a"),
        (12, 112, "BOLETO", "APROVADO", 2800.00, "2026-04-23", "idem-112-a"),
        (13, 114, "PIX", "APROVADO", 4200.00, "2026-05-19", "idem-114-a"),
        (14, 115, "CARTAO", "APROVADO", 1800.00, "2026-06-01", "idem-115-a"),
        (15, 117, "PIX", "APROVADO", 3100.00, "2026-07-05", "idem-117-a"),
        (16, 118, "PIX", "APROVADO", 1500.00, "2026-07-21", "idem-118-a"),
    ]
    logs = [
        (1, "/api/v1/pedidos", "POST", 201, 145, 1, "2026-06-01 09:00:00", None),
        (2, "/api/v1/pedidos", "POST", 422, 32, 1, "2026-06-01 09:05:12", "ValorTotal negativo"),
        (3, "/api/v1/pagamentos", "POST", 503, 5012, 1, "2026-06-01 09:10:00", "Gateway timeout"),
        (4, "/api/v1/pagamentos", "POST", 503, 5008, 2, "2026-06-01 09:10:03", "Gateway timeout"),
        (5, "/api/v1/pagamentos", "POST", 200, 210, 3, "2026-06-01 09:10:09", None),
        (6, "/api/v1/clientes", "GET", 401, 15, 1, "2026-06-01 10:00:00", "Token expirado"),
        (7, "/api/v1/clientes", "GET", 200, 88, 2, "2026-06-01 10:00:05", None),
        (8, "/api/v1/pagamentos", "POST", 409, 41, 1, "2026-06-02 11:20:00", "Idempotency-Key conflito"),
        (9, "/api/v1/estoque", "PATCH", 429, 22, 1, "2026-06-02 14:30:00", "Rate limit exceeded"),
        (10, "/api/v1/estoque", "PATCH", 200, 120, 2, "2026-06-02 14:30:05", None),
        (11, "/api/v1/pedidos", "GET", 500, 890, 1, "2026-06-03 16:00:00", "Deadlock victim 1205"),
        (12, "/api/v1/pedidos", "GET", 200, 110, 2, "2026-06-03 16:00:02", None),
    ]

    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO dbo.Clientes (ClienteId, Nome, Email, Segmento, Estado, Ativo, DataCadastro) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s)",
            clientes,
        )
        cur.executemany(
            "INSERT INTO dbo.Produtos (ProdutoId, SKU, Nome, Categoria, PrecoUnitario, CustoUnitario, Estoque) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s)",
            produtos,
        )
        cur.executemany(
            "INSERT INTO dbo.Pedidos (PedidoId, ClienteId, DataPedido, Status, ValorTotal, Desconto, Canal) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s)",
            pedidos,
        )
        cur.executemany(
            "INSERT INTO dbo.ItensPedido (ItemId, PedidoId, ProdutoId, Quantidade, PrecoAplicado) "
            "VALUES (%s, %s, %s, %s, %s)",
            itens,
        )
        cur.executemany(
            "INSERT INTO dbo.Pagamentos (PagamentoId, PedidoId, Metodo, StatusPagamento, ValorPago, DataPagamento, IdempotencyKey) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s)",
            pagamentos,
        )
        cur.executemany(
            "INSERT INTO dbo.LogsIntegracao (LogId, Endpoint, MetodoHttp, StatusCode, TempoMs, Tentativa, CriadoEm, ErroDetalhe) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            logs,
        )
    conn.commit()


def strip_sql_comments(sql: str) -> str:
    """Remove `-- ...` and `/* ... */` (including nested T-SQL block comments) outside strings/identifiers."""
    out: list[str] = []
    i = 0
    n = len(sql)
    while i < n:
        ch = sql[i]
        if ch == "'":
            start = i
            i += 1
            while i < n:
                if sql[i] == "'":
                    if i + 1 < n and sql[i + 1] == "'":
                        i += 2
                    else:
                        i += 1
                        break
                else:
                    i += 1
            out.append(sql[start:i])
            continue
        if ch == '"':
            start = i
            i += 1
            while i < n:
                if sql[i] == '"':
                    if i + 1 < n and sql[i + 1] == '"':
                        i += 2
                    else:
                        i += 1
                        break
                else:
                    i += 1
            out.append(sql[start:i])
            continue
        if ch == "[":
            start = i
            i += 1
            while i < n:
                if sql[i] == "]":
                    if i + 1 < n and sql[i + 1] == "]":
                        i += 2
                    else:
                        i += 1
                        break
                else:
                    i += 1
            out.append(sql[start:i])
            continue
        if ch == "-" and i + 1 < n and sql[i + 1] == "-":
            i += 2
            while i < n and sql[i] != "\n":
                i += 1
            if i < n and sql[i] == "\n":
                out.append("\n")
                i += 1
            continue
        if ch == "/" and i + 1 < n and sql[i + 1] == "*":
            depth = 1
            i += 2
            while i < n and depth > 0:
                if sql[i] == "/" and i + 1 < n and sql[i + 1] == "*":
                    depth += 1
                    i += 2
                elif sql[i] == "*" and i + 1 < n and sql[i + 1] == "/":
                    depth -= 1
                    i += 2
                else:
                    i += 1
            if depth > 0:
                raise ValueError("Comentário de bloco `/* ... */` não foi fechado.")
            out.append(" ")
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def split_tsql_batches(sql: str) -> list[str]:
    """Split a T-SQL script into batches separated by standalone `GO` lines (SSMS semantics).

    Respects single-quoted strings, double-quoted / bracketed identifiers, `--` comments,
    and nested `/* /* ... */ */` block comments. Preserves multiple `;`-separated statements
    within each batch so `DECLARE @var`, `CREATE PROCEDURE`, `CREATE TRIGGER`, and `TRY...CATCH`
    work natively on SQL Server 2022.
    """
    batches: list[str] = []
    buf: list[str] = []
    i = 0
    n = len(sql)
    at_line_start = True

    def flush() -> None:
        raw_batch = "".join(buf).strip()
        buf.clear()
        if not raw_batch:
            return
        if strip_sql_comments(raw_batch).strip():
            batches.append(raw_batch)

    while i < n:
        ch = sql[i]

        if at_line_start:
            line_end = sql.find("\n", i)
            if line_end == -1:
                line_end = n
            line_text = sql[i:line_end]
            if re.match(r"^[ \t]*GO[ \t]*(?:\d+[ \t]*)?(?:;?[ \t]*)(?:--.*)?\r?$", line_text, re.IGNORECASE):
                flush()
                i = line_end + 1 if line_end < n else n
                at_line_start = True
                continue

        if ch == "'":
            start = i
            i += 1
            while i < n:
                if sql[i] == "'":
                    if i + 1 < n and sql[i + 1] == "'":
                        i += 2
                    else:
                        i += 1
                        break
                else:
                    i += 1
            buf.append(sql[start:i])
            at_line_start = False
            continue

        if ch == '"':
            start = i
            i += 1
            while i < n:
                if sql[i] == '"':
                    if i + 1 < n and sql[i + 1] == '"':
                        i += 2
                    else:
                        i += 1
                        break
                else:
                    i += 1
            buf.append(sql[start:i])
            at_line_start = False
            continue

        if ch == "[":
            start = i
            i += 1
            while i < n:
                if sql[i] == "]":
                    if i + 1 < n and sql[i + 1] == "]":
                        i += 2
                    else:
                        i += 1
                        break
                else:
                    i += 1
            buf.append(sql[start:i])
            at_line_start = False
            continue

        if ch == "-" and i + 1 < n and sql[i + 1] == "-":
            start = i
            i += 2
            while i < n and sql[i] != "\n":
                i += 1
            buf.append(sql[start:i])
            at_line_start = False
            continue

        if ch == "/" and i + 1 < n and sql[i + 1] == "*":
            start = i
            depth = 1
            i += 2
            while i < n and depth > 0:
                if sql[i] == "/" and i + 1 < n and sql[i + 1] == "*":
                    depth += 1
                    i += 2
                elif sql[i] == "*" and i + 1 < n and sql[i + 1] == "/":
                    depth -= 1
                    i += 2
                else:
                    i += 1
            if depth > 0:
                raise ValueError("Comentário de bloco `/* ... */` não foi fechado.")
            buf.append(sql[start:i])
            at_line_start = False
            continue

        buf.append(ch)
        if ch == "\n":
            at_line_start = True
        elif ch not in (" ", "\t", "\r"):
            at_line_start = False
        i += 1

    flush()
    return batches


def _serialize_cell(val: Any) -> Any:
    if val is None:
        return None
    if isinstance(val, bool):
        return 1 if val else 0
    if isinstance(val, decimal.Decimal):
        return float(val)
    if isinstance(val, _dt.datetime):
        return val.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(val, _dt.date):
        return val.isoformat()
    if isinstance(val, _dt.time):
        return val.isoformat()
    if isinstance(val, uuid.UUID):
        return str(val)
    if isinstance(val, (bytes, bytearray)):
        return "0x" + bytes(val).hex().upper()
    return val


def _classify_relop(physical_op: str, logical_op: str) -> tuple[str, str]:
    op_upper = physical_op.upper()
    if "SEEK" in op_upper:
        return "Ótimo (busca direta por índice B-Tree)", "good"
    if "KEY LOOKUP" in op_upper or "RID LOOKUP" in op_upper:
        return "Atenção (Key Lookup — avalie Covering Index com INCLUDE)", "warn"
    if "SCAN" in op_upper:
        return "Atenção (varredura completa — verifique índice / SARGability)", "warn"
    if "SORT" in op_upper:
        return "Ordenação em memória/TempDB", "info"
    if "SPOOL" in op_upper:
        return "Spool em TempDB", "warn"
    if "HASH" in op_upper:
        return f"Operador Hash ({logical_op})", "info"
    if "NESTED LOOPS" in op_upper:
        return f"Join Nested Loops ({logical_op})", "info"
    if "MERGE JOIN" in op_upper:
        return f"Merge Join ({logical_op})", "good"
    return f"Operador {logical_op or physical_op}", "info"


def parse_showplan_xml(xml_text: str) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    """Parse real SQL Server 2022 ShowPlan XML into plan nodes and optimizer findings."""
    plan_rows: list[dict[str, Any]] = []
    extra_findings: list[dict[str, str]] = []
    if not xml_text or "<ShowPlanXML" not in xml_text:
        return plan_rows, extra_findings

    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return plan_rows, extra_findings

    # 1. Extract RelOp operators
    for relop in root.findall(".//sp:RelOp", SHOWPLAN_NS):
        phys = relop.attrib.get("PhysicalOp", "Operator")
        logic = relop.attrib.get("LogicalOp", phys)
        est_rows = relop.attrib.get("EstimateRows", "")
        est_cost = relop.attrib.get("EstimatedTotalSubtreeCost", "")

        obj_el = relop.find(".//sp:Object", SHOWPLAN_NS)
        obj_desc = ""
        if obj_el is not None:
            schema = obj_el.attrib.get("Schema", "").strip("[]")
            table = obj_el.attrib.get("Table", "").strip("[]")
            index = obj_el.attrib.get("Index", "").strip("[]")
            parts = [p for p in (f"{schema}.{table}" if schema and table else table, f"[{index}]" if index else "") if p]
            obj_desc = " ".join(parts)

        cost_hint, severity = _classify_relop(phys, logic)
        detail_bits = [bit for bit in (obj_desc, f"EstRows: {est_rows}" if est_rows else "", f"SubtreeCost: {est_cost}" if est_cost else "") if bit]
        plan_rows.append({
            "sql_server_op": phys,
            "logical_op": logic,
            "cost_hint": cost_hint,
            "severity": severity,
            "sqlite_detail": " | ".join(detail_bits) if detail_bits else logic,
        })

    # 2. Extract SQL Server Optimizer Warnings (CONVERT_IMPLICIT, NoJoinPredicate, etc.)
    for warn in root.findall(".//sp:Warnings", SHOWPLAN_NS):
        if warn.attrib.get("NoJoinPredicate") == "1":
            extra_findings.append({
                "level": "warning",
                "topic": "Optimizer Warning",
                "message": "SQL Server detectou `NoJoinPredicate` (possível produto cartesiano / `CROSS JOIN` acidental).",
            })
        for conv in warn.findall(".//sp:PlanAffectingConvert", SHOWPLAN_NS):
            issue = conv.attrib.get("ConvertIssue", "Cardinality Estimate")
            expr = conv.attrib.get("Expression", "")
            extra_findings.append({
                "level": "warning",
                "topic": "CONVERT_IMPLICIT",
                "message": f"SQL Server reportou conversão implícita afetando `{issue}`: `{expr}`.",
            })

    # 3. Extract Missing Index Recommendations directly from SQL Server 2022 Query Optimizer
    for grp in root.findall(".//sp:MissingIndexGroup", SHOWPLAN_NS):
        impact = grp.attrib.get("Impact", "")
        mi = grp.find("sp:MissingIndex", SHOWPLAN_NS)
        if mi is None:
            continue
        tbl = f"{mi.attrib.get('Schema', '')}.{mi.attrib.get('Table', '')}".strip(".")
        eq_cols = [c.attrib.get("Name", "") for cg in mi.findall("sp:ColumnGroup[@Usage='EQUALITY']", SHOWPLAN_NS) for c in cg.findall("sp:Column", SHOWPLAN_NS)]
        ineq_cols = [c.attrib.get("Name", "") for cg in mi.findall("sp:ColumnGroup[@Usage='INEQUALITY']", SHOWPLAN_NS) for c in cg.findall("sp:Column", SHOWPLAN_NS)]
        inc_cols = [c.attrib.get("Name", "") for cg in mi.findall("sp:ColumnGroup[@Usage='INCLUDE']", SHOWPLAN_NS) for c in cg.findall("sp:Column", SHOWPLAN_NS)]
        key_cols = ", ".join(eq_cols + ineq_cols)
        inc_clause = f" INCLUDE ({', '.join(inc_cols)})" if inc_cols else ""
        extra_findings.append({
            "level": "info",
            "topic": f"Missing Index (Impacto ~{impact}%)",
            "message": f"O SQL Server 2022 sugeriu criar índice em `{tbl}`: `CREATE NONCLUSTERED INDEX IX_Sugerido ON {tbl} ({key_cols}){inc_clause};`",
        })

    return plan_rows, extra_findings


def analyze_sql_practices(sql: str, plan_rows: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Inspect T-SQL query & real SQL Server Execution Plan for SARGability and OLTP interview tips."""
    findings: list[dict[str, str]] = []
    try:
        cleaned = strip_sql_comments(sql)
    except ValueError:
        cleaned = re.sub(r"--[^\n]*", "", sql)
        cleaned = re.sub(r"/\*[\s\S]*?\*/", "", cleaned)

    where_match = re.search(
        r"\bWHERE\b([\s\S]*?)(?:\bGROUP\s+BY\b|\bORDER\s+BY\b|\bHAVING\b|\bOPTION\b|;|$)",
        cleaned,
        re.IGNORECASE,
    )
    where_clause = where_match.group(1) if where_match else ""

    if where_clause:
        func_on_col = re.search(
            r"\b(YEAR|MONTH|DAY|ISNULL|COALESCE|UPPER|LOWER|LTRIM|RTRIM|SUBSTRING|LEFT|RIGHT|CAST|CONVERT|ABS|DATEDIFF|FORMAT)\s*\(\s*[A-Za-z_][\w.]*\s*[,)]",
            where_clause,
            re.IGNORECASE,
        )
        if func_on_col:
            fn = func_on_col.group(1).upper()
            findings.append({
                "level": "warning",
                "topic": "SARGability",
                "message": (
                    f"Função `{fn}(...)` aplicada sobre coluna no `WHERE` impede Index Seek no SQL Server (consulta não-SARGable). "
                    "Prefira intervalos abertos como `DataPedido >= '2026-01-01' AND DataPedido < '2027-01-01'`."
                ),
            })

        if re.search(r"\bLIKE\s+N?'%", where_clause, re.IGNORECASE):
            findings.append({
                "level": "warning",
                "topic": "SARGability",
                "message": "Uso de `LIKE '%...'` com curinga inicial impede busca ordenada em índice B-Tree (força Index/Clustered Index Scan).",
            })

        if re.search(r"\bNOT\s+IN\s*\(\s*SELECT\b", where_clause, re.IGNORECASE):
            findings.append({
                "level": "warning",
                "topic": "Armadilha de NULL",
                "message": (
                    "`NOT IN (SELECT ...)` retorna 0 linhas se a subquery retornar qualquer `NULL`! "
                    "Em SQL Server, prefira `NOT EXISTS` ou `LEFT JOIN ... WHERE col IS NULL`."
                ),
            })

        if re.search(r"(=|!=|<>)\s*NULL\b", where_clause, re.IGNORECASE):
            findings.append({
                "level": "warning",
                "topic": "Tratamento de NULL",
                "message": "Comparar com `= NULL` ou `<> NULL` resulta em UNKNOWN com `ANSI_NULLS ON`. Use `IS NULL` ou `IS NOT NULL`.",
            })

    if re.search(r"\bSELECT\s+(?:DISTINCT\s+)?(?:TOP\s+(?:\(\s*\d+\s*\)|\d+)\s+)?\*", cleaned, re.IGNORECASE):
        findings.append({
            "level": "info",
            "topic": "Performance / Rede",
            "message": "`SELECT *` pode impedir Covering Index (gerando Key Lookup) e trafegar colunas desnecessárias em ambiente OLTP.",
        })

    if re.search(r"\bNOLOCK\b", cleaned, re.IGNORECASE):
        findings.append({
            "level": "warning",
            "topic": "Locks & Isolamento",
            "message": "`WITH (NOLOCK)` (`READ UNCOMMITTED`) evita bloqueios de leitura, mas permite Dirty Reads e linhas duplicadas/omitidas em page splits. Em OLTP moderno, prefira RCSI.",
        })

    has_seek = any("Seek" in row["sql_server_op"] for row in plan_rows)
    has_scan = any("Scan" in row["sql_server_op"] for row in plan_rows)
    has_lookup = any("Lookup" in row["sql_server_op"] for row in plan_rows)
    has_sort = any(row["sql_server_op"] == "Sort" for row in plan_rows)

    if has_seek and not has_scan:
        findings.append({
            "level": "success",
            "topic": "Plano de Execução (SQL Server 2022)",
            "message": "Ótimo! O otimizador do SQL Server 2022 utilizou busca indexada (`Index Seek`), evitando varredura completa.",
        })
    elif has_scan and where_clause:
        findings.append({
            "level": "info",
            "topic": "Plano de Execução (SQL Server 2022)",
            "message": "O plano contém operação de `Scan`. Confira se o filtro no `WHERE` é SARGable e se existe índice cobrindo a coluna (em tabelas bem pequenas, o otimizador também pode optar por Scan).",
        })

    if has_lookup:
        findings.append({
            "level": "warning",
            "topic": "Key Lookup",
            "message": "Operador `Key Lookup` detectado: o índice não cobriu todas as colunas do `SELECT`. Avalie adicionar colunas em `INCLUDE (...)`.",
        })

    if has_sort:
        findings.append({
            "level": "info",
            "topic": "Plano de Execução",
            "message": "Operador `Sort` detectado. Em grandes volumes, um índice na ordem do `ORDER BY`/`GROUP BY` evita spill para TempDB.",
        })

    return findings


def _quote_ident(name: str) -> str:
    return "[" + name.replace("]", "]]") + "]"


class SqlLabEngine:
    """Manages a real Microsoft SQL Server 2022 database for free T-SQL study and interview labs."""

    READONLY_ALLOWED_START = frozenset({"SELECT", "WITH"})
    READONLY_FORBIDDEN_RE = re.compile(
        r"\b(INSERT|UPDATE|DELETE|MERGE|TRUNCATE|CREATE|ALTER|DROP|EXEC|EXECUTE|GRANT|REVOKE|DENY|BACKUP|RESTORE|DBCC|SHUTDOWN|RECONFIGURE|BULK)\b",
        re.IGNORECASE,
    )
    SCHEMA_CHANGE_RE = re.compile(
        r"\b(CREATE|ALTER|DROP|INSERT|UPDATE|DELETE|MERGE|TRUNCATE|EXEC|EXECUTE|GRANT|REVOKE|DENY)\b",
        re.IGNORECASE,
    )
    DML_RE = re.compile(r"\b(INSERT|UPDATE|DELETE|MERGE|TRUNCATE|EXEC|EXECUTE)\b", re.IGNORECASE)
    PLAN_SKIP_RE = re.compile(
        r"\b(CREATE|ALTER|DROP|USE|EXEC|EXECUTE|BACKUP|RESTORE|DBCC|GRANT|REVOKE|DENY|BEGIN\s+TRAN|COMMIT|ROLLBACK|SET\s+SHOWPLAN|TRUNCATE|#\w+)\b",
        re.IGNORECASE,
    )

    def __init__(self, config: SqlServerConfig | None = None, database: str | None = None, ensure_exists: bool = True) -> None:
        self.config = config or SqlServerConfig.from_env()
        self.database = database or self.config.lab_db
        self._version_cache: str | None = None
        if ensure_exists:
            self.ensure_initialized()

    def _connect(self, database: str | None = None, autocommit: bool = True, timeout: int = 15) -> pytds.Connection:
        return pytds.connect(
            dsn=self.config.host,
            port=self.config.port,
            user=self.config.user,
            password=self.config.password,
            database=database or self.database,
            timeout=timeout,
            login_timeout=10,
            autocommit=autocommit,
        )

    def database_exists(self) -> bool:
        conn = self._connect(database="master", autocommit=True)
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT DB_ID(%s)", (self.database,))
                row = cur.fetchone()
                return bool(row and row[0] is not None)
        finally:
            conn.close()

    def ensure_initialized(self) -> bool:
        """Create and seed the lab database if it does not exist yet. Returns True if newly created."""
        if self.database_exists():
            # Also verify at least one base table exists (in case DB is empty)
            conn = self._connect(database=self.database, autocommit=True)
            try:
                with conn.cursor() as cur:
                    cur.execute("SELECT COUNT(*) FROM sys.tables WHERE is_ms_shipped = 0")
                    cnt = cur.fetchone()[0]
                if cnt > 0:
                    return False
            finally:
                conn.close()
        self.reset()
        return True

    def reset(self) -> None:
        """Drop and recreate the SQL Server 2022 lab database with full schema, indexes, and seed data."""
        qdb = _quote_ident(self.database)
        conn = self._connect(database="master", autocommit=True)
        try:
            with conn.cursor() as cur:
                cur.execute(
                    f"IF DB_ID(%s) IS NOT NULL BEGIN "
                    f"ALTER DATABASE {qdb} SET SINGLE_USER WITH ROLLBACK IMMEDIATE; "
                    f"DROP DATABASE {qdb}; "
                    f"END",
                    (self.database,),
                )
                cur.execute(f"CREATE DATABASE {qdb}")
        finally:
            conn.close()

        conn_lab = self._connect(database=self.database, autocommit=False)
        try:
            with conn_lab.cursor() as cur:
                for batch in SCHEMA_BATCHES:
                    cur.execute(batch)
            conn_lab.commit()
            _seed_data(conn_lab)
        finally:
            conn_lab.close()

    def drop_database(self) -> None:
        """Drop this database completely (used by isolated test cleanup)."""
        qdb = _quote_ident(self.database)
        conn = self._connect(database="master", autocommit=True)
        try:
            with conn.cursor() as cur:
                cur.execute(
                    f"IF DB_ID(%s) IS NOT NULL BEGIN "
                    f"ALTER DATABASE {qdb} SET SINGLE_USER WITH ROLLBACK IMMEDIATE; "
                    f"DROP DATABASE {qdb}; "
                    f"END",
                    (self.database,),
                )
        finally:
            conn.close()

    def get_server_version(self) -> str:
        if self._version_cache:
            return self._version_cache
        conn = self._connect(database=self.database, autocommit=True)
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT CAST(SERVERPROPERTY('ProductVersion') AS NVARCHAR(40)), "
                    "CAST(SERVERPROPERTY('Edition') AS NVARCHAR(128))"
                )
                ver, edition = cur.fetchone()
                self._version_cache = f"SQL Server 2022 ({ver} — {edition})"
                return self._version_cache
        finally:
            conn.close()

    def get_schema_info(self) -> dict[str, Any]:
        conn = self._connect(database=self.database, autocommit=True)
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT
                        s.name AS schema_name,
                        t.name AS table_name,
                        t.object_id,
                        ISNULL(SUM(CASE WHEN p.index_id IN (0, 1) THEN p.rows ELSE 0 END), 0) AS row_count
                    FROM sys.tables t
                    INNER JOIN sys.schemas s ON s.schema_id = t.schema_id
                    LEFT JOIN sys.partitions p ON p.object_id = t.object_id
                    WHERE t.is_ms_shipped = 0
                    GROUP BY s.name, t.name, t.object_id
                    ORDER BY s.name, t.name
                    """
                )
                tbl_rows = cur.fetchall()

                cur.execute(
                    """
                    SELECT
                        c.object_id,
                        c.name AS col_name,
                        ty.name AS type_name,
                        c.max_length,
                        c.precision,
                        c.scale,
                        c.is_nullable,
                        CASE WHEN EXISTS (
                            SELECT 1
                            FROM sys.indexes ix
                            INNER JOIN sys.index_columns ixc
                                ON ixc.object_id = ix.object_id AND ixc.index_id = ix.index_id
                            WHERE ix.object_id = c.object_id
                              AND ix.is_primary_key = 1
                              AND ixc.column_id = c.column_id
                        ) THEN 1 ELSE 0 END AS is_pk
                    FROM sys.columns c
                    INNER JOIN sys.types ty ON ty.user_type_id = c.user_type_id
                    INNER JOIN sys.tables t ON t.object_id = c.object_id AND t.is_ms_shipped = 0
                    ORDER BY c.object_id, c.column_id
                    """
                )
                cols_by_obj: dict[int, list[dict[str, Any]]] = {}
                for obj_id, col_name, type_name, max_len, prec, scale, is_null, is_pk in cur.fetchall():
                    t_upper = str(type_name).upper()
                    if t_upper in ("NVARCHAR", "NCHAR"):
                        size_str = "MAX" if max_len == -1 else str(max_len // 2)
                        fmt_type = f"{t_upper}({size_str})"
                    elif t_upper in ("VARCHAR", "CHAR", "VARBINARY"):
                        size_str = "MAX" if max_len == -1 else str(max_len)
                        fmt_type = f"{t_upper}({size_str})"
                    elif t_upper in ("DECIMAL", "NUMERIC"):
                        fmt_type = f"{t_upper}({prec},{scale})"
                    else:
                        fmt_type = t_upper
                    cols_by_obj.setdefault(obj_id, []).append({
                        "name": col_name,
                        "type": fmt_type,
                        "notnull": not bool(is_null),
                        "pk": bool(is_pk),
                    })

                cur.execute(
                    """
                    SELECT
                        i.object_id,
                        i.name AS index_name,
                        i.type_desc,
                        i.is_unique,
                        i.is_primary_key,
                        c.name AS col_name,
                        ic.is_included_column,
                        ic.key_ordinal
                    FROM sys.indexes i
                    INNER JOIN sys.index_columns ic
                        ON ic.object_id = i.object_id AND ic.index_id = i.index_id
                    INNER JOIN sys.columns c
                        ON c.object_id = ic.object_id AND c.column_id = ic.column_id
                    INNER JOIN sys.tables t
                        ON t.object_id = i.object_id AND t.is_ms_shipped = 0
                    WHERE i.name IS NOT NULL
                    ORDER BY i.object_id, i.index_id, ic.is_included_column, ic.key_ordinal, ic.index_column_id
                    """
                )
                idx_map: dict[tuple[int, str], dict[str, Any]] = {}
                for obj_id, idx_name, type_desc, is_uniq, is_pk, col_name, is_inc, _ in cur.fetchall():
                    key = (obj_id, idx_name)
                    entry = idx_map.setdefault(
                        key,
                        {
                            "name": idx_name,
                            "type": type_desc,
                            "unique": bool(is_uniq),
                            "pk": bool(is_pk),
                            "columns": [],
                            "included": [],
                        },
                    )
                    if is_inc:
                        entry["included"].append(col_name)
                    else:
                        entry["columns"].append(col_name)

                idxs_by_obj: dict[int, list[dict[str, Any]]] = {}
                for (obj_id, _), entry in idx_map.items():
                    idxs_by_obj.setdefault(obj_id, []).append(entry)

                # Additional user objects (Views, Procedures, Functions, Triggers) for complete SQL Server study
                cur.execute(
                    """
                    SELECT s.name + '.' + o.name AS full_name, o.type_desc
                    FROM sys.objects o
                    INNER JOIN sys.schemas s ON s.schema_id = o.schema_id
                    WHERE o.is_ms_shipped = 0
                      AND o.type IN ('V', 'P', 'FN', 'IF', 'TF', 'TR')
                    ORDER BY o.type_desc, s.name, o.name
                    """
                )
                objects = [{"name": r[0], "type": r[1]} for r in cur.fetchall()]

            tables = []
            for schema_name, table_name, obj_id, row_count in tbl_rows:
                display_name = table_name if schema_name == "dbo" else f"{schema_name}.{table_name}"
                tables.append({
                    "name": display_name,
                    "schema": schema_name,
                    "row_count": int(row_count),
                    "columns": cols_by_obj.get(obj_id, []),
                    "indexes": idxs_by_obj.get(obj_id, []),
                })

            return {
                "engine": self.get_server_version(),
                "database": self.database,
                "tables": tables,
                "objects": objects,
            }
        finally:
            conn.close()

    def _collect_showplan(self, conn: pytds.Connection, batch_sql: str) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
        """Collect real ShowPlan XML from SQL Server 2022 for a batch without executing side effects."""
        plan_rows: list[dict[str, Any]] = []
        plan_findings: list[dict[str, str]] = []
        try:
            with conn.cursor() as cur:
                cur.execute("SET SHOWPLAN_XML ON")
            try:
                with conn.cursor() as cur:
                    cur.execute(batch_sql)
                    while True:
                        if cur.description:
                            for r in cur.fetchall():
                                if r and isinstance(r[0], str) and "<ShowPlanXML" in r[0]:
                                    rows_p, finds_p = parse_showplan_xml(r[0])
                                    plan_rows.extend(rows_p)
                                    plan_findings.extend(finds_p)
                        if not cur.nextset():
                            break
            finally:
                with conn.cursor() as cur:
                    cur.execute("SET SHOWPLAN_XML OFF")
        except Exception:
            # ShowPlan XML isn't supported for DDL / #TempTable creation batches; skip gracefully
            try:
                with conn.cursor() as cur:
                    cur.execute("SET SHOWPLAN_XML OFF")
            except Exception:
                pass
        return plan_rows, plan_findings

    @classmethod
    def _validate_readonly_batch(cls, cleaned_batch: str) -> str | None:
        m = re.match(r"^[\s(]*([A-Za-z_]\w*)", cleaned_batch)
        token = m.group(1).upper() if m else ""
        if token not in cls.READONLY_ALLOWED_START or cls.READONLY_FORBIDDEN_RE.search(cleaned_batch):
            return (
                "Na validação de desafio só são permitidas consultas de leitura (`SELECT` ou CTE `WITH`). "
                "Para testar `CREATE`, `INSERT`, `UPDATE`, `DELETE`, `PROCEDURE`, `TRIGGER` ou regras, clique em **Executar Query**."
            )
        return None

    @staticmethod
    def _format_tds_error(exc: Exception) -> str:
        # pytds DatabaseError/OperationalError messages can be tuples or rich objects
        msg = str(exc)
        return msg.strip()

    def execute_query(self, raw_sql: str, max_rows: int = 200, readonly: bool = False) -> dict[str, Any]:
        """Execute one or more native T-SQL batches on real SQL Server 2022.

        Supports:
        - Multiple batches separated by `GO` and multiple statements separated by `;`
        - Line comments `-- ...` and block comments `/* ... */` (including nested `/* /* ... */ */`)
        - Full T-SQL: SELECT, WITH, INSERT, UPDATE, DELETE, MERGE, CREATE/ALTER/DROP (Tables,
          Constraints, Indexes, Views, Procedures, Functions, Triggers, Schemas, Roles),
          DECLARE @var, IF/ELSE, WHILE, TRY/CATCH, #TempTable, BEGIN TRAN/COMMIT/ROLLBACK,
          PRINT, SET STATISTICS IO/TIME ON, and DMVs.
        - Real SQL Server 2022 ShowPlan XML & SARGability analysis.
        """
        if not raw_sql or not raw_sql.strip():
            return {"ok": False, "error": "Informe uma consulta SQL para executar."}

        try:
            batches = split_tsql_batches(raw_sql)
        except ValueError as exc:
            return {"ok": False, "error": f"Erro de sintaxe: {exc}"}

        if not batches:
            return {
                "ok": False,
                "error": "Nenhum comando SQL executável encontrado (apenas comentários ou espaço em branco).",
            }

        if readonly:
            for b in batches:
                err = self._validate_readonly_batch(strip_sql_comments(b))
                if err:
                    return {"ok": False, "error": err}

        conn = self._connect(database=self.database, autocommit=not readonly)
        results: list[dict[str, Any]] = []
        all_compat_notes: list[str] = []
        all_messages: list[str] = []
        schema_changed = False
        total_start = _dt.datetime.now()
        result_idx = 0

        try:
            for batch_no, batch_sql in enumerate(batches, start=1):
                cleaned_batch = strip_sql_comments(batch_sql).strip()
                if not cleaned_batch:
                    continue

                # 1. Optionally fetch real SQL Server 2022 ShowPlan XML before executing
                batch_plan: list[dict[str, Any]] = []
                batch_plan_findings: list[dict[str, str]] = []
                if not self.PLAN_SKIP_RE.search(cleaned_batch):
                    batch_plan, batch_plan_findings = self._collect_showplan(conn, batch_sql)

                # Clear previous TDS messages before executing this batch
                if hasattr(conn, "_conn") and hasattr(conn._conn, "messages"):
                    pass
                prev_msg_count = len(getattr(conn, "messages", []) or [])

                batch_start = _dt.datetime.now()
                cur = conn.cursor()
                try:
                    cur.execute(batch_sql)
                    got_any_result = False

                    while True:
                        if cur.description is not None:
                            got_any_result = True
                            result_idx += 1
                            columns = [desc[0] or f"(sem_nome_{i + 1})" for i, desc in enumerate(cur.description)]
                            fetched = cur.fetchmany(max_rows + 1)
                            truncated = len(fetched) > max_rows
                            rows = [[_serialize_cell(cell) for cell in r] for r in fetched[:max_rows]]
                            elapsed_ms = round((_dt.datetime.now() - batch_start).total_seconds() * 1000, 2)

                            is_first_in_batch = len([r for r in results if r.get("batch") == batch_no]) == 0
                            plan_for_item = batch_plan if is_first_in_batch else []
                            findings_for_item = (
                                analyze_sql_practices(batch_sql, plan_for_item) + batch_plan_findings
                                if is_first_in_batch
                                else []
                            )

                            results.append({
                                "index": result_idx,
                                "batch": batch_no,
                                "sql": batch_sql,
                                "translated_sql": batch_sql,
                                "kind": "query",
                                "columns": columns,
                                "rows": rows,
                                "row_count": len(rows),
                                "rows_affected": 0,
                                "truncated": truncated,
                                "elapsed_ms": elapsed_ms,
                                "message": f"{len(rows)} linha(s) retornada(s).",
                                "compat_notes": [],
                                "execution_plan": plan_for_item,
                                "findings": findings_for_item,
                            })
                        elif cur.rowcount is not None and cur.rowcount >= 0 and self.DML_RE.search(cleaned_batch):
                            got_any_result = True
                            result_idx += 1
                            elapsed_ms = round((_dt.datetime.now() - batch_start).total_seconds() * 1000, 2)
                            affected = int(cur.rowcount)
                            is_first_in_batch = len([r for r in results if r.get("batch") == batch_no]) == 0
                            plan_for_item = batch_plan if is_first_in_batch else []
                            results.append({
                                "index": result_idx,
                                "batch": batch_no,
                                "sql": batch_sql,
                                "translated_sql": batch_sql,
                                "kind": "dml",
                                "columns": [],
                                "rows": [],
                                "row_count": 0,
                                "rows_affected": affected,
                                "truncated": False,
                                "elapsed_ms": elapsed_ms,
                                "message": f"{affected} linha(s) afetada(s).",
                                "compat_notes": [],
                                "execution_plan": plan_for_item,
                                "findings": batch_plan_findings if is_first_in_batch else [],
                            })

                        if not cur.nextset():
                            break

                    # Capture SQL Server PRINT / SET STATISTICS IO / info messages
                    cur_msgs = list(getattr(cur, "messages", []) or [])
                    conn_msgs = list(getattr(conn, "messages", []) or [])[prev_msg_count:]
                    raw_msgs = cur_msgs or conn_msgs
                    batch_text_msgs: list[str] = []
                    for m in raw_msgs:
                        payload = m[1] if isinstance(m, (tuple, list)) and len(m) >= 2 else m
                        if hasattr(payload, "msg") and payload.msg:
                            txt = str(payload.msg)
                        elif isinstance(payload, Exception) and payload.args:
                            txt = str(payload.args[0])
                        else:
                            txt = str(payload)
                        txt = txt.strip()
                        if txt and "Changed database context" not in txt and "Changed language setting" not in txt:
                            batch_text_msgs.append(txt)
                            all_messages.append(txt)

                    if not got_any_result:
                        result_idx += 1
                        elapsed_ms = round((_dt.datetime.now() - batch_start).total_seconds() * 1000, 2)
                        first_kw_m = re.match(r"^[\s(]*([A-Za-z_]\w*)", cleaned_batch)
                        kw = first_kw_m.group(1).upper() if first_kw_m else "T-SQL"
                        if batch_text_msgs:
                            kind = "message"
                            msg = "\n".join(batch_text_msgs)
                        elif kw in ("CREATE", "ALTER", "DROP", "GRANT", "REVOKE", "DENY"):
                            kind = "ddl"
                            msg = f"Comando `{kw}` executado com sucesso no SQL Server 2022."
                        elif kw in ("BEGIN", "COMMIT", "ROLLBACK", "SAVE"):
                            kind = "transaction"
                            msg = f"Controle de transação `{kw}` executado com sucesso."
                        elif kw in ("SET", "USE"):
                            kind = "directive"
                            msg = f"Diretiva `{kw}` aplicada na sessão."
                        else:
                            kind = "other"
                            msg = f"Lote `{kw}` executado com sucesso."

                        results.append({
                            "index": result_idx,
                            "batch": batch_no,
                            "sql": batch_sql,
                            "translated_sql": batch_sql,
                            "kind": kind,
                            "columns": [],
                            "rows": [],
                            "row_count": 0,
                            "rows_affected": 0,
                            "truncated": False,
                            "elapsed_ms": elapsed_ms,
                            "message": msg,
                            "compat_notes": [],
                            "execution_plan": batch_plan,
                            "findings": batch_plan_findings,
                        })
                    elif batch_text_msgs:
                        for tm in batch_text_msgs:
                            all_compat_notes.append(f"SQL Server: `{tm}`")

                    if self.SCHEMA_CHANGE_RE.search(cleaned_batch):
                        schema_changed = True
                finally:
                    cur.close()

            # Check for uncommitted open transaction left at the end of a free-mode script
            if not readonly:
                try:
                    with conn.cursor() as tcur:
                        tcur.execute("SELECT @@TRANCOUNT")
                        trancount = tcur.fetchone()[0]
                        if trancount and trancount > 0:
                            tcur.execute("ROLLBACK TRANSACTION")
                            all_compat_notes.append(
                                "Transação aberta (`BEGIN TRAN`) sem `COMMIT` foi revertida automaticamente ao encerrar o lote "
                                "(adicione `COMMIT;` ao final se quiser persistir as alterações)."
                            )
                except Exception:
                    pass
            else:
                try:
                    conn.rollback()
                except Exception:
                    pass

            total_ms = round((_dt.datetime.now() - total_start).total_seconds() * 1000, 2)
            primary = next((r for r in reversed(results) if r["columns"]), results[-1])
            combined_plan = [p for r in results for p in r["execution_plan"]]
            combined_findings = [f for r in results for f in r["findings"]]

            return {
                "ok": True,
                "statement_count": len(results),
                "schema_changed": schema_changed,
                "results": results,
                "messages": all_messages,
                "columns": primary["columns"],
                "rows": primary["rows"],
                "row_count": primary["row_count"],
                "rows_affected": sum(r["rows_affected"] for r in results),
                "message": primary["message"],
                "truncated": primary["truncated"],
                "elapsed_ms": total_ms,
                "translated_sql": primary["translated_sql"],
                "compat_notes": all_compat_notes,
                "execution_plan": primary["execution_plan"] if len(results) == 1 else combined_plan,
                "findings": primary["findings"] if len(results) == 1 else combined_findings,
            }
        except Exception as exc:
            rolled_back = False
            try:
                if readonly:
                    conn.rollback()
                else:
                    with conn.cursor() as tcur:
                        tcur.execute("IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION")
                        rolled_back = True
            except Exception:
                pass
            prefix = f"Erro SQL Server (lote {batch_no}): " if len(batches) > 1 else "Erro SQL Server: "
            err_msg = self._format_tds_error(exc)
            return {
                "ok": False,
                "error": f"{prefix}{err_msg}",
                "compat_notes": all_compat_notes,
                "messages": all_messages,
                "results": results,
                "statement_count": len(batches),
                "schema_changed": schema_changed,
                "rolled_back": rolled_back,
            }
        finally:
            try:
                conn.close()
            except Exception:
                pass
