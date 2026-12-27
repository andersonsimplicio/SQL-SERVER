"""15 progressive SQL Server challenges WITHOUT starter code or hints (SELECT básico ao avançado).

Each challenge ships with a collapsible conceptual reference (`concept`) for learning & testing,
while keeping `solution_sql` strictly server-side for automated grading.
"""

from __future__ import annotations

import re
from typing import Any

from simulado.content_sql_challenges import _normalize_rows
from simulado.db_lab import SqlLabEngine, strip_sql_comments


ARENA_CONCEPTS_LIBRARY: list[dict[str, Any]] = [
    {
        "id": "select-where",
        "label": "SELECT, WHERE & TOP",
        "title": "Esqueleto da Consulta: SELECT, FROM, WHERE, ORDER BY e TOP",
        "summary": "Filtra linhas brutas antes de ordenar e limitar. No SQL Server, `TOP N` sempre deve vir acompanhado de `ORDER BY` para garantir resultado determinístico.",
        "syntax": (
            "SELECT TOP 5 ColunaA, ColunaB\n"
            "FROM Tabela\n"
            "WHERE ColunaA = 'Valor'\n"
            "  AND (ColunaB IN ('X', 'Y') OR ColunaC >= 100)\n"
            "ORDER BY ColunaA ASC;"
        ),
        "checklist": [
            "Lembre da precedência: `AND` sempre executa antes do `OR` — use parênteses!",
            "`IN (...)` substitui vários `OR` com melhor legibilidade e otimização.",
            "`LIKE 'Prefixo%'` busca por início de texto; `<>` testa diferença.",
        ],
        "watch_out": "Esquecer parênteses ao misturar `AND` e `OR` gera falsos positivos silenciosos sem erro de sintaxe.",
    },
    {
        "id": "null-rules",
        "label": "NULL, ISNULL & NULLIF",
        "title": "Tratamento de NULL: IS NULL, ISNULL / COALESCE e NULLIF",
        "summary": "`NULL` representa valor desconhecido (não é `0` nem string vazia). Qualquer comparação com `=`/`<>` resulta em `UNKNOWN` e qualquer conta matemática com `NULL` vira `NULL`.",
        "syntax": (
            "SELECT ColA,\n"
            "       ISNULL(ColNula, 0) AS Tratada,\n"
            "       Valor / NULLIF(Divisor, 0) AS RazaoSegura\n"
            "FROM Tabela\n"
            "WHERE ColOpcional IS NOT NULL;"
        ),
        "checklist": [
            "Teste ausência com `IS NULL` ou `IS NOT NULL` (nunca `= NULL`).",
            "Envolva colunas anuláveis com `ISNULL(col, 0)` ou `COALESCE(col, 0)` antes de somar/subtrair.",
            "Use `NULLIF(divisor, 0)` para converter `0` em `NULL` e evitar erro de divisão por zero.",
        ],
        "watch_out": "`ISNULL(a, b)` herda o tipo/tamanho do 1º argumento; `COALESCE` segue precedência ANSI mas vira `CASE WHEN`.",
    },
    {
        "id": "groupby-having",
        "label": "GROUP BY & HAVING",
        "title": "Agregação: GROUP BY, Funções de Agregação e HAVING",
        "summary": "`WHERE` filtra linhas individuais antes de agrupar; `GROUP BY` empilha linhas por chave; `HAVING` filtra as pilhas prontas usando totais ou contagens.",
        "syntax": (
            "SELECT Categoria,\n"
            "       COUNT(*) AS Qtd,\n"
            "       SUM(Valor) AS Total,\n"
            "       SUM(CASE WHEN Flag = 1 THEN 1 ELSE 0 END) AS QtdCondicional\n"
            "FROM Tabela\n"
            "WHERE Ativo = 1\n"
            "GROUP BY Categoria\n"
            "HAVING SUM(Valor) > 500\n"
            "ORDER BY Total DESC;"
        ),
        "checklist": [
            "Toda coluna no `SELECT` fora de função de agregação precisa estar no `GROUP BY`.",
            "`COUNT(*)` conta linhas físicas; `COUNT(col)`, `SUM`, `AVG` ignoram `NULL`.",
            "Use `SUM(CASE WHEN ... THEN 1 ELSE 0 END)` para contagens condicionais no mesmo agrupamento.",
        ],
        "watch_out": "Tentar usar `COUNT(*)` ou `SUM(...)` dentro do `WHERE` causa erro: o `WHERE` executa antes do `GROUP BY`.",
    },
    {
        "id": "joins-antijoin",
        "label": "JOINs & Anti-Join",
        "title": "Combinando Tabelas: INNER JOIN, LEFT JOIN e Anti-Join Seguro",
        "summary": "`INNER JOIN` retorna só a interseção; `LEFT JOIN` preserva toda a tabela da esquerda preenchendo ausências da direita com `NULL`; Anti-Join encontra registros sem correspondência.",
        "syntax": (
            "-- LEFT JOIN preservando esquerda com filtro da direita no ON\n"
            "SELECT a.Id, COUNT(b.Id) AS Qtd\n"
            "FROM TabelaA a\n"
            "LEFT JOIN TabelaB b ON b.AId = a.Id AND b.Tipo = 'X'\n"
            "GROUP BY a.Id;\n\n"
            "-- Anti-Join seguro contra NULL\n"
            "SELECT a.Id FROM TabelaA a\n"
            "WHERE NOT EXISTS (SELECT 1 FROM TabelaB b WHERE b.AId = a.Id);"
        ),
        "checklist": [
            "Em `LEFT JOIN`, filtros sobre colunas da tabela direita vão no `ON` (não no `WHERE`!).",
            "Para contar itens da direita no `LEFT JOIN`, use `COUNT(b.Id)` em vez de `COUNT(*)`.",
            "Para ausência de registros, use `NOT EXISTS` ou `LEFT JOIN ... WHERE b.Id IS NULL`.",
        ],
        "watch_out": "`NOT IN (SELECT ...)` retorna 0 linhas se a subquery contiver um único `NULL`!",
    },
    {
        "id": "cte-window",
        "label": "CTE & Window Functions",
        "title": "CTEs (`WITH`) e Funções de Janela (`OVER`)",
        "summary": "Funções de janela calculam rankings e acumulados sem colapsar linhas. Como executam no passo do `SELECT`, envolva em uma CTE para filtrar resultados como `rn = 1`.",
        "syntax": (
            "WITH Ranqueado AS (\n"
            "    SELECT GrupoId, ItemId, Valor,\n"
            "           ROW_NUMBER() OVER (PARTITION BY GrupoId ORDER BY Valor DESC) AS rn,\n"
            "           SUM(Valor) OVER (\n"
            "               ORDER BY Data ASC, ItemId ASC\n"
            "               ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW\n"
            "           ) AS Acumulado\n"
            "    FROM Tabela\n"
            ")\n"
            "SELECT * FROM Ranqueado WHERE rn = 1;"
        ),
        "checklist": [
            "`ROW_NUMBER()` = 1,2,3 (único); `RANK()` = 1,1,3 (pula); `DENSE_RANK()` = 1,1,2 (contínuo).",
            "Em *Running Totals*, declare `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` para evitar `Window Spool` em disco.",
            "CTEs não materializam: se reutilizar um bloco pesado várias vezes, prefira `#TempTable` no SQL Server.",
        ],
        "watch_out": "Filtrar `ROW_NUMBER()` direto no `WHERE` sem CTE/subquery falha por causa da ordem lógica de execução.",
    },
    {
        "id": "sargability",
        "label": "SARGability & Índices",
        "title": "SARGability: Mantendo o Índice Vivo (`Index Seek`)",
        "summary": "Uma cláusula é SARGable quando mantém a coluna indexada isolada de um lado da comparação, permitindo busca direta na B-Tree (`Index Seek`) em vez de varredura completa (`Scan`).",
        "syntax": (
            "-- ✅ SARGable (Index Seek)\n"
            "SELECT Id, DataRef, Valor\n"
            "FROM Tabela\n"
            "WHERE DataRef >= '2026-01-01' AND DataRef < '2027-01-01'\n"
            "  AND Status = 'ATIVO';"
        ),
        "checklist": [
            "Nunca envolva a coluna do `WHERE` com `YEAR()`, `MONTH()`, `ISNULL()`, `LEFT()` ou `CAST()`.",
            "Prefira intervalos semiabertos (`>= início AND < próximo_início`) para datas.",
            "Evite `LIKE '%termo'` com curinga no início e evite `SELECT *` quando existe Covering Index.",
        ],
        "watch_out": "No SQL Server, até `VARCHAR` comparado com parâmetro `NVARCHAR` dispara `CONVERT_IMPLICIT` e invalida o `Index Seek`.",
    },
]


