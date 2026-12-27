"""18 practical SQL Server lab challenges (6 Aquecimento + 12 Entrevista) with automated grading."""

from __future__ import annotations

import re
from typing import Any

from simulado.db_lab import SqlLabEngine, strip_sql_comments


SQL_CHALLENGES: list[dict[str, Any]] = [
    # ==================== TRILHA 1: AQUECIMENTO / FUNDAMENTOS (6) ====================
    {
        "id": "sql-00a",
        "track": "aquecimento",
        "title": "Aquecimento 1: Primeiro SELECT, WHERE e ORDER BY",
        "category": "Aquecimento: SELECT & WHERE",
        "difficulty": "Aquecimento",
        "description": (
            "Vamos aquecer! Liste `ClienteId`, `Nome` e `Estado` de todos os clientes que moram em **`'SP'`** "
            "e estão **ativos** (`Ativo = 1`), ordenados por `Nome` em ordem alfabética crescente (`ASC`)."
        ),
        "hint": "Use `WHERE Estado = 'SP' AND Ativo = 1` e finalize com `ORDER BY Nome ASC`.",
        "starter_sql": (
            "SELECT ClienteId, Nome, Estado\n"
            "FROM Clientes\n"
            "WHERE -- filtre Estado = 'SP' e Ativo = 1\n"
            "ORDER BY Nome ASC;"
        ),
        "solution_sql": (
            "SELECT ClienteId, Nome, Estado\n"
            "FROM Clientes\n"
            "WHERE Estado = 'SP' AND Ativo = 1\n"
            "ORDER BY Nome ASC"
        ),
        "order_sensitive": True,
        "constraints": {},
        "explanation": "Excelente primeiro passo! Você revisou os 4 pilares de qualquer consulta SQL: `SELECT`, `FROM`, `WHERE` com `AND` e `ORDER BY`.",
    },
    {
        "id": "sql-00b",
        "track": "aquecimento",
        "title": "Aquecimento 2: Filtrando NULL (IS NULL) e TOP 3",
        "category": "Aquecimento: NULL & TOP",
        "difficulty": "Aquecimento",
        "description": (
            "Liste os **3 pedidos mais caros** (`TOP 3`) que **não tiveram desconto** (`Desconto IS NULL`). "
            "Retorne `PedidoId`, `DataPedido` e `ValorTotal`, ordenados por `ValorTotal DESC, PedidoId ASC`."
        ),
        "hint": "Lembre: nunca use `Desconto = NULL`! Escreva `WHERE Desconto IS NULL` e use `SELECT TOP 3 ...`.",
        "starter_sql": (
            "SELECT TOP 3\n"
            "       PedidoId, DataPedido, ValorTotal\n"
            "FROM Pedidos\n"
            "WHERE -- filtre onde Desconto é nulo usando IS NULL\n"
            "ORDER BY ValorTotal DESC, PedidoId ASC;"
        ),
        "solution_sql": (
            "SELECT TOP 3\n"
            "       PedidoId, DataPedido, ValorTotal\n"
            "FROM Pedidos\n"
            "WHERE Desconto IS NULL\n"
            "ORDER BY ValorTotal DESC, PedidoId ASC"
        ),
        "order_sensitive": True,
        "constraints": {"require_regex": r"\bIS\s+NULL\b", "require_msg": "Use `Desconto IS NULL` para encontrar valores nulos."},
        "explanation": "Muito bem! Em SQL, `NULL` sempre se testa com `IS NULL` ou `IS NOT NULL` — e `TOP N` sempre pede `ORDER BY` determinístico.",
    },
    {
        "id": "sql-00c",
        "track": "aquecimento",
        "title": "Aquecimento 3: Primeiras Contas com GROUP BY",
        "category": "Aquecimento: GROUP BY",
        "difficulty": "Aquecimento",
        "description": (
            "Separe a tabela `Pedidos` em grupos por `Status` (`PAGO`, `PENDENTE`, `CANCELADO`) e calcule: "
            "`Status`, `QtdPedidos` (`COUNT(*)`) e `SomaValor` (`SUM(ValorTotal)`). "
            "Ordene por `SomaValor DESC`."
        ),
        "hint": "Adicione `GROUP BY Status` depois do `FROM Pedidos` e ordene por `SomaValor DESC`.",
        "starter_sql": (
            "SELECT Status,\n"
            "       COUNT(*) AS QtdPedidos,\n"
            "       SUM(ValorTotal) AS SomaValor\n"
            "FROM Pedidos\n"
            "-- agrupe por Status e ordene por SomaValor DESC\n"
        ),
        "solution_sql": (
            "SELECT Status,\n"
            "       COUNT(*) AS QtdPedidos,\n"
            "       SUM(ValorTotal) AS SomaValor\n"
            "FROM Pedidos\n"
            "GROUP BY Status\n"
            "ORDER BY SomaValor DESC"
        ),
        "order_sensitive": True,
        "constraints": {"require_regex": r"\bGROUP\s+BY\b", "require_msg": "Use `GROUP BY Status`."},
        "explanation": "Perfeito! `GROUP BY` empilha as linhas por `Status` e aplica `COUNT(*)` e `SUM()` dentro de cada pilha.",
    },
    {
        "id": "sql-00d",
        "track": "aquecimento",
        "title": "Aquecimento 4: Filtrando Grupos com HAVING",
        "category": "Aquecimento: HAVING",
        "difficulty": "Aquecimento",
        "description": (
            "Agrupe a tabela `Clientes` por `Estado` e mostre `Estado` e `QtdClientes` (`COUNT(*)`) "
            "apenas para os estados que têm **2 ou mais clientes** (`>= 2`). Ordene por `QtdClientes DESC, Estado ASC`."
        ),
        "hint": "Como o filtro é sobre `COUNT(*)`, ele precisa ir no `HAVING COUNT(*) >= 2` (nunca no `WHERE`!).",
        "starter_sql": (
            "SELECT Estado,\n"
            "       COUNT(*) AS QtdClientes\n"
            "FROM Clientes\n"
            "GROUP BY Estado\n"
            "-- filtre os grupos com 2 ou mais clientes usando HAVING\n"
            "ORDER BY QtdClientes DESC, Estado ASC;"
        ),
        "solution_sql": (
            "SELECT Estado,\n"
            "       COUNT(*) AS QtdClientes\n"
            "FROM Clientes\n"
            "GROUP BY Estado\n"
            "HAVING COUNT(*) >= 2\n"
            "ORDER BY QtdClientes DESC, Estado ASC"
        ),
        "order_sensitive": True,
        "constraints": {"require_regex": r"\bHAVING\b", "require_msg": "Use `HAVING COUNT(*) >= 2` para filtrar após o `GROUP BY`."},
        "explanation": "Você acabou de fixar a diferença entre `WHERE` (filtra linhas antes) e `HAVING` (filtra grupos depois)!",
    },
    {
        "id": "sql-00e",
        "track": "aquecimento",
        "title": "Aquecimento 5: Primeiro INNER JOIN (Pedidos + Clientes)",
        "category": "Aquecimento: INNER JOIN",
        "difficulty": "Aquecimento",
        "description": (
            "Junte `Pedidos p` com `Clientes c` usando `INNER JOIN` (ligando `c.ClienteId = p.ClienteId`) para listar "
            "`p.PedidoId`, `c.Nome`, `p.DataPedido` e `p.ValorTotal` dos pedidos com `p.Status = 'PENDENTE'`. "
            "Ordene por `p.PedidoId ASC`."
        ),
        "hint": "Escreva `INNER JOIN Clientes c ON c.ClienteId = p.ClienteId` e `WHERE p.Status = 'PENDENTE'`.",
        "starter_sql": (
            "SELECT p.PedidoId, c.Nome, p.DataPedido, p.ValorTotal\n"
            "FROM Pedidos p\n"
            "-- faça INNER JOIN com Clientes c\n"
            "WHERE p.Status = 'PENDENTE'\n"
            "ORDER BY p.PedidoId ASC;"
        ),
        "solution_sql": (
            "SELECT p.PedidoId, c.Nome, p.DataPedido, p.ValorTotal\n"
            "FROM Pedidos p\n"
            "INNER JOIN Clientes c ON c.ClienteId = p.ClienteId\n"
            "WHERE p.Status = 'PENDENTE'\n"
            "ORDER BY p.PedidoId ASC"
        ),
        "order_sensitive": True,
        "constraints": {"require_regex": r"\bJOIN\b", "require_msg": "Use `INNER JOIN` para combinar `Pedidos` e `Clientes`."},
        "explanation": "Show! Com `INNER JOIN`, você conectou a chave estrangeira `Pedidos.ClienteId` à chave primária `Clientes.ClienteId`.",
    },
    {
        "id": "sql-00f",
        "track": "aquecimento",
        "title": "Aquecimento 6: Primeiro LEFT JOIN (Incluindo Quem Tem 0 Pedidos)",
        "category": "Aquecimento: LEFT JOIN",
        "difficulty": "Aquecimento",
        "description": (
            "Agora veja a mágica do `LEFT JOIN`: liste **todos os 10 clientes** (`c.ClienteId`, `c.Nome`) "
            "junto com a quantidade total de pedidos de cada um (`QtdPedidos`), mostrando **`0`** para quem nunca comprou! "
            "Ordene por `c.ClienteId ASC`."
        ),
        "hint": "Use `LEFT JOIN Pedidos p ON p.ClienteId = c.ClienteId` e conte com `COUNT(p.PedidoId)` (não `COUNT(*)`, pois `COUNT(p.PedidoId)` ignora NULL e gera 0!).",
        "starter_sql": (
            "SELECT c.ClienteId,\n"
            "       c.Nome,\n"
            "       COUNT(p.PedidoId) AS QtdPedidos\n"
            "FROM Clientes c\n"
            "-- complete com LEFT JOIN Pedidos p e GROUP BY\n"
            "ORDER BY c.ClienteId ASC;"
        ),
        "solution_sql": (
            "SELECT c.ClienteId,\n"
            "       c.Nome,\n"
            "       COUNT(p.PedidoId) AS QtdPedidos\n"
            "FROM Clientes c\n"
            "LEFT JOIN Pedidos p ON p.ClienteId = c.ClienteId\n"
            "GROUP BY c.ClienteId, c.Nome\n"
            "ORDER BY c.ClienteId ASC"
        ),
        "order_sensitive": True,
        "constraints": {"require_regex": r"\bLEFT\s+(?:OUTER\s+)?JOIN\b", "require_msg": "Use `LEFT JOIN` para manter todos os 10 clientes."},
        "explanation": "Parabéns! Você completou toda a Trilha de Aquecimento — repare nos clientes 6, 8 e 10 com `0` pedidos. Agora você está pronto para a Trilha de Entrevista!",
    },

    # ==================== TRILHA 2: ENTREVISTA / AVANÇADO (12) ====================
    {
        "id": "sql-01",
        "track": "entrevista",
        "title": "1. Anti-Join: Clientes sem Nenhum Pedido",
        "category": "JOINs & NULL",
        "difficulty": "Fácil",
        "description": (
            "Liste `ClienteId` e `Nome` de todos os clientes que **nunca fizeram nenhum pedido**, "
            "ordenados por `ClienteId` crescente. Evite `NOT IN` (armadilha de NULL): use `LEFT JOIN` ou `NOT EXISTS`."
        ),
        "hint": "Faça `LEFT JOIN Pedidos p ON p.ClienteId = c.ClienteId` e filtre `WHERE p.PedidoId IS NULL`.",
        "starter_sql": (
            "SELECT c.ClienteId, c.Nome\n"
            "FROM Clientes c\n"
            "-- complete o LEFT JOIN ou NOT EXISTS\n"
            "ORDER BY c.ClienteId;"
        ),
        "solution_sql": (
            "SELECT c.ClienteId, c.Nome\n"
            "FROM Clientes c\n"
            "LEFT JOIN Pedidos p ON p.ClienteId = c.ClienteId\n"
            "WHERE p.PedidoId IS NULL\n"
            "ORDER BY c.ClienteId"
        ),
        "order_sensitive": True,
        "constraints": {"forbid_regex": r"\bNOT\s+IN\b", "forbid_msg": "Evite `NOT IN`; use `LEFT JOIN ... IS NULL` ou `NOT EXISTS`."},
        "explanation": "Clientes 6, 8 e 10 não possuem pedidos. `LEFT JOIN ... WHERE p.PedidoId IS NULL` e `NOT EXISTS` são imunes a valores `NULL`.",
    },
    {
        "id": "sql-02",
        "title": "2. Tratamento de Nulos com ISNULL / COALESCE",
        "category": "NULL Handling",
        "difficulty": "Fácil",
        "description": (
            "Liste `ClienteId`, `Nome`, `EmailTratado` (substituindo `NULL` por `'sem-email@nao-informado'`) e "
            "`SegmentoTratado` (substituindo `NULL` por `'Nao Classificado'`) de todos os clientes **ativos** (`Ativo = 1`), "
            "ordenados por `ClienteId`."
        ),
        "hint": "Use `ISNULL(Email, 'sem-email@nao-informado')` ou `COALESCE(Segmento, 'Nao Classificado')`.",
        "starter_sql": (
            "SELECT ClienteId,\n"
            "       Nome,\n"
            "       ISNULL(Email, 'sem-email@nao-informado') AS EmailTratado,\n"
            "       -- trate Segmento aqui\n"
            "FROM Clientes\n"
            "WHERE Ativo = 1\n"
            "ORDER BY ClienteId;"
        ),
        "solution_sql": (
            "SELECT ClienteId,\n"
            "       Nome,\n"
            "       ISNULL(Email, 'sem-email@nao-informado') AS EmailTratado,\n"
            "       COALESCE(Segmento, 'Nao Classificado') AS SegmentoTratado\n"
            "FROM Clientes\n"
            "WHERE Ativo = 1\n"
            "ORDER BY ClienteId"
        ),
        "order_sensitive": True,
        "constraints": {"require_regex": r"\b(ISNULL|COALESCE)\b", "require_msg": "Use `ISNULL` ou `COALESCE` para tratar os valores nulos."},
        "explanation": "No SQL Server, `ISNULL` (T-SQL) e `COALESCE` (ANSI) evitam que valores `NULL` quebrem concatenações, relatórios e integrações JSON.",
    },
    {
        "id": "sql-03",
        "title": "3. Agregação: Faturamento Líquido por Cliente (HAVING)",
        "category": "Agregações",
        "difficulty": "Fácil",
        "description": (
            "Calcule para cada cliente com pedidos de `Status = 'PAGO'`: `ClienteId`, `Nome`, `QtdPedidos` e "
            "`TotalLiquido` = `SUM(p.ValorTotal - ISNULL(p.Desconto, 0))`. "
            "Retorne apenas clientes com `TotalLiquido > 7000`, ordenados por `TotalLiquido` decrescente."
        ),
        "hint": "Cuidado! `ValorTotal - Desconto` vira `NULL` quando `Desconto` é `NULL`. Envolva `Desconto` com `ISNULL(p.Desconto, 0)` e filtre no `HAVING`.",
        "starter_sql": (
            "SELECT c.ClienteId, c.Nome,\n"
            "       COUNT(p.PedidoId) AS QtdPedidos,\n"
            "       SUM(p.ValorTotal - ISNULL(p.Desconto, 0)) AS TotalLiquido\n"
            "FROM Clientes c\n"
            "INNER JOIN Pedidos p ON p.ClienteId = c.ClienteId\n"
            "-- filtre Status = 'PAGO', agrupe e aplique HAVING\n"
        ),
        "solution_sql": (
            "SELECT c.ClienteId, c.Nome,\n"
            "       COUNT(p.PedidoId) AS QtdPedidos,\n"
            "       SUM(p.ValorTotal - ISNULL(p.Desconto, 0)) AS TotalLiquido\n"
            "FROM Clientes c\n"
            "INNER JOIN Pedidos p ON p.ClienteId = c.ClienteId\n"
            "WHERE p.Status = 'PAGO'\n"
            "GROUP BY c.ClienteId, c.Nome\n"
            "HAVING SUM(p.ValorTotal - ISNULL(p.Desconto, 0)) > 7000\n"
            "ORDER BY TotalLiquido DESC"
        ),
        "order_sensitive": True,
        "constraints": {"require_regex": r"\bHAVING\b", "require_msg": "Use `HAVING` para filtrar o resultado agregado."},
        "explanation": "A aritmética com `NULL` (`3200 - NULL`) retorna `NULL`! Tratar `Desconto` com `ISNULL(..., 0)` evita perder vendas inteiras na soma.",
    },
    {
        "id": "sql-04",
        "title": "4. LEFT JOIN Correto: Filtro no ON vs WHERE",
        "category": "JOINs",
        "difficulty": "Médio",
        "description": (
            "Liste **todos** os clientes ativos (`Ativo = 1`) com `ClienteId`, `Nome` e a quantidade de pedidos `PAGO` em 2026 (`QtdPagos2026`, retornando `0` para quem não tem). "
            "Ordene por `ClienteId` crescente."
        ),
        "hint": "Coloque `p.Status = 'PAGO'` e o intervalo de 2026 na cláusula `ON` do `LEFT JOIN`, e conte `COUNT(p.PedidoId)` (não `COUNT(*)`, que contaria 1 para clientes sem pedido!).",
        "starter_sql": (
            "SELECT c.ClienteId, c.Nome,\n"
            "       COUNT(p.PedidoId) AS QtdPagos2026\n"
            "FROM Clientes c\n"
            "LEFT JOIN Pedidos p\n"
            "  ON p.ClienteId = c.ClienteId\n"
            " -- adicione filtros do pedido no ON!\n"
            "WHERE c.Ativo = 1\n"
            "GROUP BY c.ClienteId, c.Nome\n"
            "ORDER BY c.ClienteId;"
        ),
        "solution_sql": (
            "SELECT c.ClienteId, c.Nome,\n"
            "       COUNT(p.PedidoId) AS QtdPagos2026\n"
            "FROM Clientes c\n"
            "LEFT JOIN Pedidos p\n"
            "  ON p.ClienteId = c.ClienteId\n"
            " AND p.Status = 'PAGO'\n"
            " AND p.DataPedido >= '2026-01-01'\n"
            " AND p.DataPedido < '2027-01-01'\n"
            "WHERE c.Ativo = 1\n"
            "GROUP BY c.ClienteId, c.Nome\n"
            "ORDER BY c.ClienteId"
        ),
        "order_sensitive": True,
        "constraints": {"require_regex": r"\bLEFT\s+(?:OUTER\s+)?JOIN\b", "require_msg": "Use `LEFT JOIN` preservando clientes sem pedidos em 2026."},
        "explanation": "Duas pegadinhas de entrevista juntas: 1) filtros da tabela à direita no `ON`; 2) `COUNT(p.PedidoId)` em vez de `COUNT(*)` para gerar `0` quando não há correspondência.",
    },
    {
        "id": "sql-05",
        "title": "5. Window Function + CTE: Último Pedido de Cada Cliente",
        "category": "CTEs & Window Functions",
        "difficulty": "Médio",
        "description": (
            "Usando CTE (`WITH`) e `ROW_NUMBER() OVER (PARTITION BY ...)`, retorne apenas o **pedido mais recente** "
            "(maior `DataPedido`, desempate por maior `PedidoId`) de cada cliente que possui pedidos. "
            "Colunas: `ClienteId`, `PedidoId`, `DataPedido`, `ValorTotal`. Ordene por `ClienteId`."
        ),
        "hint": "Crie uma CTE calculando `ROW_NUMBER() OVER (PARTITION BY ClienteId ORDER BY DataPedido DESC, PedidoId DESC) AS rn` e filtre `WHERE rn = 1` fora.",
        "starter_sql": (
            "WITH Ranked AS (\n"
            "    SELECT ClienteId, PedidoId, DataPedido, ValorTotal,\n"
            "           ROW_NUMBER() OVER (PARTITION BY ClienteId ORDER BY DataPedido DESC, PedidoId DESC) AS rn\n"
            "    FROM Pedidos\n"
            ")\n"
            "-- selecione onde rn = 1\n"
        ),
        "solution_sql": (
            "WITH Ranked AS (\n"
            "    SELECT ClienteId, PedidoId, DataPedido, ValorTotal,\n"
            "           ROW_NUMBER() OVER (PARTITION BY ClienteId ORDER BY DataPedido DESC, PedidoId DESC) AS rn\n"
            "    FROM Pedidos\n"
            ")\n"
            "SELECT ClienteId, PedidoId, DataPedido, ValorTotal\n"
            "FROM Ranked\n"
            "WHERE rn = 1\n"
            "ORDER BY ClienteId"
        ),
        "order_sensitive": True,
        "constraints": {
            "require_regex": r"\bWITH\b[\s\S]*\bROW_NUMBER\s*\(\s*\)\s*OVER\b",
            "require_msg": "Use uma CTE (`WITH`) combinada com `ROW_NUMBER() OVER (...)`.",
        },
        "explanation": "O padrão Top-1 por grupo com `CTE + ROW_NUMBER()` é possivelmente a questão prática nº 1 em entrevistas de SQL Server.",
    },
    {
        "id": "sql-06",
        "title": "6. Ranking por Canal de Venda (DENSE_RANK)",
        "category": "Window Functions",
        "difficulty": "Médio",
        "description": (
            "Para os pedidos com `Status = 'PAGO'`, liste os **2 maiores pedidos** (por `ValorTotal DESC`, desempate `PedidoId ASC`) "
            "de cada `Canal` (`API`, `ERP`, `WEB`). Retorne `Canal`, `PedidoId`, `ValorTotal` e `Posicao` (1 ou 2), "
            "ordenados por `Canal ASC, Posicao ASC`."
        ),
        "hint": "Use `ROW_NUMBER() OVER (PARTITION BY Canal ORDER BY ValorTotal DESC, PedidoId ASC) AS Posicao` em uma CTE e filtre `WHERE Posicao <= 2`.",
        "starter_sql": (
            "WITH TopCanal AS (\n"
            "    SELECT Canal, PedidoId, ValorTotal,\n"
            "           ROW_NUMBER() OVER (PARTITION BY Canal ORDER BY ValorTotal DESC, PedidoId ASC) AS Posicao\n"
            "    FROM Pedidos\n"
            "    WHERE Status = 'PAGO'\n"
            ")\n"
            "SELECT Canal, PedidoId, ValorTotal, Posicao\n"
            "FROM TopCanal\n"
            "-- finalize o filtro e ordenação\n"
        ),
        "solution_sql": (
            "WITH TopCanal AS (\n"
            "    SELECT Canal, PedidoId, ValorTotal,\n"
            "           ROW_NUMBER() OVER (PARTITION BY Canal ORDER BY ValorTotal DESC, PedidoId ASC) AS Posicao\n"
            "    FROM Pedidos\n"
            "    WHERE Status = 'PAGO'\n"
            ")\n"
            "SELECT Canal, PedidoId, ValorTotal, Posicao\n"
            "FROM TopCanal\n"
            "WHERE Posicao <= 2\n"
            "ORDER BY Canal ASC, Posicao ASC"
        ),
        "order_sensitive": True,
        "constraints": {"require_regex": r"\bOVER\s*\([\s\S]*\bPARTITION\s+BY\b", "require_msg": "Use função de janela com `PARTITION BY Canal`."},
        "explanation": "Top-N por categoria resolve rankings, líderes de venda e últimas integrações sem precisar de `CROSS APPLY` complexo.",
    },
    {
        "id": "sql-07",
        "title": "7. Acumulado (Running Total) com SUM() OVER",
        "category": "Window Functions",
        "difficulty": "Médio",
        "description": (
            "Para o cliente `ClienteId = 1`, liste seus pedidos `PAGO` em ordem cronológica com: "
            "`PedidoId`, `DataPedido`, `ValorTotal` e `TotalAcumulado` (soma acumulada do `ValorTotal` até aquele pedido). "
            "Ordene por `DataPedido ASC, PedidoId ASC`."
        ),
        "hint": "Use `SUM(ValorTotal) OVER (ORDER BY DataPedido ASC, PedidoId ASC ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)`.",
        "starter_sql": (
            "SELECT PedidoId, DataPedido, ValorTotal,\n"
            "       SUM(ValorTotal) OVER (\n"
            "           ORDER BY DataPedido ASC, PedidoId ASC\n"
            "           ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW\n"
            "       ) AS TotalAcumulado\n"
            "FROM Pedidos\n"
            "-- filtre ClienteId = 1 e Status = 'PAGO'\n"
        ),
        "solution_sql": (
            "SELECT PedidoId, DataPedido, ValorTotal,\n"
            "       SUM(ValorTotal) OVER (\n"
            "           ORDER BY DataPedido ASC, PedidoId ASC\n"
            "           ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW\n"
            "       ) AS TotalAcumulado\n"
            "FROM Pedidos\n"
            "WHERE ClienteId = 1 AND Status = 'PAGO'\n"
            "ORDER BY DataPedido ASC, PedidoId ASC"
        ),
        "order_sensitive": True,
        "constraints": {"require_regex": r"\bSUM\s*\([\s\S]*\)\s*OVER\b", "require_msg": "Use `SUM(...) OVER (...)` para o acumulado."},
        "explanation": "Dica de ouro para SQL Server: especificar `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` em vez do padrão implícito `RANGE` evita Window Spool em TempDB e acelera muito a consulta!",
    },
    {
        "id": "sql-08",
        "title": "8. SARGability: Reescrever YEAR(DataPedido) para Index Seek",
        "category": "Performance & SARGability",
        "difficulty": "Médio",
        "description": (
            "A query lenta abaixo usa `YEAR(DataPedido) = 2026` e impede o uso do índice `IX_Pedidos_DataPedido_Status`:\n"
            "`SELECT PedidoId, DataPedido, ValorTotal FROM Pedidos WHERE YEAR(DataPedido) = 2026 AND Status = 'PAGO' ORDER BY DataPedido, PedidoId`.\n"
            "Reescreva-a de forma **SARGable** para que o plano de execução faça **Index Seek** (sem função sobre `DataPedido`)!"
        ),
        "hint": "Troque `YEAR(DataPedido) = 2026` por `DataPedido >= '2026-01-01' AND DataPedido < '2027-01-01'`.",
        "starter_sql": (
            "-- Reescreva para eliminar YEAR(DataPedido) e obter Index Seek!\n"
            "SELECT PedidoId, DataPedido, ValorTotal\n"
            "FROM Pedidos\n"
            "WHERE YEAR(DataPedido) = 2026\n"
            "  AND Status = 'PAGO'\n"
            "ORDER BY DataPedido, PedidoId;"
        ),
        "solution_sql": (
            "SELECT PedidoId, DataPedido, ValorTotal\n"
            "FROM Pedidos\n"
            "WHERE DataPedido >= '2026-01-01'\n"
            "  AND DataPedido < '2027-01-01'\n"
            "  AND Status = 'PAGO'\n"
            "ORDER BY DataPedido, PedidoId"
        ),
        "order_sensitive": True,
        "constraints": {
            "require_index_seek": True,
            "forbid_regex": r"\b(YEAR|SUBSTR|SUBSTRING|LEFT|STRFTIME)\s*\(",
            "forbid_msg": "Não aplique funções (`YEAR`, `LEFT`, `SUBSTR`, `STRFTIME`) na coluna `DataPedido` no `WHERE`!",
        },
        "explanation": "Observe no Plano de Execução: com `YEAR(DataPedido)` ocorre `Scan`; com o intervalo semi-aberto `>= '2026-01-01' AND < '2027-01-01'` ocorre `Covering Index Seek` em `IX_Pedidos_DataPedido_Status`!",
    },
    {
        "id": "sql-09",
        "title": "9. Subquery: Produtos Acima do Preço Médio da Sua Categoria",
        "category": "Subqueries / CTEs",
        "difficulty": "Médio",
        "description": (
            "Liste `ProdutoId`, `Nome`, `Categoria` e `PrecoUnitario` dos produtos cujo `PrecoUnitario` seja "
            "**estritamente maior** que a média de `PrecoUnitario` da própria `Categoria`. Ordene por `ProdutoId`."
        ),
        "hint": "Você pode usar uma subquery correlacionada no `WHERE` OU uma CTE com `AVG(PrecoUnitario) OVER (PARTITION BY Categoria)`.",
        "starter_sql": (
            "SELECT p.ProdutoId, p.Nome, p.Categoria, p.PrecoUnitario\n"
            "FROM Produtos p\n"
            "WHERE p.PrecoUnitario > (\n"
            "    -- calcule a média da mesma categoria\n"
            ")\n"
            "ORDER BY p.ProdutoId;"
        ),
        "solution_sql": (
            "SELECT p.ProdutoId, p.Nome, p.Categoria, p.PrecoUnitario\n"
            "FROM Produtos p\n"
            "WHERE p.PrecoUnitario > (\n"
            "    SELECT AVG(p2.PrecoUnitario)\n"
            "    FROM Produtos p2\n"
            "    WHERE p2.Categoria = p.Categoria\n"
            ")\n"
            "ORDER BY p.ProdutoId"
        ),
        "order_sensitive": True,
        "constraints": {},
        "explanation": "Tanto a subquery correlacionada quanto `AVG() OVER (PARTITION BY Categoria)` retornam os produtos acima da média da sua categoria — na entrevista, compare a performance das duas abordagens em tabelas grandes!",
    },
    {
        "id": "sql-10",
        "title": "10. Pagamentos com Retentativa (HAVING COUNT > 1)",
        "category": "SQL + API Troubleshooting",
        "difficulty": "Fácil",
        "description": (
            "Identifique pedidos que tiveram **mais de uma tentativa de pagamento** registrada na tabela `Pagamentos`. "
            "Retorne `PedidoId`, `QtdTentativas` e `StatusFinal` (o `MAX(StatusPagamento)` ou use `SUM(CASE WHEN StatusPagamento = 'APROVADO' THEN 1 ELSE 0 END)` como `QtdAprovados`). "
            "Para simplificar a correção automática, retorne exatamente: `PedidoId`, `QtdTentativas`, `QtdAprovados`, ordenado por `PedidoId`."
        ),
        "hint": "Agrupe `Pagamentos` por `PedidoId`, use `COUNT(*)` e `SUM(CASE WHEN StatusPagamento = 'APROVADO' THEN 1 ELSE 0 END)`, filtrando `HAVING COUNT(*) > 1`.",
        "starter_sql": (
            "SELECT PedidoId,\n"
            "       COUNT(*) AS QtdTentativas,\n"
            "       SUM(CASE WHEN StatusPagamento = 'APROVADO' THEN 1 ELSE 0 END) AS QtdAprovados\n"
            "FROM Pagamentos\n"
            "-- agrupe e filtre mais de 1 tentativa\n"
        ),
        "solution_sql": (
            "SELECT PedidoId,\n"
            "       COUNT(*) AS QtdTentativas,\n"
            "       SUM(CASE WHEN StatusPagamento = 'APROVADO' THEN 1 ELSE 0 END) AS QtdAprovados\n"
            "FROM Pagamentos\n"
            "GROUP BY PedidoId\n"
            "HAVING COUNT(*) > 1\n"
            "ORDER BY PedidoId"
        ),
        "order_sensitive": True,
        "constraints": {"require_regex": r"\bHAVING\b", "require_msg": "Use `HAVING COUNT(*) > 1`."},
        "explanation": "Agregação condicional (`SUM(CASE WHEN ...)`) é muito útil para reconciliação de pagamentos e detecção de cobranças duplicadas ou retries.",
    },
    {
        "id": "sql-11",
        "title": "11. T-SQL TOP + CTE: Top 3 Produtos Mais Vendidos em Receita",
        "category": "CTEs & Agregações",
        "difficulty": "Médio",
        "description": (
            "Considerando apenas pedidos com `Status = 'PAGO'`, calcule a receita por produto (`SUM(i.Quantidade * i.PrecoAplicado)`) "
            "e retorne os **TOP 3** produtos com maior `ReceitaTotal`. "
            "Colunas: `ProdutoId`, `Nome`, `ReceitaTotal`."
        ),
        "hint": "Faça JOIN entre `ItensPedido`, `Pedidos` (`Status = 'PAGO'`) e `Produtos`, agrupe, ordene por `ReceitaTotal DESC` e use `TOP 3` (ou `LIMIT 3`).",
        "starter_sql": (
            "SELECT TOP 3\n"
            "       pr.ProdutoId,\n"
            "       pr.Nome,\n"
            "       SUM(i.Quantidade * i.PrecoAplicado) AS ReceitaTotal\n"
            "FROM ItensPedido i\n"
            "-- faça os JOINs com Pedidos e Produtos\n"
        ),
        "solution_sql": (
            "SELECT TOP 3\n"
            "       pr.ProdutoId,\n"
            "       pr.Nome,\n"
            "       SUM(i.Quantidade * i.PrecoAplicado) AS ReceitaTotal\n"
            "FROM ItensPedido i\n"
            "INNER JOIN Pedidos p ON p.PedidoId = i.PedidoId\n"
            "INNER JOIN Produtos pr ON pr.ProdutoId = i.ProdutoId\n"
            "WHERE p.Status = 'PAGO'\n"
            "GROUP BY pr.ProdutoId, pr.Nome\n"
            "ORDER BY ReceitaTotal DESC, pr.ProdutoId ASC"
        ),
        "order_sensitive": True,
        "constraints": {},
        "explanation": "Note que o emulador aceita `SELECT TOP 3` nativamente em T-SQL! Sempre defina critério de desempate no `ORDER BY` ao usar `TOP`.",
    },
    {
        "id": "sql-12",
        "title": "12. Troubleshooting de API no SQL: Taxa de Erro e Latência por Endpoint",
        "category": "SQL + Observabilidade API",
        "difficulty": "Difícil",
        "description": (
            "Analise a tabela `LogsIntegracao` e retorne por `Endpoint`: "
            "`Endpoint`, `TotalChamadas`, `QtdErros` (`StatusCode >= 400`), `TempoMedioMs` (`ROUND(AVG(TempoMs), 1)`). "
            "Ordene por `QtdErros DESC, Endpoint ASC`."
        ),
        "hint": "Use `COUNT(*)` para `TotalChamadas`, `SUM(CASE WHEN StatusCode >= 400 THEN 1 ELSE 0 END)` para `QtdErros` e `ROUND(AVG(TempoMs), 1)`.",
        "starter_sql": (
            "SELECT Endpoint,\n"
            "       COUNT(*) AS TotalChamadas,\n"
            "       SUM(CASE WHEN StatusCode >= 400 THEN 1 ELSE 0 END) AS QtdErros,\n"
            "       ROUND(AVG(TempoMs), 1) AS TempoMedioMs\n"
            "FROM LogsIntegracao\n"
            "-- agrupe e ordene\n"
        ),
        "solution_sql": (
            "SELECT Endpoint,\n"
            "       COUNT(*) AS TotalChamadas,\n"
            "       SUM(CASE WHEN StatusCode >= 400 THEN 1 ELSE 0 END) AS QtdErros,\n"
            "       ROUND(AVG(TempoMs), 1) AS TempoMedioMs\n"
            "FROM LogsIntegracao\n"
            "GROUP BY Endpoint\n"
            "ORDER BY QtdErros DESC, Endpoint ASC"
        ),
        "order_sensitive": True,
        "constraints": {},
        "explanation": "Na vida real de quem integra APIs e SQL Server, consultas de observabilidade sobre logs de integração ajudam a localizar rapidamente gargalos (como `/api/v1/pagamentos` com timeouts `503`).",
    },
]


