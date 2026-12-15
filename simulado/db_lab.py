"""SQL Server Emulator backed by real SQLite 3.

Provides:
- Realistic transactional schema (ERP/E-commerce) with indexes & NULL edge cases
- T-SQL compatibility layer (ISNULL, TOP, GETDATE, YEAR/MONTH/DAY, LEN, CHARINDEX,
  LEFT, RIGHT, IIF, DATEDIFF, CONCAT, WITH (NOLOCK) hint detection)
- EXPLAIN QUERY PLAN analyzer mapped to SQL Server execution plan concepts
- SARGability & OLTP anti-pattern static analyzer
"""

from __future__ import annotations

import datetime as _dt
import os
import re
import sqlite3
from pathlib import Path
from typing import Any


SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE Clientes (
    ClienteId INTEGER PRIMARY KEY,
    Nome TEXT NOT NULL,
    Email TEXT,
    Segmento TEXT,
    Estado TEXT NOT NULL,
    Ativo INTEGER NOT NULL DEFAULT 1,
    DataCadastro TEXT NOT NULL
);

CREATE TABLE Produtos (
    ProdutoId INTEGER PRIMARY KEY,
    SKU TEXT NOT NULL UNIQUE,
    Nome TEXT NOT NULL,
    Categoria TEXT NOT NULL,
    PrecoUnitario REAL NOT NULL,
    CustoUnitario REAL,
    Estoque INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE Pedidos (
    PedidoId INTEGER PRIMARY KEY,
    ClienteId INTEGER NOT NULL,
    DataPedido TEXT NOT NULL,
    Status TEXT NOT NULL,
    ValorTotal REAL NOT NULL,
    Desconto REAL,
    Canal TEXT NOT NULL,
    FOREIGN KEY (ClienteId) REFERENCES Clientes(ClienteId)
);

CREATE TABLE ItensPedido (
    ItemId INTEGER PRIMARY KEY,
    PedidoId INTEGER NOT NULL,
    ProdutoId INTEGER NOT NULL,
    Quantidade INTEGER NOT NULL,
    PrecoAplicado REAL NOT NULL,
    FOREIGN KEY (PedidoId) REFERENCES Pedidos(PedidoId),
    FOREIGN KEY (ProdutoId) REFERENCES Produtos(ProdutoId)
);

CREATE TABLE Pagamentos (
    PagamentoId INTEGER PRIMARY KEY,
    PedidoId INTEGER NOT NULL,
    Metodo TEXT NOT NULL,
    StatusPagamento TEXT NOT NULL,
    ValorPago REAL,
    DataPagamento TEXT,
    IdempotencyKey TEXT UNIQUE,
    FOREIGN KEY (PedidoId) REFERENCES Pedidos(PedidoId)
);

CREATE TABLE LogsIntegracao (
    LogId INTEGER PRIMARY KEY,
    Endpoint TEXT NOT NULL,
    MetodoHttp TEXT NOT NULL,
    StatusCode INTEGER NOT NULL,
    TempoMs INTEGER NOT NULL,
    Tentativa INTEGER NOT NULL DEFAULT 1,
    CriadoEm TEXT NOT NULL,
    ErroDetalhe TEXT
);

-- Nonclustered indexes mirroring SQL Server OLTP design
CREATE INDEX IX_Pedidos_DataPedido_Status
    ON Pedidos (DataPedido, Status, ValorTotal);

CREATE INDEX IX_Pedidos_ClienteId_DataPedido
    ON Pedidos (ClienteId, DataPedido);

CREATE INDEX IX_ItensPedido_PedidoId
    ON ItensPedido (PedidoId, ProdutoId, Quantidade, PrecoAplicado);

CREATE INDEX IX_Pagamentos_PedidoId_Status
    ON Pagamentos (PedidoId, StatusPagamento);

CREATE INDEX IX_Clientes_Estado_Ativo
    ON Clientes (Estado, Ativo);

CREATE INDEX IX_LogsIntegracao_CriadoEm_Status
    ON LogsIntegracao (CriadoEm, StatusCode);
"""


def _seed_data(conn: sqlite3.Connection) -> None:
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
    conn.executemany(
        "INSERT INTO Clientes (ClienteId, Nome, Email, Segmento, Estado, Ativo, DataCadastro) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        clientes,
    )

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
    conn.executemany(
        "INSERT INTO Produtos (ProdutoId, SKU, Nome, Categoria, PrecoUnitario, CustoUnitario, Estoque) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        produtos,
    )

    pedidos = [
        # 2025 orders
        (101, 1, "2025-11-10", "PAGO", 3700.00, 200.00, "API"),
        (102, 2, "2025-11-25", "PAGO", 1200.00, None, "WEB"),
        (103, 3, "2025-12-05", "CANCELADO", 2500.00, 0.00, "API"),
        (104, 1, "2025-12-18", "PAGO", 4150.00, 150.00, "API"),
        # 2026 orders (target year for SARGability and analytics challenges)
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
    # Note: Clientes 6, 8, 10 have NO pedidos (great for LEFT JOIN / anti-join!)
    conn.executemany(
        "INSERT INTO Pedidos (PedidoId, ClienteId, DataPedido, Status, ValorTotal, Desconto, Canal) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        pedidos,
    )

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
    conn.executemany(
        "INSERT INTO ItensPedido (ItemId, PedidoId, ProdutoId, Quantidade, PrecoAplicado) "
        "VALUES (?, ?, ?, ?, ?)",
        itens,
    )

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
    conn.executemany(
        "INSERT INTO Pagamentos (PagamentoId, PedidoId, Metodo, StatusPagamento, ValorPago, DataPagamento, IdempotencyKey) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        pagamentos,
    )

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
    conn.executemany(
        "INSERT INTO LogsIntegracao (LogId, Endpoint, MetodoHttp, StatusCode, TempoMs, Tentativa, CriadoEm, ErroDetalhe) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        logs,
    )
    conn.commit()


def _register_tsql_functions(conn: sqlite3.Connection) -> None:
    """Register T-SQL scalar functions in SQLite for authentic SQL Server practice."""

    def tsql_isnull(val: Any, replacement: Any) -> Any:
        return replacement if val is None else val

    def tsql_year(val: Any) -> int | None:
        if val is None:
            return None
        s = str(val).strip()
        return int(s[:4]) if len(s) >= 4 and s[:4].isdigit() else None

    def tsql_month(val: Any) -> int | None:
        if val is None:
            return None
        s = str(val).strip()
        return int(s[5:7]) if len(s) >= 7 and s[5:7].isdigit() else None

    def tsql_day(val: Any) -> int | None:
        if val is None:
            return None
        s = str(val).strip()
        return int(s[8:10]) if len(s) >= 10 and s[8:10].isdigit() else None

    def tsql_len(val: Any) -> int | None:
        if val is None:
            return None
        return len(str(val).rstrip(" "))

    def tsql_left(val: Any, n: int) -> str | None:
        if val is None or n is None:
            return None
        return str(val)[: max(0, int(n))]

    def tsql_right(val: Any, n: int) -> str | None:
        if val is None or n is None:
            return None
        n_int = max(0, int(n))
        return "" if n_int == 0 else str(val)[-n_int:]

    def tsql_charindex(sub: Any, s: Any) -> int | None:
        if sub is None or s is None:
            return None
        pos = str(s).lower().find(str(sub).lower())
        return pos + 1 if pos >= 0 else 0

    def tsql_getdate() -> str:
        return _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def tsql_datediff(part: str, start: Any, end: Any) -> int | None:
        if part is None or start is None or end is None:
            return None
        d1 = _dt.date.fromisoformat(str(start)[:10])
        d2 = _dt.date.fromisoformat(str(end)[:10])
        p = part.lower().strip()
        if p in ("day", "dd", "d"):
            return (d2 - d1).days
        if p in ("month", "mm", "m"):
            return (d2.year - d1.year) * 12 + (d2.month - d1.month)
        if p in ("year", "yy", "yyyy"):
            return d2.year - d1.year
        return None

    def tsql_concat(*args: Any) -> str:
        return "".join("" if a is None else str(a) for a in args)

    conn.create_function("ISNULL", 2, tsql_isnull)
    conn.create_function("YEAR", 1, tsql_year)
    conn.create_function("MONTH", 1, tsql_month)
    conn.create_function("DAY", 1, tsql_day)
    conn.create_function("LEN", 1, tsql_len)
    conn.create_function("LEFT", 2, tsql_left)
    conn.create_function("RIGHT", 2, tsql_right)
    conn.create_function("CHARINDEX", 2, tsql_charindex)
    conn.create_function("GETDATE", 0, tsql_getdate)
    conn.create_function("SYSDATETIME", 0, tsql_getdate)
    conn.create_function("DATEDIFF", 3, tsql_datediff)
    conn.create_function("CONCAT", -1, tsql_concat)


def translate_tsql(sql: str) -> tuple[str, list[str]]:
    """Translate common T-SQL syntax idioms to SQLite-executable SQL.

    Returns (translated_sql, compatibility_notes).
    """
    notes: list[str] = []
    out = sql.strip().rstrip(";").strip()

    # 1. Strip dbo. schema prefix
    if re.search(r"\bdbo\.", out, re.IGNORECASE):
        out = re.sub(r"\bdbo\.", "", out, flags=re.IGNORECASE)
        notes.append("Prefixo de schema `dbo.` removido automaticamente para execução no emulador.")

    # 2. Detect and strip WITH (NOLOCK) / (NOLOCK) table hints
    nolock_pat = re.compile(r"\bWITH\s*\(\s*NOLOCK\s*\)|\(\s*NOLOCK\s*\)", re.IGNORECASE)
    if nolock_pat.search(out):
        out = nolock_pat.sub("", out)
        notes.append(
            "Hint `WITH (NOLOCK)` detectado: emulado sem lock no SQLite. "
            "Na entrevista, lembre-se dos riscos em SQL Server: Dirty Reads, linhas duplicadas ou omitidas em page splits."
        )

    # 3. Translate T-SQL ISNULL(a, b) -> IFNULL(a, b) because ISNULL is a reserved postfix keyword in SQLite
    if re.search(r"\bISNULL\s*\(", out, re.IGNORECASE):
        out = re.sub(r"\bISNULL\s*\(", "IFNULL(", out, flags=re.IGNORECASE)
        notes.append("Função T-SQL `ISNULL(a, b)` mapeada para `IFNULL(a, b)` no motor SQLite.")

    # 4. Translate DATEDIFF(day, a, b) unquoted datepart identifier -> DATEDIFF('day', a, b)
    out = re.sub(
        r"\bDATEDIFF\s*\(\s*(day|dd|d|month|mm|m|year|yy|yyyy)\s*,",
        r"DATEDIFF('\1',",
        out,
        flags=re.IGNORECASE,
    )

    # 5. Translate SELECT [DISTINCT] TOP N ... (at outer query or simple subqueries) -> LIMIT N
    # Only apply if LIMIT is not already present at the end of the same query.
    top_pat = re.compile(
        r"^(\s*(?:WITH\b[\s\S]*?\)\s*)?SELECT\s+(?:DISTINCT\s+)?)TOP\s+(?:\(\s*(\d+)\s*\)|(\d+))\s+",
        re.IGNORECASE,
    )
    m = top_pat.match(out)
    if m:
        limit_val = m.group(2) or m.group(3)
        out = m.group(1) + out[m.end():]
        if not re.search(r"\bLIMIT\s+\d+\s*$", out, re.IGNORECASE):
            out = f"{out} LIMIT {limit_val}"
        notes.append(f"Cláusula T-SQL `TOP {limit_val}` traduzida para `LIMIT {limit_val}`.")

    return out, notes


def analyze_sql_practices(sql: str, plan_rows: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Inspect SQL query & EXPLAIN QUERY PLAN for SARGability and SQL Server interview tips."""
    findings: list[dict[str, str]] = []
    # Strip line/block comments for static checks
    cleaned = re.sub(r"--[^\n]*", "", sql)
    cleaned = re.sub(r"/\*[\s\S]*?\*/", "", cleaned)

    # Extract WHERE portion (rough but effective for training hints)
    where_match = re.search(r"\bWHERE\b([\s\S]*?)(?:\bGROUP\s+BY\b|\bORDER\s+BY\b|\bHAVING\b|\bLIMIT\b|$)", cleaned, re.IGNORECASE)
    where_clause = where_match.group(1) if where_match else ""

    if where_clause:
        # 1. Function wrapping a column in WHERE -> Non-SARGable
        func_on_col = re.search(
            r"\b(YEAR|MONTH|DAY|ISNULL|COALESCE|UPPER|LOWER|LTRIM|RTRIM|SUBSTRING|LEFT|RIGHT|CAST|CONVERT|ABS)\s*\(\s*[A-Za-z_][\w.]*\s*[,)]",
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

        # 2. Leading wildcard LIKE '%...'
        if re.search(r"\bLIKE\s+'%", where_clause, re.IGNORECASE):
            findings.append({
                "level": "warning",
                "topic": "SARGability",
                "message": "Uso de `LIKE '%...'` com curinga inicial impede busca ordenada em índice B-Tree (força Index/Table Scan).",
            })

        # 3. NOT IN with subquery (NULL trap)
        if re.search(r"\bNOT\s+IN\s*\(\s*SELECT\b", where_clause, re.IGNORECASE):
            findings.append({
                "level": "warning",
                "topic": "Armadilha de NULL",
                "message": (
                    "`NOT IN (SELECT ...)` retorna 0 linhas se a subquery retornar qualquer `NULL`! "
                    "Em entrevistas de SQL Server, prefira `NOT EXISTS` ou `LEFT JOIN ... WHERE col IS NULL`."
                ),
            })

        # 4. = NULL or != NULL
        if re.search(r"(=|!=|<>)\s*NULL\b", where_clause, re.IGNORECASE):
            findings.append({
                "level": "warning",
                "topic": "Tratamento de NULL",
                "message": "Comparar com `= NULL` ou `<> NULL` resulta em UNKNOWN em SQL (ANSI_NULLS ON). Use `IS NULL` ou `IS NOT NULL`.",
            })

    # 5. SELECT *
    if re.search(r"\bSELECT\s+(?:TOP\s+\d+\s+)?\*", cleaned, re.IGNORECASE):
        findings.append({
            "level": "info",
            "topic": "Performance / Rede",
            "message": "`SELECT *` pode impedir Covering Index (gerando Key Lookup) e trafegar colunas desnecessárias em ambiente OLTP.",
        })

    # 6. WITH (NOLOCK)
    if re.search(r"\bNOLOCK\b", cleaned, re.IGNORECASE):
        findings.append({
            "level": "warning",
            "topic": "Locks & Isolamento",
            "message": "`NOLOCK` (READ UNCOMMITTED) evita bloqueios de leitura, mas permite Dirty Reads e inconsistências. Em OLTP moderno, prefira RCSI (Read Committed Snapshot Isolation).",
        })

    # 7. Interpret Execution Plan rows
    has_search = any(row["sql_server_op"] in ("Index Seek", "Covering Index Seek") for row in plan_rows)
    has_scan = any(row["sql_server_op"] in ("Table / Clustered Index Scan", "Index Scan") for row in plan_rows)
    has_sort = any(row["sql_server_op"] == "Sort (TempDB)" for row in plan_rows)

    if has_search and not has_scan:
        findings.append({
            "level": "success",
            "topic": "Plano de Execução",
            "message": "Ótimo! O plano utiliza busca indexada (`Index Seek`), evitando varredura completa da tabela.",
        })
    elif has_scan and where_clause:
        findings.append({
            "level": "info",
            "topic": "Plano de Execução",
            "message": "O plano contém operação de `Scan`. Verifique se há índice adequado para o filtro no `WHERE` ou se a expressão é SARGable.",
        })

    if has_sort:
        findings.append({
            "level": "info",
            "topic": "Plano de Execução",
            "message": "Operador `Sort` (Temp B-Tree) detectado para ordenação/agrupamento. Em grandes volumes, um índice na ordem do `ORDER BY`/`GROUP BY` evita spill para TempDB.",
        })

    return findings


def _map_plan_detail(detail: str) -> dict[str, Any]:
    """Map SQLite EXPLAIN QUERY PLAN detail to SQL Server Execution Plan terminology."""
    upper = detail.upper()
    if "USING COVERING INDEX" in upper and "SEARCH" in upper:
        op = "Covering Index Seek"
        cost_hint = "Ótimo (Seek sem Key Lookup)"
        severity = "good"
    elif "USING INDEX" in upper and "SEARCH" in upper:
        op = "Index Seek"
        cost_hint = "Bom (Seek + possível Key Lookup)"
        severity = "good"
    elif "USING INTEGER PRIMARY KEY" in upper and "SEARCH" in upper:
        op = "Clustered Index Seek"
        cost_hint = "Ótimo (busca direta na PK)"
        severity = "good"
    elif "USING COVERING INDEX" in upper and "SCAN" in upper:
        op = "Index Scan"
        cost_hint = "Atenção (varredura de índice)"
        severity = "warn"
    elif "SCAN" in upper:
        op = "Table / Clustered Index Scan"
        cost_hint = "Caro em tabelas grandes (Scan completo)"
        severity = "warn"
    elif "USE TEMP B-TREE" in upper:
        op = "Sort (TempDB)"
        cost_hint = "Ordenação/agrupamento em memória/TempDB"
        severity = "info"
    elif "MATERIALIZE" in upper or "CO-ROUTINE" in upper:
        op = "CTE / Spool"
        cost_hint = "Materialização ou pipeline de CTE/Subquery"
        severity = "info"
    elif "COMPOUND" in upper:
        op = "Concatenation / Merge"
        cost_hint = "Combinação de conjuntos (UNION/EXCEPT)"
        severity = "info"
    else:
        op = "Operator"
        cost_hint = "Etapa do plano"
        severity = "info"

    return {
        "sqlite_detail": detail,
        "sql_server_op": op,
        "cost_hint": cost_hint,
        "severity": severity,
    }


class SqlLabEngine:
    """Manages the real SQLite database used as a SQL Server training emulator."""

    FORBIDDEN_PREFIXES = ("DROP ", "ATTACH ", "DETACH ", "PRAGMA ", "VACUUM ")

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.db_path.exists():
            self.reset()

    def _connect(self, readonly: bool = False) -> sqlite3.Connection:
        if readonly:
            uri = f"file:{self.db_path}?mode=ro"
            conn = sqlite3.connect(uri, uri=True, timeout=5.0)
        else:
            conn = sqlite3.connect(self.db_path, timeout=5.0)
        conn.row_factory = sqlite3.Row
        _register_tsql_functions(conn)
        return conn

    def reset(self) -> None:
        if self.db_path.exists():
            os.remove(self.db_path)
        conn = self._connect(readonly=False)
        try:
            conn.executescript(SCHEMA_SQL)
            _seed_data(conn)
        finally:
            conn.close()

    def get_schema_info(self) -> dict[str, Any]:
        conn = self._connect(readonly=True)
        try:
            tables = []
            tbl_rows = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            ).fetchall()
            for r in tbl_rows:
                tname = r["name"]
                cols = [
                    {
                        "name": c["name"],
                        "type": c["type"],
                        "notnull": bool(c["notnull"]),
                        "pk": bool(c["pk"]),
                    }
                    for c in conn.execute(f"PRAGMA table_info({tname})").fetchall()
                ]
                cnt = conn.execute(f"SELECT COUNT(*) AS c FROM {tname}").fetchone()["c"]
                idxs = []
                for idx in conn.execute(f"PRAGMA index_list({tname})").fetchall():
                    idx_name = idx["name"]
                    idx_cols = [ic["name"] for ic in conn.execute(f"PRAGMA index_info({idx_name})").fetchall()]
                    idxs.append({"name": idx_name, "unique": bool(idx["unique"]), "columns": idx_cols})
                tables.append({"name": tname, "row_count": cnt, "columns": cols, "indexes": idxs})
            return {"engine": f"SQLite {sqlite3.sqlite_version} (Modo Emulador SQL Server)", "tables": tables}
        finally:
            conn.close()

    def execute_query(self, raw_sql: str, max_rows: int = 200) -> dict[str, Any]:
        """Execute a read-only SELECT / WITH query and return rows, execution plan, and tips."""
        sql_stripped = raw_sql.strip()
        if not sql_stripped:
            return {"ok": False, "error": "Informe uma consulta SQL para executar."}

        # Guard against multiple statements
        no_trailing = sql_stripped.rstrip(";").strip()
        if ";" in no_trailing:
            return {"ok": False, "error": "Execute uma consulta por vez (múltiplos comandos separados por `;` não são permitidos no laboratório)."}

        upper_start = no_trailing.lstrip("(\n\t ").upper()
        # Strip leading single-line comments when checking command type
        first_real_lines = [ln.strip() for ln in no_trailing.splitlines() if ln.strip() and not ln.strip().startswith("--")]
        first_token = first_real_lines[0].upper() if first_real_lines else upper_start

        if not (first_token.startswith("SELECT") or first_token.startswith("WITH")):
            return {
                "ok": False,
                "error": "O laboratório SQL executa consultas de leitura (`SELECT` ou CTE `WITH`). Para testar criação de recursos, use o Laboratório de API.",
            }

        translated, compat_notes = translate_tsql(no_trailing)

        conn = self._connect(readonly=True)
        try:
            start = _dt.datetime.now()
            plan_raw = conn.execute(f"EXPLAIN QUERY PLAN {translated}").fetchall()
            plan_rows = [_map_plan_detail(r["detail"]) for r in plan_raw]

            cur = conn.execute(translated)
            columns = [desc[0] for desc in (cur.description or [])]
            fetched = cur.fetchmany(max_rows + 1)
            truncated = len(fetched) > max_rows
            rows = [list(r) for r in fetched[:max_rows]]
            elapsed_ms = round((_dt.datetime.now() - start).total_seconds() * 1000, 2)

            findings = analyze_sql_practices(no_trailing, plan_rows)
            return {
                "ok": True,
                "columns": columns,
                "rows": rows,
                "row_count": len(rows),
                "truncated": truncated,
                "elapsed_ms": elapsed_ms,
                "translated_sql": translated,
                "compat_notes": compat_notes,
                "execution_plan": plan_rows,
                "findings": findings,
            }
        except sqlite3.Error as exc:
            return {
                "ok": False,
                "error": f"Erro SQL: {exc}",
                "translated_sql": translated,
                "compat_notes": compat_notes,
            }
        finally:
            conn.close()