SQL_ARENA_CHALLENGES: list[dict[str, Any]] = [
    # ==================== NÍVEL 1: BÁSICO (5) ====================
    {
        "id": "arena-01",
        "track": "basico",
        "title": "01. SELECT, WHERE e ORDER BY",
        "category": "Básico: SELECT & Filtro",
        "difficulty": "Básico",
        "description": (
            "Liste `ProdutoId`, `Nome`, `Categoria` e `PrecoUnitario` de todos os produtos da categoria **`'Software'`** "
            "cujo `PrecoUnitario` seja **maior ou igual a 1000**, ordenados por `PrecoUnitario DESC`."
        ),
        "concept": {
            "title": "Fundamentos de Leitura: SELECT, FROM, WHERE e ORDER BY",
            "summary": (
                "Toda consulta de leitura escolhe as colunas (`SELECT`), aponta a tabela (`FROM`), "
                "aplica filtros sobre cada linha bruta (`WHERE`) e define a ordenação final (`ORDER BY`)."
            ),
            "syntax": (
                "SELECT Coluna1, Coluna2\n"
                "FROM NomeTabela\n"
                "WHERE ColunaTexto = 'Valor'\n"
                "  AND ColunaNumerica >= 100\n"
                "ORDER BY ColunaNumerica DESC;"
            ),
            "checklist": [
                "Strings em SQL usam aspas simples (`'texto'`), nunca aspas duplas.",
                "Combine múltiplos filtros obrigatórios usando `AND`.",
                "Use `DESC` para ordem decrescente e `ASC` para crescente.",
            ],
            "watch_out": "Evite `SELECT *` — selecione exatamente as colunas pedidas e na mesma ordem.",
        },
        "solution_sql": (
            "SELECT ProdutoId, Nome, Categoria, PrecoUnitario\n"
            "FROM Produtos\n"
            "WHERE Categoria = 'Software' AND PrecoUnitario >= 1000\n"
            "ORDER BY PrecoUnitario DESC"
        ),
        "order_sensitive": True,
        "constraints": {},
        "explanation": "Ótimo começo! Você estruturou do zero uma consulta limpa com seleção explícita de colunas, filtro composto e ordenação.",
    },
    {
        "id": "arena-02",
        "track": "basico",
        "title": "02. TOP N, IN e Precedência (AND / OR)",
        "category": "Básico: TOP & Lógica Booleana",
        "difficulty": "Básico",
        "description": (
            "Liste os **`TOP 4`** clientes **ativos** (`Ativo = 1`) que moram em **`'SP'`** ou **`'RJ'`**. "
            "Retorne `ClienteId`, `Nome`, `Estado` e `DataCadastro`, ordenados do cadastro mais antigo para o mais recente (`DataCadastro ASC`)."
        ),
        "concept": {
            "title": "TOP N, Operador IN e Precedência AND vs. OR",
            "summary": (
                "No SQL Server, `TOP N` limita quantas linhas são retornadas após o `ORDER BY`. "
                "Ao misturar `AND` e `OR`, lembre que `AND` sempre tem precedência sobre `OR` — use parênteses ou `IN (...)`."
            ),
            "syntax": (
                "SELECT TOP 3 ColId, ColNome, ColUF\n"
                "FROM Tabela\n"
                "WHERE Ativo = 1\n"
                "  AND ColUF IN ('A', 'B')\n"
                "ORDER BY ColData ASC;"
            ),
            "checklist": [
                "No T-SQL, `TOP N` vem logo após `SELECT`.",
                "Se usar `OR` junto com `AND`, isole o `OR` entre parênteses: `Ativo = 1 AND (UF = 'A' OR UF = 'B')`.",
                "`IN ('A', 'B')` é mais limpo e otimizado pelo motor.",
            ],
            "watch_out": "`WHERE Ativo = 1 AND Estado = 'SP' OR Estado = 'RJ'` sem parênteses traria também clientes inativos do RJ!",
        },
        "solution_sql": (
            "SELECT TOP 4 ClienteId, Nome, Estado, DataCadastro\n"
            "FROM Clientes\n"
            "WHERE Ativo = 1 AND Estado IN ('SP', 'RJ')\n"
            "ORDER BY DataCadastro ASC"
        ),
        "order_sensitive": True,
        "constraints": {},
        "explanation": "Perfeito! Parênteses explícitos (ou `IN`) protegem sua consulta contra a armadilha de precedência `AND` vs. `OR`.",
    },
    {
        "id": "arena-03",
        "track": "basico",
        "title": "03. Busca de Texto (LIKE) e Diferença (<>)",
        "category": "Básico: LIKE & Operadores",
        "difficulty": "Básico",
        "description": (
            "Liste `ProdutoId`, `SKU`, `Nome` e `Estoque` de todos os produtos cujo `SKU` **comece com `'SKU-S'`** "
            "e cuja `Categoria` seja **diferente de `'Servicos'`**, ordenados por `ProdutoId ASC`."
        ),
        "concept": {
            "title": "Operador LIKE (Radar de Texto) e Diferença (<>)",
            "summary": (
                "`LIKE` permite filtrar padrões de texto usando `%` (zero ou mais caracteres) e `_` (exatamente 1 caractere). "
                "O operador padrão SQL para diferença é `<>`."
            ),
            "syntax": (
                "SELECT ColId, Codigo, Descricao\n"
                "FROM Tabela\n"
                "WHERE Codigo LIKE 'ABC%'\n"
                "  AND Tipo <> 'Ignorar'\n"
                "ORDER BY ColId ASC;"
            ),
            "checklist": [
                "`'Prefixo%'` busca texto que começa com `Prefixo` (e ainda pode usar índice B-Tree!).",
                "Use `<>` (ou `!=`) para excluir um valor específico.",
                "Confira a grafia exata das categorias no Schema lateral.",
            ],
            "watch_out": "Colocar `%` no início (`LIKE '%texto'`) impede `Index Seek` e força varredura completa da tabela.",
        },
        "solution_sql": (
            "SELECT ProdutoId, SKU, Nome, Estoque\n"
            "FROM Produtos\n"
            "WHERE SKU LIKE 'SKU-S%' AND Categoria <> 'Servicos'\n"
            "ORDER BY ProdutoId ASC"
        ),
        "order_sensitive": True,
        "constraints": {"require_regex": r"\bLIKE\b", "require_msg": "Use o operador `LIKE` para filtrar o prefixo do `SKU`."},
        "explanation": "Muito bem! `LIKE 'SKU-S%'` com curinga no final preserva a ordenação alfabética e é SARGable.",
    },
    {
        "id": "arena-04",
        "track": "basico",
        "title": "04. Filtrando Valores Desconhecidos (IS NULL)",
        "category": "Básico: NULL",
        "difficulty": "Básico",
        "description": (
            "Encontre todos os produtos cujo `CustoUnitario` **não está preenchido (`NULL`)**. "
            "Retorne `ProdutoId`, `Nome` e `PrecoUnitario`, ordenados por `PrecoUnitario DESC`."
        ),
        "concept": {
            "title": "O Fantasma do NULL: Regra do IS NULL",
            "summary": (
                "`NULL` não é zero nem espaço vazio — significa **valor desconhecido**. "
                "Comparar com `= NULL` ou `<> NULL` sempre resulta em `UNKNOWN` e devolve 0 linhas silenciosamente."
            ),
            "syntax": (
                "SELECT ColId, ColNome\n"
                "FROM Tabela\n"
                "WHERE ColOpcional IS NULL\n"
                "ORDER BY ColId ASC;"
            ),
            "checklist": [
                "Para encontrar valores ausentes, use sempre `IS NULL`.",
                "Para exigir valores preenchidos, use `IS NOT NULL`.",
                "Observe os valores `NULL` destacados em amarelo na tabela de resultados.",
            ],
            "watch_out": "`WHERE CustoUnitario = NULL` não gera erro de sintaxe, mas age como um buraco negro e retorna 0 linhas!",
        },
        "solution_sql": (
            "SELECT ProdutoId, Nome, PrecoUnitario\n"
            "FROM Produtos\n"
            "WHERE CustoUnitario IS NULL\n"
            "ORDER BY PrecoUnitario DESC"
        ),
        "order_sensitive": True,
        "constraints": {
            "forbid_regex": r"(=|!=|<>)\s*NULL\b",
            "forbid_msg": "Nunca compare com `= NULL`! Use `IS NULL`.",
            "require_regex": r"\bIS\s+NULL\b",
            "require_msg": "Use `CustoUnitario IS NULL` para identificar valores nulos.",
        },
        "explanation": "Correto! Identificar valores desconhecidos com `IS NULL` evita o erro silencioso mais clássico do SQL.",
    },
    {
        "id": "arena-05",
        "track": "basico",
        "title": "05. Aritmética Segura contra NULL (ISNULL / COALESCE)",
        "category": "Básico: Tratamento de NULL",
        "difficulty": "Básico",
        "description": (
            "Para os pedidos do canal **`'API'`** com `Status = 'PAGO'`, retorne `PedidoId`, `ValorTotal`, "
            "`DescontoTratado` (substituindo `NULL` por `0`) e `ValorLiquido` (`ValorTotal - DescontoTratado`). "
            "Ordene por `ValorLiquido DESC, PedidoId ASC`."
        ),
        "concept": {
            "title": "Contaminação Matemática do NULL e o Escudo ISNULL / COALESCE",
            "summary": (
                "Qualquer conta matemática que envolva `NULL` resulta em `NULL` (`3200 - NULL = NULL`). "
                "Intercepte valores nulos com `ISNULL(col, 0)` (T-SQL) ou `COALESCE(col, 0)` (ANSI) antes de calcular."
            ),
            "syntax": (
                "SELECT Id,\n"
                "       Bruto,\n"
                "       ISNULL(DescCol, 0) AS DescTratado,\n"
                "       Bruto - ISNULL(DescCol, 0) AS Liquido\n"
                "FROM Tabela\n"
                "WHERE Status = 'OK';"
            ),
            "checklist": [
                "Use `ISNULL(coluna, 0)` ou `COALESCE(coluna, 0)` para substituir `NULL` por `0` só no cálculo.",
                "Não confie em `ValorTotal - Desconto` direto se `Desconto` aceita `NULL`.",
                "Lembre do critério de desempate no `ORDER BY`.",
            ],
            "watch_out": "Sem tratar `Desconto`, pedidos sem desconto viram `NULL` no `ValorLiquido` e abrem rombos no fechamento financeiro!",
        },
        "solution_sql": (
            "SELECT PedidoId,\n"
            "       ValorTotal,\n"
            "       ISNULL(Desconto, 0) AS DescontoTratado,\n"
            "       ValorTotal - ISNULL(Desconto, 0) AS ValorLiquido\n"
            "FROM Pedidos\n"
            "WHERE Canal = 'API' AND Status = 'PAGO'\n"
            "ORDER BY ValorLiquido DESC, PedidoId ASC"
        ),
        "order_sensitive": True,
        "constraints": {
            "require_regex": r"\b(ISNULL|COALESCE|IFNULL)\s*\(",
            "require_msg": "Use `ISNULL(Desconto, 0)` ou `COALESCE(Desconto, 0)` para proteger o cálculo contra `NULL`.",
        },
        "explanation": "Excelente! Interceptar `NULL` antes da subtração garante que nenhum pedido vire `NULL` no faturamento líquido.",
    },

    # ==================== NÍVEL 2: INTERMEDIÁRIO (5) ====================
    {
        "id": "arena-06",
        "track": "intermediario",
        "title": "06. Agregação com GROUP BY e HAVING",
        "category": "Intermediário: GROUP BY & HAVING",
        "difficulty": "Intermediário",
        "description": (
            "Agrupe a tabela `Pedidos` por `Canal` e exiba `Canal`, `QtdPedidos` (`COUNT(*)`) e `TotalBruto` (`SUM(ValorTotal)`), "
            "mostrando **apenas canais cuja soma (`TotalBruto`) seja maior ou igual a 10000**. Ordene por `TotalBruto DESC`."
        ),
        "concept": {
            "title": "Linha do Tempo da Agregação: WHERE → GROUP BY → SELECT → HAVING",
            "summary": (
                "`GROUP BY` empilha linhas com a mesma chave; `SELECT` aplica `COUNT`, `SUM`, `AVG`, `MIN`, `MAX` em cada pilha; "
                "`HAVING` filtra as pilhas já resumidas no final."
            ),
            "syntax": (
                "SELECT Grupo,\n"
                "       COUNT(*) AS Qtd,\n"
                "       SUM(Valor) AS Total\n"
                "FROM Tabela\n"
                "GROUP BY Grupo\n"
                "HAVING SUM(Valor) > 5000\n"
                "ORDER BY Total DESC;"
            ),
            "checklist": [
                "Regra sintática de ferro: toda coluna no `SELECT` fora de agregação deve estar no `GROUP BY`.",
                "Filtros sobre `SUM(...)` ou `COUNT(*)` vão obrigatoriamente no `HAVING`, nunca no `WHERE`.",
                "No SQL Server, repita `SUM(ValorTotal)` no `HAVING` (não use alias do `SELECT` dentro do `HAVING`!).",
            ],
            "watch_out": "No SQL Server real, usar o alias do `SELECT` dentro do `HAVING` gera erro porque `HAVING` (passo 4) roda antes do `SELECT` (passo 5).",
        },
        "solution_sql": (
            "SELECT Canal,\n"
            "       COUNT(*) AS QtdPedidos,\n"
            "       SUM(ValorTotal) AS TotalBruto\n"
            "FROM Pedidos\n"
            "GROUP BY Canal\n"
            "HAVING SUM(ValorTotal) >= 10000\n"
            "ORDER BY TotalBruto DESC"
        ),
        "order_sensitive": True,
        "constraints": {
            "require_regex": r"\bHAVING\b",
            "require_msg": "Use `HAVING SUM(ValorTotal) >= 10000` para filtrar grupos agregados.",
        },
        "explanation": "Show! Você aplicou a linha do tempo correta: `GROUP BY` forma as pilhas por canal e `HAVING` filtra o total somado.",
    },
    {
        "id": "arena-07",
        "track": "intermediario",
        "title": "07. INNER JOIN Multi-Tabela (Receita por Categoria)",
        "category": "Intermediário: Multi-JOIN",
        "difficulty": "Intermediário",
        "description": (
            "Combine `ItensPedido`, `Pedidos` e `Produtos` considerando **apenas pedidos com `Status = 'PAGO'`** "
            "e retorne `Categoria` e `ReceitaItens` (`SUM(Quantidade * PrecoAplicado)`). "
            "Ordene por `ReceitaItens DESC, Categoria ASC`."
        ),
        "concept": {
            "title": "INNER JOIN Encadeado (Múltiplas Tabelas) + Agregação",
            "summary": (
                "Em modelos normalizados, um relatório frequentemente atravessa 3 ou mais tabelas ligando `FK` → `PK`. "
                "Use aliases curtos (`i`, `p`, `pr`) para evitar ambiguidade de colunas."
            ),
            "syntax": (
                "SELECT c.Categoria,\n"
                "       SUM(a.Qtd * a.Preco) AS Receita\n"
                "FROM TabelaItens a\n"
                "INNER JOIN TabelaCabecalho b ON b.Id = a.CabecalhoId\n"
                "INNER JOIN TabelaCatalogo c ON c.Id = a.CatalogoId\n"
                "WHERE b.Status = 'OK'\n"
                "GROUP BY c.Categoria\n"
                "ORDER BY Receita DESC;"
            ),
            "checklist": [
                "Sempre qualifique colunas com o alias da tabela (`p.Status`, `pr.Categoria`, `i.Quantidade`).",
                "Verifique no Schema lateral quais chaves conectam `ItensPedido` → `Pedidos` e `ItensPedido` → `Produtos`.",
                "Aplique o filtro `Status = 'PAGO'` antes de agregar.",
            ],
            "watch_out": "Esquecer uma condição de `ON` cria produto cartesiano e multiplica a receita erroneamente!",
        },
        "solution_sql": (
            "SELECT pr.Categoria,\n"
            "       SUM(i.Quantidade * i.PrecoAplicado) AS ReceitaItens\n"
            "FROM ItensPedido i\n"
            "INNER JOIN Pedidos p ON p.PedidoId = i.PedidoId\n"
            "INNER JOIN Produtos pr ON pr.ProdutoId = i.ProdutoId\n"
            "WHERE p.Status = 'PAGO'\n"
            "GROUP BY pr.Categoria\n"
            "ORDER BY ReceitaItens DESC, pr.Categoria ASC"
        ),
        "order_sensitive": True,
        "constraints": {
            "require_regex": r"\bJOIN\b[\s\S]*\bJOIN\b",
            "require_msg": "Faça o cruzamento (`JOIN`) entre `ItensPedido`, `Pedidos` e `Produtos`.",
        },
        "explanation": "Excelente! Você navegou por 3 tabelas relacionadas sem multiplicar linhas e consolidou a receita por categoria.",
    },
    {
        "id": "arena-08",
        "track": "intermediario",
        "title": "08. LEFT JOIN sem Armadilha (Filtro no ON)",
        "category": "Intermediário: LEFT JOIN vs WHERE",
        "difficulty": "Intermediário",
        "description": (
            "Liste **todos os 10 clientes** (`ClienteId`, `Nome`) e a quantidade de pedidos realizados no canal **`'API'`** (`QtdPedidosApi`). "
            "Clientes sem pedidos via API devem aparecer com **`0`**. Ordene por `QtdPedidosApi DESC, ClienteId ASC`."
        ),
        "concept": {
            "title": "A Armadilha Invisível do LEFT JOIN: Filtro no ON vs. WHERE",
            "summary": (
                "`LEFT JOIN` preserva todas as linhas da tabela da esquerda e preenche ausências da direita com `NULL`. "
                "Se você filtrar uma coluna da tabela direita no `WHERE`, os `NULL`s são descartados e o `LEFT JOIN` vira `INNER JOIN`!"
            ),
            "syntax": (
                "SELECT a.Id, a.Nome, COUNT(b.Id) AS QtdFiltrada\n"
                "FROM TabelaEsquerda a\n"
                "LEFT JOIN TabelaDireita b\n"
                "  ON b.AId = a.Id\n"
                " AND b.Canal = 'X'\n"
                "GROUP BY a.Id, a.Nome\n"
                "ORDER BY QtdFiltrada DESC, a.Id ASC;"
            ),
            "checklist": [
                "Mova `p.Canal = 'API'` para dentro da cláusula `ON` do `LEFT JOIN`.",
                "Use `COUNT(p.PedidoId)` — nunca `COUNT(*)` (pois `COUNT(*)` contaria `1` mesmo quando o pedido é `NULL`!).",
                "Confirme no resultado se aparecem todos os 10 clientes.",
            ],
            "watch_out": "`WHERE p.Canal = 'API'` elimina silenciosamente os clientes que nunca compraram via API!",
        },
        "solution_sql": (
            "SELECT c.ClienteId,\n"
            "       c.Nome,\n"
            "       COUNT(p.PedidoId) AS QtdPedidosApi\n"
            "FROM Clientes c\n"
            "LEFT JOIN Pedidos p\n"
            "  ON p.ClienteId = c.ClienteId\n"
            " AND p.Canal = 'API'\n"
            "GROUP BY c.ClienteId, c.Nome\n"
            "ORDER BY QtdPedidosApi DESC, c.ClienteId ASC"
        ),
        "order_sensitive": True,
        "constraints": {
            "require_regex": r"\bLEFT\s+(?:OUTER\s+)?JOIN\b",
            "require_msg": "Use `LEFT JOIN` preservando todos os clientes da tabela esquerda.",
        },
        "explanation": "Impecável! Filtrar a tabela direita no `ON` + usar `COUNT(p.PedidoId)` é o padrão sênior para preservar os zeros.",
    },
    {
        "id": "arena-09",
        "track": "intermediario",
        "title": "09. Anti-Join Seguro (Pedidos sem Pagamento Aprovado)",
        "category": "Intermediário: Anti-Join",
        "difficulty": "Intermediário",
        "description": (
            "Liste `PedidoId`, `ClienteId`, `Status` e `ValorTotal` de todos os pedidos que **não possuem nenhum pagamento com `StatusPagamento = 'APROVADO'`** "
            "na tabela `Pagamentos`. **Não use `NOT IN (SELECT ...)`**. Ordene por `PedidoId ASC`."
        ),
        "concept": {
            "title": "Anti-Join Seguro contra NULL: NOT EXISTS ou LEFT JOIN + IS NULL",
            "summary": (
                "Anti-Join encontra linhas da tabela A que não possuem correspondência na tabela B. "
                "Na lógica de três valores, `NOT IN (SELECT ...)` retorna 0 linhas se houver qualquer `NULL` na subquery."
            ),
            "syntax": (
                "-- Opção 1: NOT EXISTS (semi-join negativo)\n"
                "SELECT a.Id, a.Valor\n"
                "FROM TabelaA a\n"
                "WHERE NOT EXISTS (\n"
                "    SELECT 1 FROM TabelaB b\n"
                "    WHERE b.AId = a.Id AND b.Status = 'OK'\n"
                ");\n\n"
                "-- Opção 2: LEFT JOIN + IS NULL\n"
                "SELECT a.Id, a.Valor\n"
                "FROM TabelaA a\n"
                "LEFT JOIN TabelaB b ON b.AId = a.Id AND b.Status = 'OK'\n"
                "WHERE b.Id IS NULL;"
            ),
            "checklist": [
                "Prefira `NOT EXISTS` com subquery correlacionada (`pg.PedidoId = p.PedidoId`).",
                "Lembre de incluir `pg.StatusPagamento = 'APROVADO'` dentro do `NOT EXISTS` (ou no `ON` do `LEFT JOIN`).",
                "Pedidos com pagamento `RECUSADO` e sem outro `APROVADO` também devem aparecer!",
            ],
            "watch_out": "Se um pedido teve 1 pagamento `RECUSADO` e 1 `APROVADO` (ex.: Pedido 106), ele NÃO deve entrar na lista!",
        },
        "solution_sql": (
            "SELECT p.PedidoId, p.ClienteId, p.Status, p.ValorTotal\n"
            "FROM Pedidos p\n"
            "WHERE NOT EXISTS (\n"
            "    SELECT 1\n"
            "    FROM Pagamentos pg\n"
            "    WHERE pg.PedidoId = p.PedidoId\n"
            "      AND pg.StatusPagamento = 'APROVADO'\n"
            ")\n"
            "ORDER BY p.PedidoId ASC"
        ),
        "order_sensitive": True,
        "constraints": {
            "forbid_regex": r"\bNOT\s+IN\s*\(\s*SELECT\b",
            "forbid_msg": "Evite `NOT IN (SELECT ...)` por causa da armadilha de `NULL`! Use `NOT EXISTS` ou `LEFT JOIN ... IS NULL`.",
        },
        "explanation": "Perfeito! `NOT EXISTS` é imune a `NULL`, lida perfeitamente com múltiplas tentativas de pagamento (como o Pedido 106) e permite otimização de Anti Semi Join.",
    },
    {
        "id": "arena-10",
        "track": "intermediario",
        "title": "10. Agregação Condicional com CASE WHEN (Logs de API)",
        "category": "Intermediário: CASE WHEN & Observabilidade",
        "difficulty": "Intermediário",
        "description": (
            "Na tabela `LogsIntegracao`, agrupe por `Endpoint` e calcule: `Endpoint`, `TotalChamadas` (`COUNT(*)`), "
            "`QtdErros` (chamadas com `StatusCode >= 400`) e `TempoMedioMs` (`ROUND(AVG(TempoMs), 1)`). "
            "Ordene por `QtdErros DESC, Endpoint ASC`."
        ),
        "concept": {
            "title": "Agregação Condicional com SUM(CASE WHEN ...)",
            "summary": (
                "Quando um dashboard precisa contar totais gerais e subtotais condicionais na mesma linha agrupada, "
                "combinamos `SUM(CASE WHEN condicao THEN 1 ELSE 0 END)` em vez de fazer múltiplas subqueries."
            ),
            "syntax": (
                "SELECT Rota,\n"
                "       COUNT(*) AS Total,\n"
                "       SUM(CASE WHEN Codigo >= 400 THEN 1 ELSE 0 END) AS Erros,\n"
                "       ROUND(AVG(Latencia), 1) AS MediaMs\n"
                "FROM TabelaLogs\n"
                "GROUP BY Rota\n"
                "ORDER BY Erros DESC;"
            ),
            "checklist": [
                "Use `CASE WHEN StatusCode >= 400 THEN 1 ELSE 0 END` dentro de `SUM(...)`.",
                "Use `ROUND(AVG(TempoMs), 1)` para arredondar a média com 1 casa decimal.",
                "Agrupe por `Endpoint` e confira o desempate na ordenação.",
            ],
            "watch_out": "Usar `COUNT(CASE WHEN ... THEN 1 ELSE 0 END)` é um erro clássico — `COUNT` conta o `0` também! Com `COUNT`, o `ELSE` precisaria ser `NULL` (ou use `SUM` com `1/0`).",
        },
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
        "constraints": {
            "require_regex": r"\bCASE\b",
            "require_msg": "Use `CASE WHEN StatusCode >= 400 ...` para calcular a contagem condicional de erros.",
        },
        "explanation": "Excelente! Agregação condicional com `SUM(CASE WHEN ...)` lê a tabela em uma única passada — padrão ouro para relatórios e observabilidade.",
    },

    # ==================== NÍVEL 3: AVANÇADO (5) ====================
    {
        "id": "arena-11",
        "track": "avancado",
        "title": "11. CTE + ROW_NUMBER() (Maior Pedido Pago por Cliente)",
        "category": "Avançado: CTE & ROW_NUMBER",
        "difficulty": "Avançado",
        "description": (
            "Use uma **CTE (`WITH`)** com **`ROW_NUMBER() OVER (...)`** para retornar o **maior pedido pago** (`Status = 'PAGO'`) "
            "de cada cliente (critério de desempate: maior `PedidoId`). "
            "Exiba `ClienteId`, `PedidoId`, `DataPedido` e `ValorTotal`, ordenados por `ClienteId ASC`."
        ),
        "concept": {
            "title": "CTE + ROW_NUMBER() para Top-1 por Grupo",
            "summary": (
                "Como funções de janela executam no passo 5 (`SELECT`), não podem ser filtradas direto no `WHERE` (passo 2). "
                "Encapsule o ranking numa CTE (`WITH`) para reiniciar a ordem lógica e filtrar `WHERE rn = 1`."
            ),
            "syntax": (
                "WITH Ranked AS (\n"
                "    SELECT GrupoId, RegistroId, DataRef, Valor,\n"
                "           ROW_NUMBER() OVER (\n"
                "               PARTITION BY GrupoId\n"
                "               ORDER BY Valor DESC, RegistroId DESC\n"
                "           ) AS rn\n"
                "    FROM Tabela\n"
                "    WHERE Status = 'OK'\n"
                ")\n"
                "SELECT GrupoId, RegistroId, DataRef, Valor\n"
                "FROM Ranked\n"
                "WHERE rn = 1\n"
                "ORDER BY GrupoId ASC;"
            ),
            "checklist": [
                "`PARTITION BY ClienteId` reinicia a numeração para cada cliente.",
                "Coloque o critério de desempate no `ORDER BY` do `OVER()` (`ValorTotal DESC, PedidoId DESC`).",
                "Filtre `Status = 'PAGO'` dentro da CTE antes de ranquear!",
            ],
            "watch_out": "Filtrar `Status = 'PAGO'` só fora da CTE (depois do `rn = 1`) descartaria clientes cujo maior pedido geral estivesse cancelado!",
        },
        "solution_sql": (
            "WITH Ranked AS (\n"
            "    SELECT ClienteId, PedidoId, DataPedido, ValorTotal,\n"
            "           ROW_NUMBER() OVER (\n"
            "               PARTITION BY ClienteId\n"
            "               ORDER BY ValorTotal DESC, PedidoId DESC\n"
            "           ) AS rn\n"
            "    FROM Pedidos\n"
            "    WHERE Status = 'PAGO'\n"
            ")\n"
            "SELECT ClienteId, PedidoId, DataPedido, ValorTotal\n"
            "FROM Ranked\n"
            "WHERE rn = 1\n"
            "ORDER BY ClienteId ASC"
        ),
        "order_sensitive": True,
        "constraints": {
            "require_regex": r"\bWITH\b[\s\S]*\bROW_NUMBER\s*\(\s*\)\s*OVER\b",
            "require_msg": "Use uma CTE (`WITH`) combinada com `ROW_NUMBER() OVER (...)`.",
        },
        "explanation": "Nível entrevista sênior! Esse é o padrão nº 1 cobrado em testes técnicos para Top-1 por grupo e deduplicação.",
    },
    {
        "id": "arena-12",
        "track": "avancado",
        "title": "12. Ranking sem Pulos com DENSE_RANK()",
        "category": "Avançado: Window Ranking",
        "difficulty": "Avançado",
        "description": (
            "Calcule o faturamento total (`TotalVendido = SUM(i.Quantidade * i.PrecoAplicado)`) de cada produto "
            "considerando apenas pedidos com `Status = 'PAGO'`, e aplique **`DENSE_RANK()`** ordenado por `TotalVendido DESC`. "
            "Retorne `ProdutoId`, `Nome`, `TotalVendido` e `Posicao`, ordenados por `Posicao ASC, ProdutoId ASC`."
        ),
        "concept": {
            "title": "Empates em Rankings: ROW_NUMBER vs. RANK vs. DENSE_RANK",
            "summary": (
                "Diante de empates `[500, 500, 300]`: `ROW_NUMBER()` gera `1, 2, 3`; `RANK()` gera `1, 1, 3` (pula o 2); "
                "`DENSE_RANK()` gera `1, 1, 2` (mantém continuidade sem lacunas). Você pode combinar agregação (`GROUP BY`) em uma CTE e ranquear fora (ou direto sobre `SUM(...)`)."
            ),
            "syntax": (
                "WITH Totais AS (\n"
                "    SELECT p.Id, p.Nome, SUM(i.Qtd * i.Preco) AS Total\n"
                "    FROM Itens i\n"
                "    INNER JOIN Pedidos ped ON ped.Id = i.PedidoId\n"
                "    INNER JOIN Produtos p ON p.Id = i.ProdutoId\n"
                "    WHERE ped.Status = 'OK'\n"
                "    GROUP BY p.Id, p.Nome\n"
                ")\n"
                "SELECT Id, Nome, Total,\n"
                "       DENSE_RANK() OVER (ORDER BY Total DESC) AS Posicao\n"
                "FROM Totais\n"
                "ORDER BY Posicao ASC, Id ASC;"
            ),
            "checklist": [
                "Primeiro agregue por `ProdutoId, Nome` (numa CTE ou no mesmo `GROUP BY`).",
                "Depois aplique `DENSE_RANK() OVER (ORDER BY TotalVendido DESC)`.",
                "Lembre de filtrar apenas pedidos `'PAGO'`.",
            ],
            "watch_out": "Usar `RANK()` pularia posições após empates; usar `ROW_NUMBER()` quebraria empates arbitrariamente.",
        },
        "solution_sql": (
            "WITH Totais AS (\n"
            "    SELECT pr.ProdutoId,\n"
            "           pr.Nome,\n"
            "           SUM(i.Quantidade * i.PrecoAplicado) AS TotalVendido\n"
            "    FROM ItensPedido i\n"
            "    INNER JOIN Pedidos p ON p.PedidoId = i.PedidoId\n"
            "    INNER JOIN Produtos pr ON pr.ProdutoId = i.ProdutoId\n"
            "    WHERE p.Status = 'PAGO'\n"
            "    GROUP BY pr.ProdutoId, pr.Nome\n"
            ")\n"
            "SELECT ProdutoId,\n"
            "       Nome,\n"
            "       TotalVendido,\n"
            "       DENSE_RANK() OVER (ORDER BY TotalVendido DESC) AS Posicao\n"
            "FROM Totais\n"
            "ORDER BY Posicao ASC, ProdutoId ASC"
        ),
        "order_sensitive": True,
        "constraints": {
            "require_regex": r"\bDENSE_RANK\s*\(\s*\)\s*OVER\b",
            "require_msg": "Utilize `DENSE_RANK() OVER (...)` para gerar a coluna `Posicao`.",
        },
        "explanation": "Excelente! Combinar CTE agregada + `DENSE_RANK()` mantém o código limpo e garante continuidade no ranking.",
    },
    {
        "id": "arena-13",
        "track": "avancado",
        "title": "13. Running Total Eficiente (ROWS BETWEEN)",
        "category": "Avançado: Window Frame (ROWS vs RANGE)",
        "difficulty": "Avançado",
        "description": (
            "Para os pedidos **`'PAGO'`** do cliente **`ClienteId = 7`**, retorne `PedidoId`, `DataPedido`, `ValorTotal` "
            "e o total acumulado cronológico (`Acumulado`) usando **`SUM(...) OVER (... ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)`**. "
            "Ordene por `DataPedido ASC, PedidoId ASC`."
        ),
        "concept": {
            "title": "O Assassino de Discos em Running Totals: ROWS vs. RANGE",
            "summary": (
                "Quando você escreve `SUM(Valor) OVER (ORDER BY Data)` sem frame explícito, o SQL Server aplica o padrão `RANGE`, "
                "que precisa olhar linhas futuras para empates e gera um `Window Spool` gravado em disco! "
                "Especificar `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` soma em memória linha a linha."
            ),
            "syntax": (
                "SELECT Id, DataRef, Valor,\n"
                "       SUM(Valor) OVER (\n"
                "           ORDER BY DataRef ASC, Id ASC\n"
                "           ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW\n"
                "       ) AS Acumulado\n"
                "FROM Tabela\n"
                "WHERE ClienteId = 99 AND Status = 'OK'\n"
                "ORDER BY DataRef ASC, Id ASC;"
            ),
            "checklist": [
                "Declare explicitamente `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`.",
                "Use `ORDER BY DataPedido ASC, PedidoId ASC` para ordem determinística.",
                "Filtre `ClienteId = 7 AND Status = 'PAGO'`.",
            ],
            "watch_out": "Omitir `ROWS BETWEEN ...` força o padrão ANSI `RANGE` e pode martelar o `TempDB` em disco em tabelas grandes!",
        },
        "solution_sql": (
            "SELECT PedidoId,\n"
            "       DataPedido,\n"
            "       ValorTotal,\n"
            "       SUM(ValorTotal) OVER (\n"
            "           ORDER BY DataPedido ASC, PedidoId ASC\n"
            "           ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW\n"
            "       ) AS Acumulado\n"
            "FROM Pedidos\n"
            "WHERE ClienteId = 7 AND Status = 'PAGO'\n"
            "ORDER BY DataPedido ASC, PedidoId ASC"
        ),
        "order_sensitive": True,
        "constraints": {
            "require_regex": r"\bROWS\s+BETWEEN\s+UNBOUNDED\s+PRECEDING\s+AND\s+CURRENT\s+ROW\b",
            "require_msg": "Declare explicitamente o frame `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` para evitar `Window Spool` em disco!",
        },
        "explanation": "Brilhante! Especificar `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` é o detalhe que diferencia quem sabe sintaxe de quem domina performance no SQL Server.",
    },
    {
        "id": "arena-14",
        "track": "avancado",
        "title": "14. Query SARGable com Index Seek Obrigatório",
        "category": "Avançado: SARGability & Plano",
        "difficulty": "Avançado",
        "description": (
            "Liste `PedidoId`, `DataPedido`, `Status` e `ValorTotal` de todos os pedidos do ano de **2026** "
            "com `Status = 'PAGO'` e `ValorTotal >= 3500`, ordenados por `DataPedido ASC, PedidoId ASC`. "
            "Sua consulta **precisa ser SARGable** e obter **`Index Seek` / `Covering Index Seek`** no Plano de Execução (proibido usar `YEAR()`, `LEFT()` ou `SUBSTRING()` sobre `DataPedido`!)."
        ),
        "concept": {
            "title": "SARGability: Isolando a Coluna Indexada para Index Seek",
            "summary": (
                "O índice `IX_Pedidos_DataPedido_Status` guarda a data inteira em ordem cronológica na B-Tree. "
                "Aplicar `YEAR(DataPedido) = 2026` gera um valor derivado linha a linha e invalida o índice (força `Scan`). "
                "Mantenha `DataPedido` isolada usando intervalo semiaberto!"
            ),
            "syntax": (
                "SELECT Id, DataCol, Status, Valor\n"
                "FROM Tabela\n"
                "WHERE DataCol >= '2026-01-01'\n"
                "  AND DataCol < '2027-01-01'\n"
                "  AND Status = 'OK'\n"
                "  AND Valor >= 1000\n"
                "ORDER BY DataCol ASC, Id ASC;"
            ),
            "checklist": [
                "Use intervalo `DataPedido >= '2026-01-01' AND DataPedido < '2027-01-01'`.",
                "Confira o painel **Plano de Execução** após rodar: procure `Covering Index Seek` ou `Index Seek`!",
                "Note que `IX_Pedidos_DataPedido_Status` cobre `DataPedido, Status, ValorTotal` (e a PK `PedidoId`) — zero `Key Lookup`!",
            ],
            "watch_out": "Evite `BETWEEN '2026-01-01' AND '2026-12-31'` em colunas com horário (`DATETIME`), pois pode perder o último dia; prefira sempre `>=` e `<`!",
        },
        "solution_sql": (
            "SELECT PedidoId, DataPedido, Status, ValorTotal\n"
            "FROM Pedidos\n"
            "WHERE DataPedido >= '2026-01-01'\n"
            "  AND DataPedido < '2027-01-01'\n"
            "  AND Status = 'PAGO'\n"
            "  AND ValorTotal >= 3500\n"
            "ORDER BY DataPedido ASC, PedidoId ASC"
        ),
        "order_sensitive": True,
        "constraints": {
            "forbid_regex": r"\b(YEAR|SUBSTRING|SUBSTR|LEFT|STRFTIME)\s*\(\s*[\w.]*DataPedido",
            "forbid_msg": "Não envolva `DataPedido` com funções (`YEAR`, `LEFT`, `SUBSTRING`, `STRFTIME`) — isso destrói a SARGability!",
            "require_index_seek": True,
        },
        "explanation": "Perfeito! O plano usou `Covering Index Seek` sobre `IX_Pedidos_DataPedido_Status` sem precisar varrer a tabela nem fazer Key Lookup.",
    },
    {
        "id": "arena-15",
        "track": "avancado",
        "title": "15. Divisão Segura (NULLIF) & Cálculo de Margem",
        "category": "Avançado: NULLIF & Precisão",
        "difficulty": "Avançado",
        "description": (
            "Na tabela `Produtos`, calcule a margem percentual de todos os produtos que possuem `CustoUnitario` preenchido (`IS NOT NULL`), "
            "protegendo a divisão contra zero com **`NULLIF`**. Retorne `ProdutoId`, `Nome`, `PrecoUnitario`, `CustoUnitario` e "
            "`MargemPct` = `ROUND((PrecoUnitario - CustoUnitario) * 100.0 / NULLIF(PrecoUnitario, 0), 2)`. "
            "Ordene por `MargemPct DESC, ProdutoId ASC`."
        ),
        "concept": {
            "title": "Proteção contra Divisão por Zero com NULLIF(divisor, 0)",
            "summary": (
                "`NULLIF(a, b)` retorna `NULL` se `a = b`, ou retorna `a` caso contrário. "
                "Ao escrever `Numerador / NULLIF(Denominador, 0)`, um denominador `0` vira `NULL` e a divisão devolve `NULL` de forma limpa em vez de abortar a query com erro fatal."
            ),
            "syntax": (
                "SELECT Id, Nome, Preco, Custo,\n"
                "       ROUND((Preco - Custo) * 100.0 / NULLIF(Preco, 0), 2) AS MargemPct\n"
                "FROM TabelaProdutos\n"
                "WHERE Custo IS NOT NULL\n"
                "ORDER BY MargemPct DESC, Id ASC;"
            ),
            "checklist": [
                "Multiplique por `100.0` (decimal) em vez de `100` (inteiro) para evitar divisão inteira truncada!",
                "Envolva o divisor com `NULLIF(PrecoUnitario, 0)`.",
                "Filtre `CustoUnitario IS NOT NULL` para exibir somente produtos com custo cadastrado.",
            ],
            "watch_out": "No SQL Server, dividir dois inteiros (`10 / 4`) retorna `2` (trunca decimais) — usar `100.0` força aritmética decimal!",
        },
        "solution_sql": (
            "SELECT ProdutoId,\n"
            "       Nome,\n"
            "       PrecoUnitario,\n"
            "       CustoUnitario,\n"
            "       ROUND((PrecoUnitario - CustoUnitario) * 100.0 / NULLIF(PrecoUnitario, 0), 2) AS MargemPct\n"
            "FROM Produtos\n"
            "WHERE CustoUnitario IS NOT NULL\n"
            "ORDER BY MargemPct DESC, ProdutoId ASC"
        ),
        "order_sensitive": True,
        "constraints": {
            "require_regex": r"\bNULLIF\s*\(",
            "require_msg": "Proteja a divisão contra zero usando `NULLIF(PrecoUnitario, 0)`.",
        },
        "explanation": "Mandou bem demais! `NULLIF` + multiplicação decimal (`100.0`) + filtro `IS NOT NULL` fecha com chave de ouro a trilha do básico ao avançado.",
    },
]