def get_challenge(challenge_id: str) -> dict[str, Any] | None:
    for c in SQL_CHALLENGES:
        if c["id"] == challenge_id:
            return c
    return None


def _normalize_cell(val: Any) -> Any:
    if isinstance(val, float):
        return round(val, 2)
    return val


def _normalize_rows(rows: list[list[Any]]) -> list[tuple[Any, ...]]:
    return [tuple(_normalize_cell(v) for v in row) for row in rows]


def check_challenge(engine: SqlLabEngine, challenge_id: str, user_sql: str) -> dict[str, Any]:
    challenge = get_challenge(challenge_id)
    if not challenge:
        return {"ok": False, "passed": False, "error": f"Desafio `{challenge_id}` não encontrado."}

    user_res = engine.execute_query(user_sql, readonly=True)
    if not user_res.get("ok"):
        return {
            "ok": True,
            "passed": False,
            "feedback": user_res.get("error", "Erro na consulta."),
            "execution": user_res,
        }

    expected_res = engine.execute_query(challenge["solution_sql"], readonly=True)
    if not expected_res.get("ok"):
        return {
            "ok": True,
            "passed": False,
            "feedback": (
                "Não foi possível validar o gabarito porque uma tabela padrão do laboratório foi alterada ou removida "
                "durante os testes livres. Clique em **Resetar DB** para restaurar o banco original e valide novamente."
            ),
            "execution": user_res,
        }

    # 1. Check constraints (SARGability / SQL idioms)
    constraints = challenge.get("constraints") or {}
    cleaned_sql = strip_sql_comments(user_sql)

    forbid_rx = constraints.get("forbid_regex")
    if forbid_rx and re.search(forbid_rx, cleaned_sql, re.IGNORECASE):
        return {
            "ok": True,
            "passed": False,
            "feedback": constraints.get("forbid_msg", "A consulta usa um padrão desencorajado para este desafio."),
            "execution": user_res,
            "expected_row_count": expected_res["row_count"],
        }

    require_rx = constraints.get("require_regex")
    if require_rx and not re.search(require_rx, cleaned_sql, re.IGNORECASE):
        return {
            "ok": True,
            "passed": False,
            "feedback": constraints.get("require_msg", "A consulta precisa utilizar o recurso pedido no enunciado."),
            "execution": user_res,
            "expected_row_count": expected_res["row_count"],
        }

    if constraints.get("require_index_seek"):
        plan_ops = [p["sql_server_op"] for p in user_res.get("execution_plan", [])]
        if not any("Seek" in op for op in plan_ops):
            return {
                "ok": True,
                "passed": False,
                "feedback": (
                    "O resultado pode até estar certo, mas o Plano de Execução NÃO fez Index Seek! "
                    "Remova funções sobre `DataPedido` e use intervalo `DataPedido >= '2026-01-01' AND DataPedido < '2027-01-01'`."
                ),
                "execution": user_res,
                "expected_row_count": expected_res["row_count"],
            }

    # 2. Compare result sets
    user_rows = _normalize_rows(user_res["rows"])
    expected_rows = _normalize_rows(expected_res["rows"])

    if len(user_res["columns"]) != len(expected_res["columns"]):
        return {
            "ok": True,
            "passed": False,
            "feedback": (
                f"Número de colunas divergente: sua query retornou {len(user_res['columns'])} coluna(s) "
                f"({', '.join(user_res['columns'])}), mas o esperado são {len(expected_res['columns'])} "
                f"({', '.join(expected_res['columns'])})."
            ),
            "execution": user_res,
            "expected_columns": expected_res["columns"],
            "expected_row_count": expected_res["row_count"],
        }

    order_sensitive = bool(challenge.get("order_sensitive", True))
    matches = user_rows == expected_rows if order_sensitive else sorted(user_rows) == sorted(expected_rows)

    if not matches:
        return {
            "ok": True,
            "passed": False,
            "feedback": (
                f"Resultado divergente! Sua consulta retornou {len(user_rows)} linha(s), "
                f"esperado: {len(expected_rows)} linha(s). Confira filtros, tratamento de NULL e ordenação (`ORDER BY`)."
            ),
            "execution": user_res,
            "expected_preview": expected_res["rows"][:5],
            "expected_columns": expected_res["columns"],
            "expected_row_count": expected_res["row_count"],
        }

    return {
        "ok": True,
        "passed": True,
        "feedback": "Parabéns! Consulta aprovada com resultado e boas práticas validados!",
        "explanation": challenge["explanation"],
        "execution": user_res,
    }