ARENA_CHALLENGES_BY_ID: dict[str, dict[str, Any]] = {c["id"]: c for c in SQL_ARENA_CHALLENGES}


def list_arena_challenges_public(solved_ids: set[str] | None = None) -> list[dict[str, Any]]:
    """Return arena challenges WITHOUT solution_sql, starter_sql, or hints."""
    solved = solved_ids or set()
    public_items: list[dict[str, Any]] = []
    for ch in SQL_ARENA_CHALLENGES:
        public_items.append({
            "id": ch["id"],
            "track": ch["track"],
            "title": ch["title"],
            "category": ch["category"],
            "difficulty": ch["difficulty"],
            "description": ch["description"],
            "concept": ch["concept"],
            "solved": ch["id"] in solved,
        })
    return public_items


def check_arena_challenge(engine: SqlLabEngine, challenge_id: str, user_sql: str) -> dict[str, Any]:
    """Validate a user's SQL query against an arena challenge without leaking solution SQL."""
    challenge = ARENA_CHALLENGES_BY_ID.get(challenge_id)
    if not challenge:
        return {"ok": False, "passed": False, "error": "Desafio não encontrado."}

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
                "Não foi possível validar o desafio porque uma tabela padrão do laboratório foi alterada ou removida "
                "durante os testes livres. Clique em **Resetar DB** para restaurar o banco original e valide novamente."
            ),
            "execution": user_res,
        }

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
            "feedback": constraints.get("require_msg", "A consulta precisa utilizar o conceito pedido no enunciado."),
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
                    "O resultado até pode bater, mas o Plano de Execução NÃO fez `Index Seek`! "
                    "Consulte a aba retrátil de conceito sobre SARGability e evite funções sobre a coluna de data."
                ),
                "execution": user_res,
                "expected_row_count": expected_res["row_count"],
            }

    user_rows = _normalize_rows(user_res["rows"])
    expected_rows = _normalize_rows(expected_res["rows"])

    if len(user_res["columns"]) != len(expected_res["columns"]):
        return {
            "ok": True,
            "passed": False,
            "feedback": (
                f"Número de colunas divergente: sua query retornou {len(user_res['columns'])} coluna(s), "
                f"mas o esperado são {len(expected_res['columns'])} coluna(s). Confira o enunciado."
            ),
            "execution": user_res,
            "expected_row_count": expected_res["row_count"],
        }

    order_sensitive = bool(challenge.get("order_sensitive", True))
    matches = user_rows == expected_rows if order_sensitive else sorted(user_rows) == sorted(expected_rows)

    if not matches:
        return {
            "ok": True,
            "passed": False,
            "feedback": (
                f"Resultado divergente! Sua consulta retornou {len(user_rows)} linha(s) "
                f"(esperado: {len(expected_rows)} linha(s)). Revise filtros, tratamento de `NULL`, joins e `ORDER BY`."
            ),
            "execution": user_res,
            "expected_row_count": expected_res["row_count"],
        }

    return {
        "ok": True,
        "passed": True,
        "feedback": "Desafio aprovado! Consulta validada do zero sem dicas!",
        "explanation": challenge["explanation"],
        "execution": user_res,
    }
