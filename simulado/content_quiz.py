"""Curated technical interview question bank & study flashcards.

Topics covered:
- sql_queries: JOINs, CTEs, subqueries, window functions, aggregations, NULL handling
- sql_perf: Execution plans, clustered/nonclustered indexes, SARGability, locks, OLTP impact
- api_integration: HTTP methods, status codes, auth, JSON/XML, pagination, idempotency, retries/timeouts
"""

from __future__ import annotations

from typing import Any


CATEGORIES: dict[str, dict[str, str]] = {
    "sql_basics": {
        "id": "sql_basics",
        "label": "Nível 0: Aquecimento SQL (Fundamentos)",
        "short": "Aquecimento SQL",
    },
    "sql_queries": {
        "id": "sql_queries",
        "label": "SQL Server: Consultas & Otimização",
        "short": "SQL Consultas",
    },
    "sql_perf": {
        "id": "sql_perf",
        "label": "SQL Server: Performance & Manutenção",
        "short": "SQL Performance",
    },
    "api_integration": {
        "id": "api_integration",
        "label": "Integração via API: Conceitos & Troubleshooting",
        "short": "API & Integração",
    },
}


QUESTIONS: list[dict[str, Any]] = [
    # ==================== NÍVEL 0: AQUECIMENTO SQL / FUNDAMENTOS (8) ====================
    {
        "id": "q-base-01",
        "category": "sql_basics",
        "difficulty": "Aquecimento",
        "topic": "Chave Primária vs Chave Estrangeira",
        "question": "Na relação entre as tabelas `Clientes` e `Pedidos`, qual é o papel da coluna `Pedidos.ClienteId`?",
        "options": [
            "É uma Chave Estrangeira (Foreign Key) que aponta para a Chave Primária `Clientes.ClienteId`, ligando cada pedido ao seu cliente.",
            "É um índice que apaga o cliente quando o pedido é cancelado.",
            "Serve apenas como comentário visual e não pode ser usada em `JOIN`.",
            "Garante que cada cliente só possa fazer 1 pedido na vida.",
        ],
        "correct": 0,
        "explanation": (
            "A Chave Primária (`PK`) identifica de forma única cada linha de sua tabela (`Clientes.ClienteId`). "
            "A Chave Estrangeira (`FK`) em `Pedidos.ClienteId` referencia essa `PK`, permitindo relacionar 1 cliente a N pedidos e conectá-los com `JOIN`."
        ),
        "interview_tip": "Lembre também: no SQL Server, criar uma FK garante integridade referencial, mas NÃO cria índice automaticamente na coluna FK — muitas vezes precisamos criá-lo manualmente!",
    },
    {
        "id": "q-base-02",
        "category": "sql_basics",
        "difficulty": "Aquecimento",
        "topic": "Filtro básico: WHERE + AND/OR",
        "question": "Qual consulta retorna apenas os clientes ativos (`Ativo = 1`) que moram em `SP` ou `RJ`?",
        "options": [
            "`SELECT * FROM Clientes WHERE Ativo = 1 AND Estado = 'SP' OR Estado = 'RJ'`",
            "`SELECT * FROM Clientes WHERE Ativo = 1 AND (Estado = 'SP' OR Estado = 'RJ')`",
            "`SELECT * FROM Clientes WHERE Ativo = 1 HAVING Estado IN ('SP', 'RJ')`",
            "`SELECT * FROM Clientes ORDER BY Estado = 'SP'`",
        ],
        "correct": 1,
        "explanation": (
            "`AND` tem precedência maior que `OR`! Sem parênteses, a primeira opção traria clientes INATIVOS do `RJ`. "
            "Usando parênteses — ou ainda melhor, `Estado IN ('SP', 'RJ')` — o filtro fica exato e limpo."
        ),
        "interview_tip": "Sempre use `IN (...)` ou parênteses explícitos ao combinar `AND` com `OR`.",
    },
    {
        "id": "q-base-03",
        "category": "sql_basics",
        "difficulty": "Aquecimento",
        "topic": "Comparação com NULL",
        "question": "Você quer listar os clientes que NÃO preencheram e-mail (`Email` vazio/nulo). Qual filtro funciona em SQL?",
        "options": [
            "`WHERE Email = NULL`",
            "`WHERE Email == NULL`",
            "`WHERE Email IS NULL`",
            "`WHERE Email = 'NULL'`",
        ],
        "correct": 2,
        "explanation": (
            "`NULL` significa valor desconhecido. Comparar `Email = NULL` nunca retorna verdadeiro em SQL padrão (`ANSI_NULLS ON`). "
            "Para testar valores nulos, use sempre `IS NULL` ou `IS NOT NULL`."
        ),
        "interview_tip": "Essa é a regra nº 1 de `NULL` em SQL: nunca use `=` ou `<>` com `NULL`.",
    },
    {
        "id": "q-base-04",
        "category": "sql_basics",
        "difficulty": "Aquecimento",
        "topic": "Aritmética com NULL",
        "question": "Um pedido tem `ValorTotal = 3200` e `Desconto = NULL`. O que a expressão `ValorTotal - Desconto` retorna?",
        "options": [
            "`3200`",
            "`0`",
            "`NULL`",
            "Erro de divisão por zero",
        ],
        "correct": 2,
        "explanation": (
            "Qualquer operação aritmética envolvendo `NULL` resulta em `NULL` (`3200 - desconhecido = desconhecido`). "
            "Por isso envolvemos colunas anuláveis com `ISNULL(Desconto, 0)` ou `COALESCE(Desconto, 0)` antes de somar ou subtrair!"
        ),
        "interview_tip": "Tratar colunas financeiras anuláveis com `ISNULL(col, 0)` evita bugs silenciosos em relatórios.",
    },
    {
        "id": "q-base-05",
        "category": "sql_basics",
        "difficulty": "Aquecimento",
        "topic": "GROUP BY",
        "question": "Ao escrever `SELECT Estado, COUNT(*) FROM Clientes`, por que o SQL exige `GROUP BY Estado`?",
        "options": [
            "Porque `Estado` é texto e textos só funcionam com `GROUP BY`.",
            "Porque toda coluna no `SELECT` fora de função de agregação (`COUNT`, `SUM`, `AVG`) precisa definir como as linhas serão agrupadas.",
            "Porque `COUNT(*)` não funciona sem `ORDER BY`.",
            "Na verdade não exige `GROUP BY` no SQL Server.",
        ],
        "correct": 1,
        "explanation": (
            "Quando você mistura uma coluna comum (`Estado`) com uma agregação (`COUNT(*)`), precisa dizer ao banco em quais grupos empilhar as linhas — ou seja, `GROUP BY Estado`."
        ),
        "interview_tip": "Se der erro 'is invalid in the select list because it is not contained in either an aggregate function or the GROUP BY clause', basta lembrar dessa regra!",
    },
    {
        "id": "q-base-06",
        "category": "sql_basics",
        "difficulty": "Aquecimento",
        "topic": "WHERE vs HAVING (Conceito Base)",
        "question": "Você quer listar apenas os estados que possuem **2 ou mais clientes**. Onde vai a condição `COUNT(*) >= 2`?",
        "options": [
            "No `WHERE COUNT(*) >= 2`",
            "No `HAVING COUNT(*) >= 2` (após o `GROUP BY Estado`)",
            "No `ORDER BY COUNT(*) >= 2`",
            "No `FROM`",
        ],
        "correct": 1,
        "explanation": (
            "`WHERE` filtra linhas individuais **antes** do agrupamento. Como `COUNT(*)` só existe **depois** que os grupos foram montados pelo `GROUP BY`, o filtro precisa ir no `HAVING`."
        ),
        "interview_tip": "Pense assim: `WHERE` = filtro de linhas; `HAVING` = filtro de grupos/totais.",
    },
    {
        "id": "q-base-07",
        "category": "sql_basics",
        "difficulty": "Aquecimento",
        "topic": "INNER JOIN vs LEFT JOIN",
        "question": "Na nossa base, 7 clientes têm pedidos e 3 clientes nunca compraram. Quantos clientes aparecem em `Clientes LEFT JOIN Pedidos` vs `Clientes INNER JOIN Pedidos`?",
        "options": [
            "LEFT JOIN mostra todos os 10 clientes (os 3 sem pedido vêm com colunas de pedido = NULL); INNER JOIN mostra apenas os 7 clientes que têm pedido.",
            "Ambos mostram exatamente 10 clientes.",
            "INNER JOIN mostra os 3 clientes sem pedido e LEFT JOIN mostra os 7 com pedido.",
            "LEFT JOIN só retorna pedidos cancelados.",
        ],
        "correct": 0,
        "explanation": (
            "`INNER JOIN` exige correspondência nos dois lados (descarta os 3 clientes sem pedido). "
            "`LEFT JOIN` preserva **todos** os registros da tabela da esquerda (`Clientes`), preenchendo a direita (`Pedidos`) com `NULL` quando não houver par."
        ),
        "interview_tip": "Por isso usamos `LEFT JOIN` + `COUNT(p.PedidoId)` quando queremos mostrar `0` para clientes sem compras.",
    },
    {
        "id": "q-base-08",
        "category": "sql_basics",
        "difficulty": "Aquecimento",
        "topic": "Para que serve um Índice?",
        "question": "De forma intuitiva, qual é o principal objetivo de criar um índice em uma coluna muito usada no `WHERE` (ex.: `Pedidos.DataPedido`)?",
        "options": [
            "Permitir que o banco encontre as linhas rapidamente sem ler a tabela inteira (como o índice remissivo de um livro).",
            "Aumentar o número de linhas da tabela automaticamente.",
            "Substituir o comando `SELECT` pelo comando `JOIN`.",
            "Eliminar a necessidade de fazer backup do banco.",
        ],
        "correct": 0,
        "explanation": (
            "Um índice cria uma estrutura ordenada (B-Tree) que permite ir direto aos registros buscados (`Index Seek`) em vez de ler a tabela inteira (`Table Scan`). "
            "No Módulo 2 você verá como tirar o máximo proveito dele usando SARGability e Covering Indexes!"
        ),
        "interview_tip": "Saber explicar índice com a analogia do livro e mencionar que ele ajuda leituras mas tem custo em escritas é um ótimo começo.",
    },

    # ==================== SQL QUERIES & OPTIMIZATION (10) ====================
    {
        "id": "q-sql-01",
        "category": "sql_queries",
        "difficulty": "Médio",
        "topic": "LEFT JOIN vs WHERE",
        "question": (
            "Você faz um `LEFT JOIN` entre `Clientes c` e `Pedidos p` e coloca `WHERE p.Status = 'PAGO'`. "
            "O que acontece na prática?"
        ),
        "code": (
            "SELECT c.Nome, p.PedidoId\n"
            "FROM Clientes c\n"
            "LEFT JOIN Pedidos p ON p.ClienteId = c.ClienteId\n"
            "WHERE p.Status = 'PAGO';"
        ),
        "options": [
            "Mantém todos os clientes e preenche `PedidoId` com NULL quando o status não for PAGO.",
            "Converte implicitamente o LEFT JOIN em INNER JOIN, descartando clientes sem pedidos pagos.",
            "Gera erro de sintaxe porque `p.Status` pode ser NULL.",
            "Retorna apenas os clientes que têm `p.Status IS NULL`.",
        ],
        "correct": 1,
        "explanation": (
            "A cláusula `WHERE` é avaliada após o `LEFT JOIN`. Para clientes sem pedido, `p.Status` é `NULL`, "
            "e `NULL = 'PAGO'` resulta em UNKNOWN (falso), eliminando essas linhas. Para preservar todos os clientes, "
            "mova o filtro para o `ON`: `LEFT JOIN Pedidos p ON p.ClienteId = c.ClienteId AND p.Status = 'PAGO'`."
        ),
        "interview_tip": "Mostre domínio da ordem lógica de execução SQL: FROM/JOIN -> WHERE -> GROUP BY -> HAVING -> SELECT -> ORDER BY.",
    },
    {
        "id": "q-sql-02",
        "category": "sql_queries",
        "difficulty": "Médio",
        "topic": "NULL & NOT IN",
        "question": (
            "Por que `SELECT * FROM Clientes WHERE ClienteId NOT IN (SELECT ClienteId FROM Pedidos)` "
            "é considerado uma armadilha clássica se `Pedidos.ClienteId` permitir `NULL`?"
        ),
        "options": [
            "Porque `NOT IN` não aceita subqueries no SQL Server.",
            "Porque basta existir um único `NULL` na subquery para a consulta inteira retornar 0 linhas.",
            "Porque `NOT IN` força sempre um Clustered Index Scan, enquanto `IN` nunca faz scan.",
            "Porque `NOT IN` ignora valores duplicados e duplica linhas do resultado.",
        ],
        "correct": 1,
        "explanation": (
            "`x NOT IN (1, 2, NULL)` equivale a `x <> 1 AND x <> 2 AND x <> NULL`. Como `x <> NULL` é UNKNOWN, "
            "toda a expressão `AND` vira UNKNOWN e nenhuma linha passa no filtro! A solução segura é `NOT EXISTS` "
            "ou `LEFT JOIN ... WHERE p.ClienteId IS NULL`."
        ),
        "interview_tip": "Sempre cite `NOT EXISTS` como alternativa segura a `NOT IN` quando há possibilidade de `NULL`.",
    },
    {
        "id": "q-sql-03",
        "category": "sql_queries",
        "difficulty": "Médio",
        "topic": "ISNULL vs COALESCE",
        "question": "Qual é a principal diferença entre `ISNULL(a, b)` e `COALESCE(a, b, c)` no SQL Server?",
        "options": [
            "`ISNULL` aceita N argumentos e segue o padrão ANSI SQL; `COALESCE` é exclusivo do T-SQL.",
            "`ISNULL` aceita apenas 2 argumentos e herda o tipo/tamanho do 1º argumento; `COALESCE` segue padrão ANSI, aceita múltiplos argumentos e usa precedência de tipos.",
            "`COALESCE` é sempre mais rápido porque nunca reavalia subqueries passadas como argumento.",
            "Não há diferença técnica, apenas preferência de estilo.",
        ],
        "correct": 1,
        "explanation": (
            "`ISNULL(expr, substituto)` é T-SQL, aceita 2 parâmetros e trunca o substituto se o 1º argumento for `VARCHAR(3)`, por exemplo. "
            "`COALESCE` é ANSI SQL (traduzido internamente para `CASE WHEN ...`), aceita vários argumentos e aplica precedência de tipos. "
            "Atenção: como vira `CASE`, passar uma subquery em `COALESCE((SELECT ...), 0)` pode avaliá-la duas vezes!"
        ),
        "interview_tip": "Citar o truncamento de tipo do `ISNULL` e a dupla avaliação de subquery no `COALESCE` impressiona entrevistadores sênior.",
    },
    {
        "id": "q-sql-04",
        "category": "sql_queries",
        "difficulty": "Médio",
        "topic": "Funções de Janela",
        "question": (
            "Sobre `ROW_NUMBER()`, `RANK()` e `DENSE_RANK()` diante de valores empatados `[500, 500, 300]`, "
            "qual sequência cada função produz respectivamente?"
        ),
        "options": [
            "ROW_NUMBER: 1,2,3 | RANK: 1,1,3 | DENSE_RANK: 1,1,2",
            "ROW_NUMBER: 1,1,2 | RANK: 1,2,3 | DENSE_RANK: 1,1,3",
            "ROW_NUMBER: 1,2,3 | RANK: 1,1,2 | DENSE_RANK: 1,1,3",
            "ROW_NUMBER: 1,1,3 | RANK: 1,1,2 | DENSE_RANK: 1,2,3",
        ],
        "correct": 0,
        "explanation": (
            "`ROW_NUMBER()` atribui inteiros únicos sequenciais (1, 2, 3), mesmo com empate. "
            "`RANK()` empata e pula a posição seguinte (1, 1, 3). "
            "`DENSE_RANK()` empata sem pular posições (1, 1, 2)."
        ),
        "interview_tip": "Para deduplicação ou pegar exatamente 1 registro mais recente por cliente, use `ROW_NUMBER() OVER (PARTITION BY ClienteId ORDER BY DataPedido DESC, PedidoId DESC)`.",
    },
    {
        "id": "q-sql-05",
        "category": "sql_queries",
        "difficulty": "Fácil",
        "topic": "CTEs (WITH)",
        "question": "Qual afirmação sobre CTEs (`WITH NomeCTE AS (...)`) no SQL Server é verdadeira?",
        "options": [
            "Uma CTE sempre materializa uma tabela temporária em disco no TempDB antes de ser usada.",
            "Uma CTE existe apenas no escopo da única instrução SQL imediatamente seguinte e melhora legibilidade (e permite recursão), mas não garante materialização.",
            "Uma CTE pode ser indexada diretamente com `CREATE INDEX`.",
            "Uma CTE pode ser reutilizada em várias instruções `SELECT` separadas no mesmo batch.",
        ],
        "correct": 1,
        "explanation": (
            "No SQL Server, a CTE é uma expressão tabular nomeada expandida inline pelo otimizador (como uma view temporária) e válida apenas para a instrução seguinte. "
            "Se referenciada múltiplas vezes com cálculo pesado, pode ser reexecutada — nesses casos uma `#TempTable` com índice pode ser muito mais rápida."
        ),
        "interview_tip": "Saber quando trocar uma CTE referenciada várias vezes por `#TempTable` indexada é um diferencial enorme em entrevistas.",
    },
    {
        "id": "q-sql-06",
        "category": "sql_queries",
        "difficulty": "Médio",
        "topic": "Funções de Janela + Filtro",
        "question": "Por que a consulta abaixo falha no SQL Server e como corrigi-la?",
        "code": (
            "SELECT ClienteId, PedidoId,\n"
            "       ROW_NUMBER() OVER (PARTITION BY ClienteId ORDER BY DataPedido DESC) AS rn\n"
            "FROM Pedidos\n"
            "WHERE ROW_NUMBER() OVER (PARTITION BY ClienteId ORDER BY DataPedido DESC) = 1;"
        ),
        "options": [
            "Porque `PARTITION BY` não aceita chaves estrangeiras; deve-se usar `GROUP BY`.",
            "Porque funções de janela só podem aparecer em `SELECT` ou `ORDER BY` (avaliadas após o `WHERE`). Deve-se envolvê-la em uma CTE ou subquery e filtrar `WHERE rn = 1` fora.",
            "Porque falta a cláusula `HAVING rn = 1`.",
            "Porque `ROW_NUMBER()` exige `TOP 1` junto.",
        ],
        "correct": 1,
        "explanation": (
            "Funções de janela são calculadas na fase do `SELECT`, depois do `WHERE` e do `GROUP BY`. "
            "Por isso o SQL Server retorna erro se usadas no `WHERE`. O padrão idiomático é calcular `rn` dentro de uma CTE e filtrar `WHERE rn = 1` na consulta externa."
        ),
        "interview_tip": "Esse padrão `CTE + ROW_NUMBER() + WHERE rn = 1` cai em praticamente toda entrevista prática de SQL.",
    },
    {
        "id": "q-sql-07",
        "category": "sql_queries",
        "difficulty": "Fácil",
        "topic": "WHERE vs HAVING",
        "question": "Qual a diferença de desempenho e semântica entre filtrar no `WHERE` versus no `HAVING`?",
        "options": [
            "`WHERE` filtra linhas antes do `GROUP BY` (reduzindo volume agregado e podendo usar índices); `HAVING` filtra grupos já agregados (ex.: `SUM(ValorTotal) > 5000`).",
            "`HAVING` sempre executa antes do `WHERE` e usa índices automaticamente.",
            "Não há diferença se a coluna estiver no `GROUP BY`, inclusive no plano de execução.",
            "`HAVING` só funciona junto com `ORDER BY`.",
        ],
        "correct": 0,
        "explanation": (
            "Sempre filtre condições não-agregadas (como `Status = 'PAGO'` ou intervalo de datas) no `WHERE` para reduzir o conjunto de linhas ANTES do agrupamento e permitir uso de índices. "
            "Reserve `HAVING` para filtros sobre funções de agregação (`COUNT(*)`, `SUM(...)`, `AVG(...)`)."
        ),
        "interview_tip": "Cite: 'Filtrar cedo no WHERE diminui memória e CPU gastos no Hash Aggregate / Stream Aggregate'.",
    },
    {
        "id": "q-sql-08",
        "category": "sql_queries",
        "difficulty": "Médio",
        "topic": "Agregações e NULL",
        "question": (
            "Uma tabela tem 4 pedidos com `Desconto` igual a `[100, NULL, 200, NULL]`. "
            "Quais serão os resultados de `COUNT(*)`, `COUNT(Desconto)` e `AVG(Desconto)`?"
        ),
        "options": [
            "COUNT(*)=4, COUNT(Desconto)=4, AVG(Desconto)=75",
            "COUNT(*)=4, COUNT(Desconto)=2, AVG(Desconto)=150",
            "COUNT(*)=2, COUNT(Desconto)=2, AVG(Desconto)=150",
            "COUNT(*)=4, COUNT(Desconto)=2, AVG(Desconto)=NULL",
        ],
        "correct": 1,
        "explanation": (
            "`COUNT(*)` conta todas as linhas (4). Funções agregadas em colunas (`COUNT(col)`, `SUM`, `AVG`) ignoram `NULL`s! "
            "Logo `COUNT(Desconto) = 2` e `AVG(Desconto) = (100+200)/2 = 150`. Se você quiser tratar `NULL` como 0 na média, use `AVG(ISNULL(Desconto, 0))`, que retorna `75`."
        ),
        "interview_tip": "Em entrevistas de negócio/financeiro, sempre pergunte ou destaque se `NULL` deve ser ignorado ou tratado como `0` com `ISNULL`/`COALESCE`.",
    },
    {
        "id": "q-sql-09",
        "category": "sql_queries",
        "difficulty": "Difícil",
        "topic": "Subquery Correlacionada vs Window Function",
        "question": (
            "Você precisa exibir cada pedido junto com o total gasto pelo respectivo cliente e a porcentagem daquele pedido sobre o total do cliente. "
            "Qual abordagem costuma ser mais limpa e performática no SQL Server?"
        ),
        "options": [
            "Uma subquery correlacionada no `SELECT` executada linha a linha sem `OVER`.",
            "Usar função de janela `SUM(ValorTotal) OVER (PARTITION BY ClienteId)` evitando múltiplas leituras na tabela `Pedidos`.",
            "Criar um cursor T-SQL (`DECLARE CURSOR`) somando por cliente.",
            "Usar `CROSS JOIN` da tabela `Pedidos` com ela mesma.",
        ],
        "correct": 1,
        "explanation": (
            "`SUM(ValorTotal) OVER (PARTITION BY ClienteId)` calcula a agregação mantendo o detalhe de cada linha em uma única passagem lógica (Window Spool), "
            "eliminando self-joins ou subqueries correlacionadas custosas — e jamais use cursors quando operações baseadas em conjunto (set-based) resolvem."
        ),
        "interview_tip": "Reforce a mentalidade *set-based* (orientada a conjuntos) do SQL Server em oposição a loops/cursors (RBAR: Row-By-Agonizing-Row).",
    },
    {
        "id": "q-sql-10",
        "category": "sql_queries",
        "difficulty": "Médio",
        "topic": "UNION vs UNION ALL",
        "question": "Qual a diferença de performance entre `UNION` e `UNION ALL`?",
        "options": [
            "`UNION ALL` ordena os resultados automaticamente; `UNION` não.",
            "`UNION` remove duplicatas (exigindo Sort ou Hash Match Distinct, mais caro); `UNION ALL` apenas concatena os resultados.",
            "`UNION` só permite 2 consultas; `UNION ALL` permite várias.",
            "Ambas têm exatamente o mesmo plano de execução.",
        ],
        "correct": 1,
        "explanation": (
            "`UNION` aplica um `DISTINCT` implícito sobre todo o conjunto combinado, gerando custo de CPU/memória/TempDB (`Distinct Sort` ou `Hash Aggregate`). "
            "Quando você sabe que não há duplicatas (ou quer mantê-las), use sempre `UNION ALL`."
        ),
        "interview_tip": "Dica rápida: diga 'Sempre começo com UNION ALL e só uso UNION quando a regra exige deduplicação'.",
    },

    # ==================== SQL PERFORMANCE & MAINTENANCE (10) ====================
    {
        "id": "q-perf-01",
        "category": "sql_perf",
        "difficulty": "Fácil",
        "topic": "SARGability",
        "question": (
            "Existe um índice em `Pedidos(DataPedido)`. Qual cláusula `WHERE` é SARGable e permite `Index Seek`?"
        ),
        "options": [
            "`WHERE YEAR(DataPedido) = 2026`",
            "`WHERE CONVERT(VARCHAR(4), DataPedido, 120) = '2026'`",
            "`WHERE DataPedido >= '2026-01-01' AND DataPedido < '2027-01-01'`",
            "`WHERE DATEDIFF(YEAR, DataPedido, '2026-01-01') = 0`",
        ],
        "correct": 2,
        "explanation": (
            "SARGable (*Search ARGument ABLE*) significa deixar a coluna indexada isolada de um lado da comparação. "
            "Aplicar `YEAR()`, `CONVERT()` ou `DATEDIFF()` na coluna impede o SQL Server de navegar pela B-Tree do índice, forçando `Index Scan` ou `Table Scan`. "
            "O intervalo semi-aberto `>= '2026-01-01' AND < '2027-01-01'` funciona inclusive para `DATETIME`/`DATETIME2` sem perder milissegundos!"
        ),
        "interview_tip": "Cite o intervalo semi-aberto (`>=` e `<`) ao invés de `BETWEEN ... 23:59:59`, que falha com precisão de `DATETIME2`.",
    },
    {
        "id": "q-perf-02",
        "category": "sql_perf",
        "difficulty": "Médio",
        "topic": "Índices Clustered vs Nonclustered",
        "question": "Qual afirmação descreve corretamente índices `CLUSTERED` e `NONCLUSTERED` no SQL Server?",
        "options": [
            "Uma tabela pode ter vários índices `CLUSTERED` e apenas um `NONCLUSTERED`.",
            "O índice `CLUSTERED` define a ordem física das páginas de dados da tabela (máximo 1 por tabela); índices `NONCLUSTERED` são estruturas B-Tree separadas que apontam para a chave do clustered (ou RID em heaps).",
            "Chaves primárias (`PRIMARY KEY`) são sempre `NONCLUSTERED` por padrão.",
            "Índices `NONCLUSTERED` nunca ocupam espaço adicional em disco.",
        ],
        "correct": 1,
        "explanation": (
            "No SQL Server, o nível folha do índice `CLUSTERED` É a própria tabela ordenada pela chave (por isso só pode haver 1). "
            "Sem ele, a tabela é um *Heap*. Índices `NONCLUSTERED` mantêm cópia ordenada das colunas-chave + ponteiro (clustering key) para localizar o restante da linha."
        ),
        "interview_tip": "Mencione boas chaves clustered: estreitas, únicas, estáticas e crescentes (ex.: `INT`/`BIGINT IDENTITY`) para evitar fragmentação/page splits.",
    },
    {
        "id": "q-perf-03",
        "category": "sql_perf",
        "difficulty": "Médio",
        "topic": "Key Lookup & Covering Index",
        "question": (
            "No plano de execução você vê um `Index Seek` em `IX_Pedidos_ClienteId` seguido de um `Key Lookup (Clustered)` "
            "com custo de 78% do plano. Como eliminar o `Key Lookup`?"
        ),
        "options": [
            "Trocar `INNER JOIN` por `LEFT JOIN`.",
            "Adicionar as colunas apenas selecionadas (não filtradas/ordenadas) na cláusula `INCLUDE (...)` do índice nonclustered, criando um Covering Index.",
            "Remover a chave primária da tabela.",
            "Adicionar `OPTION (RECOMPILE)` na consulta.",
        ],
        "correct": 1,
        "explanation": (
            "Um `Key Lookup` ocorre quando o índice nonclustered encontra as linhas via Seek, mas precisa voltar ao índice clustered linha por linha para buscar colunas presentes no `SELECT`. "
            "Colocar essas colunas em `INCLUDE (ValorTotal, Status)` armazena-as apenas no nível folha do índice, tornando-o um **Covering Index** e eliminando o Key Lookup."
        ),
        "interview_tip": "Diferencie colunas-chave (usadas em `WHERE`/`JOIN`/`ORDER BY`) de colunas `INCLUDE` (usadas apenas no `SELECT`).",
    },
    {
        "id": "q-perf-04",
        "category": "sql_perf",
        "difficulty": "Médio",
        "topic": "Índice Composto (Ordem das Colunas)",
        "question": (
            "Considere o índice composto `CREATE INDEX IX_Pedidos ON Pedidos (ClienteId, DataPedido)`. "
            "Em qual cenário esse índice tem MENOR chance de fazer um `Index Seek` eficiente?"
        ),
        "options": [
            "`WHERE ClienteId = 10 AND DataPedido >= '2026-01-01'`",
            "`WHERE ClienteId = 10`",
            "`WHERE DataPedido >= '2026-01-01'` (sem filtrar `ClienteId`)",
            "`WHERE ClienteId = 10 ORDER BY DataPedido`",
        ],
        "correct": 2,
        "explanation": (
            "Índices compostos seguem a regra do prefixo à esquerda (*leftmost prefix*): a B-Tree está ordenada primeiro por `ClienteId` e só depois por `DataPedido`. "
            "Filtrar apenas pela 2ª coluna (`DataPedido`) impede o Seek direto e geralmente força um `Index Scan`. "
            "Dica: coloque colunas de igualdade (`=`) antes de colunas de intervalo (`>=`, `BETWEEN`)!"
        ),
        "interview_tip": "Regra de ouro: Equality first, Inequality second, INCLUDE for SELECT columns.",
    },
    {
        "id": "q-perf-05",
        "category": "sql_perf",
        "difficulty": "Difícil",
        "topic": "Conversão Implícita (SARGability)",
        "question": (
            "A coluna `CPF` é `VARCHAR(11)` indexada, mas a aplicação envia parâmetro `NVARCHAR(11)` (padrão de muitos ORMs/.NET). "
            "O que aparece no plano de execução do SQL Server?"
        ),
        "options": [
            "`Index Seek` perfeito porque VARCHAR e NVARCHAR são idênticos.",
            "Aviso de `CONVERT_IMPLICIT` sobre a coluna `CPF`, podendo degradar `Index Seek` para `Index Scan`.",
            "Erro fatal de compilação na query.",
            "Uso automático de Full-Text Search.",
        ],
        "correct": 1,
        "explanation": (
            "Por precedência de tipos do SQL Server, `NVARCHAR` tem precedência maior que `VARCHAR`. "
            "Então o SQL Server converte a COLUNA `CONVERT_IMPLICIT(nvarchar, CPF)` para cada linha — tornando a busca não-SARGable e causando Scan e alto uso de CPU!"
        ),
        "interview_tip": "Esse é um dos casos reais mais comuns em entrevistas de SQL Server + .NET/Java: sempre alinhe o tipo do parâmetro ORM (`SqlDbType.VarChar`) ao tipo da coluna.",
    },
    {
        "id": "q-perf-06",
        "category": "sql_perf",
        "difficulty": "Médio",
        "topic": "Leitura de Plano de Execução",
        "question": "Em um plano de execução real (Actual Execution Plan), quais sinais apontam os maiores gargalos?",
        "options": [
            "Setas muito finas e operadores `Index Seek` com 1 leitura lógica.",
            "Grande discrepância entre *Estimated Number of Rows* e *Actual Number of Rows* (estatísticas desatualizadas/parameter sniffing), `Key Lookup` em alto volume, `Sort/Hash Spill to TempDB` (triângulo amarelo) e alto `Logical Reads`.",
            "Presença de operador `SELECT` no canto esquerdo do plano.",
            "Qualquer uso de `Nested Loops`, mesmo para 5 linhas.",
        ],
        "correct": 1,
        "explanation": (
            "Um entrevistador quer saber o que você olha primeiro: "
            "1) `SET STATISTICS IO, TIME ON` (Logical Reads é a métrica mais confiável); "
            "2) Estimated vs Actual Rows (estatísticas vencidas ou parameter sniffing); "
            "3) Avisos amarelos (Spill to TempDB, Implicit Conversion, Missing Index); "
            "4) Scans inesperados e Key Lookups repetidos."
        ),
        "interview_tip": "Mencione `SET STATISTICS IO, TIME ON` e *Logical Reads* — mostra experiência real de troubleshooting.",
    },
    {
        "id": "q-perf-07",
        "category": "sql_perf",
        "difficulty": "Médio",
        "topic": "Locks e Blocking em OLTP",
        "question": (
            "No isolamento padrão do SQL Server (`READ COMMITTED` sem RCSI), uma transação aberta faz um `UPDATE` em 50.000 linhas de `Pedidos` sem commitar ainda. "
            "O que acontece com consultas `SELECT` concorrentes nessa tabela?"
        ),
        "options": [
            "Leem imediatamente a versão antiga sem bloqueio.",
            "Ficam bloqueadas (*blocking*) aguardando liberação dos Exclusive Locks (`X`), pois `SELECT` solicita Shared Locks (`S`) incompatíveis com `X` (e pode ocorrer Lock Escalation para a tabela toda).",
            "Falham instantaneamente com erro HTTP 409.",
            "Atualizam os registros automaticamente.",
        ],
        "correct": 1,
        "explanation": (
            "No `READ COMMITTED` pessimista, escritores obtêm locks exclusivos (`X`) e leitores precisam de locks compartilhados (`S`), causando *writers block readers*. "
            "Além disso, acima de ~5.000 locks em uma tabela, o SQL Server pode fazer **Lock Escalation** para lock de tabela inteira! "
            "Soluções: transações curtas, updates em lotes (batching), índices adequados e habilitar **RCSI** (versionamento em TempDB)."
        ),
        "interview_tip": "Falar de Lock Escalation (~5.000 locks), batching em updates grandes e RCSI (Read Committed Snapshot Isolation) demonstra nível pleno/sênior.",
    },
    {
        "id": "q-perf-08",
        "category": "sql_perf",
        "difficulty": "Médio",
        "topic": "Deadlocks",
        "question": "O que causa um Deadlock (erro 1205) no SQL Server e qual a melhor estratégia preventiva?",
        "options": [
            "Quando uma consulta demora mais de 30 segundos (Command Timeout).",
            "Dependência cíclica de locks (Sessão A trava recurso 1 e pede recurso 2; Sessão B trava recurso 2 e pede recurso 1). Previne-se acessando tabelas/recursos na mesma ordem, mantendo transações curtas, indexando bem e usando RCSI.",
            "Quando falta espaço em disco no log de transações.",
            "Quando dois usuários executam `SELECT` simultâneos na mesma linha.",
        ],
        "correct": 1,
        "explanation": (
            "No deadlock, o SQL Server detecta o ciclo (~5s) e escolhe uma *deadlock victim* (erro 1205), sofrendo rollback. "
            "Prevenção: 1) acessar objetos sempre na mesma ordem; 2) transações curtas (sem chamadas HTTP dentro da transação!); "
            "3) bons índices (menos linhas/páginas travadas); 4) RCSI; 5) retry na aplicação para erro 1205."
        ),
        "interview_tip": "Destaque: 'Nunca fazer chamada de API externa dentro de uma transação aberta no SQL Server!' — evita bloqueios prolongados e deadlocks.",
    },
    {
        "id": "q-perf-09",
        "category": "sql_perf",
        "difficulty": "Médio",
        "topic": "Riscos do WITH (NOLOCK)",
        "question": "Por que usar `WITH (NOLOCK)` indiscriminadamente em relatórios financeiros é perigoso?",
        "options": [
            "Porque impede o uso de índices.",
            "Porque equivale a `READ UNCOMMITTED`: pode ler dados não commitados (Dirty Read) que depois sofrem rollback, além de duplicar ou pular linhas durante page splits.",
            "Porque gera mais bloqueios de escrita na tabela.",
            "Porque apaga dados temporariamente.",
        ],
        "correct": 1,
        "explanation": (
            "`NOLOCK` ignora locks compartilhados, mas pode ler transações em andamento (sujas) e sofrer anomalias de alocação (ler a mesma linha 2x ou 0x). "
            "Para evitar bloqueio entre leitura e escrita com consistência, use **RCSI** (`READ_COMMITTED_SNAPSHOT ON`) ou **Read Replica** (Availability Groups) para relatórios pesados."
        ),
        "interview_tip": "Nunca diga que `NOLOCK` é 'boas práticas de performance'. Diga que é paliativo perigoso e cite RCSI / Réplica de Leitura.",
    },
    {
        "id": "q-perf-10",
        "category": "sql_perf",
        "difficulty": "Difícil",
        "topic": "Impacto de Consultas Pesadas em OLTP",
        "question": (
            "Um relatório analítico pesado (varrendo milhões de linhas com `GROUP BY` e `ORDER BY`) passa a rodar em horário comercial no banco OLTP de produção. "
            "Quais impactos colaterais ele pode causar nas transações do sistema?"
        ),
        "options": [
            "Apenas o próprio relatório fica lento; o restante do OLTP não sente nada.",
            "Pressão no Buffer Pool (expulsando páginas quentes da memória), contenção no TempDB (spills de Sort/Hash), picos de CPU/I/O, blocking e degradação de latência em toda a aplicação.",
            "Somente aumento do arquivo de backup.",
            "Apenas erro de sintaxe nas outras sessões.",
        ],
        "correct": 1,
        "explanation": (
            "Consultas analíticas no OLTP disputam os mesmos recursos críticos: **Buffer Pool** (derrubando Page Life Expectancy), **CPU**, **I/O de disco**, **TempDB** e **locks**. "
            "Mitigações: otimizar/indexar a consulta, paginação/limitação de janela de datas, executar em **Read-Only Replica** / DW, Resource Governor ou cache/agregações pré-computadas."
        ),
        "interview_tip": "Citar Buffer Pool churn, TempDB contention e isolamento em Read Replica mostra visão arquitetural de produção.",
    },

    # ==================== API INTEGRATION & TROUBLESHOOTING (10) ====================
    {
        "id": "q-api-01",
        "category": "api_integration",
        "difficulty": "Fácil",
        "topic": "Métodos HTTP: PUT vs PATCH",
        "question": "Qual é a diferença semântica principal entre `PUT` e `PATCH` em APIs REST?",
        "options": [
            "`PUT` cria recursos novos; `PATCH` apenas deleta campos.",
            "`PUT` substitui a representação completa do recurso alvo (e é idempotente); `PATCH` aplica uma atualização parcial apenas nos campos enviados.",
            "`PATCH` é sempre seguro (read-only) como o `GET`.",
            "`PUT` não pode enviar body JSON.",
        ],
        "correct": 1,
        "explanation": (
            "`PUT /orders/105` substitui o recurso inteiro pelo payload enviado (repetir o mesmo PUT gera o mesmo estado -> idempotente). "
            "`PATCH /orders/105` altera somente os atributos informados (ex.: `{\"status\": \"PAGO\"}`), sendo mais econômico em payload e evitando sobrescrever campos concorrentes."
        ),
        "interview_tip": "Lembre também a tabela de propriedades HTTP: `GET` (Seguro + Idempotente), `PUT`/`DELETE` (Idempotentes), `POST` (Não-idempotente por padrão).",
    },
    {
        "id": "q-api-02",
        "category": "api_integration",
        "difficulty": "Fácil",
        "topic": "Status Codes: 401 vs 403",
        "question": "Qual a diferença correta entre retornar `401 Unauthorized` e `403 Forbidden`?",
        "options": [
            "`401` significa erro de sintaxe JSON; `403` significa recurso não encontrado.",
            "`401` indica falha de **autenticação** (token ausente, inválido ou expirado — 'quem é você?'); `403` indica falha de **autorização** (usuário autenticado, mas sem permissão/escopo — 'sei quem você é, mas não pode').",
            "`403` pede para o cliente fazer login novamente; `401` bloqueia o IP.",
            "São sinônimos e podem ser trocados livremente.",
        ],
        "correct": 1,
        "explanation": (
            "Apesar do nome histórico `401 Unauthorized`, seu significado RFC é **Unauthenticated** (credencial faltando/inválida/expirada). "
            "`403 Forbidden` significa que a identidade foi validada, mas não possui role/escopo para aquela ação (ex.: token com escopo `orders:read` tentando fazer `DELETE`)."
        ),
        "interview_tip": "No troubleshooting: recebeu `401` -> cheque renovação de token/clock skew/header `Authorization`; recebeu `403` -> cheque escopos OAuth/RBAC/IP allowlist.",
    },
    {
        "id": "q-api-03",
        "category": "api_integration",
        "difficulty": "Médio",
        "topic": "Status Codes: 400 vs 409 vs 422",
        "question": (
            "Em uma API de criação de pedidos, qual mapeamento de códigos HTTP (`400`, `409`, `422`) está mais alinhado às boas práticas?"
        ),
        "options": [
            "400: JSON malformado/sintaxe inválida | 422: JSON válido mas regra/validação de domínio falhou (ex.: valor negativo) | 409: Conflito de estado (ex.: pedido duplicado ou `Idempotency-Key` reutilizada com payload diferente).",
            "400: Erro de banco de dados | 422: Token expirado | 409: Endpoint não existe.",
            "400: Sucesso parcial | 422: Timeout no gateway | 409: Rate limit.",
            "Usar sempre `200 OK` com `{\"erro\": true}` no body.",
        ],
        "correct": 0,
        "explanation": (
            "Distinguir `400 Bad Request` (requisição sintaticamente inválida), `422 Unprocessable Entity` (sintaxe OK, mas dados violam validação/negócio) "
            "e `409 Conflict` (conflito com estado atual do servidor, concorrência otimista ou chave de idempotência divergente) torna o cliente capaz de reagir corretamente sem retentativas cegas."
        ),
        "interview_tip": "Evite o anti-pattern de retornar `200 OK` para erros — quebra monitoramento, proxies, retries e observabilidade.",
    },
    {
        "id": "q-api-04",
        "category": "api_integration",
        "difficulty": "Médio",
        "topic": "Idempotência em Integrações",
        "question": (
            "Seu sistema envia `POST /pagamentos` para um parceiro e recebe **timeout** após 5 segundos. "
            "Você não sabe se o parceiro processou o pagamento ou não. Como evitar cobrança duplicada ao retentar?"
        ),
        "options": [
            "Reenviar o `POST` imediatamente sem nenhuma identificação extra.",
            "Enviar um header único `Idempotency-Key` (ex.: UUID gerado por tentativa lógica de negócio) armazenado no servidor de destino; se o retry chegar com a mesma chave, o servidor devolve o resultado original sem cobrar novamente.",
            "Trocar `POST` por `GET` com os dados na querystring.",
            "Aumentar o timeout para 10 minutos e nunca retentar.",
        ],
        "correct": 1,
        "explanation": (
            "Em integrações distribuídas, timeouts são ambíguos (o pedido pode ter sido commitado no destino e a resposta se perdeu na rede). "
            "A `Idempotency-Key` permite retries seguros em `POST`: o servidor persiste a chave (ex.: constraint `UNIQUE` no SQL Server!) junto com hash do payload e resposta, "
            "devolvendo a mesma resposta no replay ou `409 Conflict` se o payload divergir."
        ),
        "interview_tip": "Conecte SQL Server + API na resposta: 'No banco, garantimos idempotência com índice UNIQUE na coluna IdempotencyKey dentro da transação'.",
    },
    {
        "id": "q-api-05",
        "category": "api_integration",
        "difficulty": "Médio",
        "topic": "Autenticação: OAuth 2.0 / JWT vs API Key",
        "question": "Qual a recomendação correta sobre Autenticação em integrações sistema-a-sistema (M2M)?",
        "options": [
            "Colocar a API Key na URL (`?api_key=...`) para facilitar o debug nos logs de proxy.",
            "Usar OAuth 2.0 `client_credentials` com JWT de curta duração (ex.: 15–60 min) enviado no header `Authorization: Bearer <token>`, com escopos granulares e rotação periódica.",
            "Usar Basic Auth em HTTP sem TLS.",
            "Compartilhar o mesmo token sem expiração entre todos os ambientes (dev, homol, prod).",
        ],
        "correct": 1,
        "explanation": (
            "Para integrações backend-to-backend, o fluxo OAuth 2.0 **Client Credentials** emite access tokens (geralmente JWT) com expiração curta e escopos mínimos (least privilege). "
            "API Keys são válidas para cenários mais simples, mas devem sempre ir no header (`X-API-Key`) sobre HTTPS — nunca na querystring (onde vazam em logs de servidores e proxies)."
        ),
        "interview_tip": "Diferencie `API Key` (identifica a aplicação, geralmente estática) de `OAuth 2.0 Client Credentials` (token temporário + escopos + fácil revogação/rotação).",
    },
    {
        "id": "q-api-06",
        "category": "api_integration",
        "difficulty": "Médio",
        "topic": "Paginação: Offset vs Cursor (Keyset)",
        "question": (
            "Uma integração sincroniza 500.000 pedidos usando `GET /orders?page=4000&limit=100` (Offset/Limit) e está ficando muito lenta e pulando/duplicando registros. "
            "Por quê, e qual a alternativa recomendada?"
        ),
        "options": [
            "Porque JSON não suporta páginas acima de 1000; troque para XML.",
            "Porque `OFFSET` alto obriga o banco a ler e descartar todas as linhas anteriores (piora linearmente) e novas inserções deslocam as páginas. A alternativa é **Paginação por Cursor / Keyset** (`WHERE PedidoId > @lastId ORDER BY PedidoId`).",
            "Porque `limit=100` é pequeno demais; aumente para `limit=500000` de uma vez.",
            "Porque GET não suporta parâmetros de paginação.",
        ],
        "correct": 1,
        "explanation": (
            "Paginação `OFFSET/FETCH` degrada conforme o offset cresce (`OFFSET 400000` lê 400k entradas no índice!) e sofre drift quando registros entram ou saem durante a sincronização. "
            "**Cursor/Keyset pagination** usa `WHERE id > last_seen_id` (Index Seek O(log N) constante!) e evita duplicações/omissões em cargas contínuas."
        ),
        "interview_tip": "Mais uma ponte incrível entre API e SQL Server: Keyset Pagination = `Index Seek` constante no banco!",
    },
    {
        "id": "q-api-07",
        "category": "api_integration",
        "difficulty": "Médio",
        "topic": "Timeouts, Retries & Backoff",
        "question": (
            "Ao consumir uma API externa que começa a responder `503 Service Unavailable` ou `429 Too Many Requests`, "
            "qual estratégia de retentativa evita derrubar ainda mais o serviço parceiro?"
        ),
        "options": [
            "Loop `while True` retentando a cada 10ms infinitamente para todos os códigos de erro (incluindo 400 e 422).",
            "Retentar apenas erros transitórios (`429`, `502`, `503`, `504`, timeout de rede), respeitando header `Retry-After`, com **Exponential Backoff + Jitter**, limite máximo de tentativas e Circuit Breaker.",
            "Retentar apenas quando receber `400 Bad Request` ou `401 Unauthorized`.",
            "Remover o timeout do cliente HTTP para esperar o tempo que for necessário.",
        ],
        "correct": 1,
        "explanation": (
            "Retries imediatos e sincronizados causam *Thundering Herd / Retry Storm* e derrubam o destino. "
            "Boas práticas: 1) nunca retentar `400`/`403`/`404`/`422`; 2) retentar transitórios (`429`/`502`/`503`/`504`/timeouts) usando **Exponential Backoff + Jitter** (ex.: 1s, 2s, 4s + aleatoriedade); "
            "3) respeitar `Retry-After`; 4) definir timeouts (connect + read); 5) usar Circuit Breaker e Dead-Letter Queue (DLQ) após esgotar tentativas."
        ),
        "interview_tip": "Sempre cite: 'Erros 4xx (exceto 429/408) não se resolvem com retry; erros 5xx transitórios pedem Exponential Backoff + Jitter + Idempotência'.",
    },
    {
        "id": "q-api-08",
        "category": "api_integration",
        "difficulty": "Fácil",
        "topic": "Payloads JSON vs XML & Content Negotiation",
        "question": "Qual a função dos headers `Content-Type` e `Accept` em integrações que lidam com JSON e XML?",
        "options": [
            "`Content-Type` informa o formato do payload que está sendo **enviado**; `Accept` informa qual formato o cliente deseja **receber** na resposta.",
            "Ambos servem apenas para autenticação.",
            "`Accept` informa o formato do body enviado; `Content-Type` define a versão do TLS.",
            "Só são necessários em requisições XML; JSON não usa `Content-Type`.",
        ],
        "correct": 0,
        "explanation": (
            "Em integrações com ERPs legados (XML/SOAP) e APIs modernas (JSON/REST), enviar `Content-Type: application/json` ou `application/xml` garante que o servidor faça o parse correto "
            "(evitando `415 Unsupported Media Type` ou `400`), enquanto `Accept` negocia o formato da resposta. Em XML, atenção especial a namespaces, encoding UTF-8 e prevenção contra XXE!"
        ),
        "interview_tip": "Mencionar prevenção contra **XXE** (desabilitar entidades externas ao parsear XML) e contratos via **XSD / JSON Schema (OpenAPI)** é ponto extra.",
    },
    {
        "id": "q-api-09",
        "category": "api_integration",
        "difficulty": "Médio",
        "topic": "Troubleshooting em Produção",
        "question": (
            "Uma integração entre seu ERP e uma API parceira passou a falhar intermitentemente em produção com `504 Gateway Timeout`. "
            "Qual a sequência mais estruturada de troubleshooting?"
        ),
        "options": [
            "Reiniciar o servidor de banco de dados imediatamente sem olhar logs.",
            "Correlacionar logs via `Correlation-Id` / `Request-Id`, verificar latência por etapa (DNS/TLS/connect/TTFB), checar tamanho do payload/paginação e se o destino está sofrendo bloqueio/query lenta, conferir timeouts configurados e taxa de retries.",
            "Trocar todos os métodos HTTP de POST para GET.",
            "Desabilitar a autenticação para testar mais rápido em produção.",
        ],
        "correct": 1,
        "explanation": (
            "`504 Gateway Timeout` significa que um gateway/proxy não recebeu resposta a tempo do upstream. "
            "Investigação metódica: rastrear `X-Correlation-Id`, medir se o gargalo é rede, payload gigante sem paginação ou query lenta/lock no upstream, revisar timeouts (cliente < gateway < upstream) e verificar se um retry storm está amplificando o problema."
        ),
        "interview_tip": "Citar `X-Correlation-Id` / logs estruturados / métricas p95 e p99 mostra maturidade operacional.",
    },
    {
        "id": "q-api-10",
        "category": "api_integration",
        "difficulty": "Médio",
        "topic": "Confiabilidade & Fila / DLQ",
        "question": (
            "Quando uma integração assíncrona falha mesmo após todas as retentativas (ex.: payload com regra rejeitada `422` ou parceiro fora por horas), "
            "qual padrão evita perda de mensagens?"
        ),
        "options": [
            "Descartar silenciosamente a mensagem e retornar `200 OK`.",
            "Encaminhar o evento para uma **Dead-Letter Queue (DLQ)** / tabela de falhas com motivo, payload e `Correlation-Id`, disparar alerta e permitir reprocessamento idempotente após correção.",
            "Manter a thread HTTP presa indefinidamente até o parceiro voltar.",
            "Gravar o erro apenas em `console.log` sem persistência.",
        ],
        "correct": 1,
        "explanation": (
            "A **Dead-Letter Queue (DLQ)** (ou padrão Outbox + tabela de retentativas no SQL Server) isola mensagens venenosas (*poison messages*) para que não travem a fila principal, "
            "preserva o payload para diagnóstico e permite replay seguro (graças à idempotência) depois da correção."
        ),
        "interview_tip": "O padrão **Transactional Outbox** (gravar o registro de negócio + evento na mesma transação do SQL Server e enviar à API via worker) é ouro em entrevistas de integração.",
    },
]


FLASHCARDS: list[dict[str, str]] = [
    {
        "category": "sql_queries",
        "question": "Qual é a ordem lógica de execução de uma consulta SQL?",
        "answer": "FROM / JOIN → WHERE → GROUP BY → HAVING → SELECT (e Window Functions) → DISTINCT → ORDER BY → TOP / OFFSET-FETCH.",
        "tip": "Explica por que aliases do SELECT e funções de janela não podem ser usados no WHERE!",
    },
    {
        "category": "sql_queries",
        "question": "Quando usar CTE vs Tabela Temporária (`#Temp`)?",
        "answer": "CTE: melhora legibilidade, recursão e é usada 1 vez na query. `#Temp`: quando o resultado intermediário é grande, será reutilizado várias vezes ou precisa de índice/estatísticas próprias.",
        "tip": "CTE NÃO é garantia de materialização no SQL Server.",
    },
    {
        "category": "sql_queries",
        "question": "Como evitar armadilhas de `NULL` em consultas?",
        "answer": "1) Use `IS NULL` (nunca `= NULL`); 2) Troque `NOT IN (SELECT ...)` por `NOT EXISTS`; 3) Em `AVG`/`SUM`/`COUNT(col)`, lembre que NULL é ignorado (`ISNULL(col, 0)` se quiser contar como zero); 4) Em `LEFT JOIN`, filtros da tabela direita vão no `ON`, não no `WHERE`.",
        "tip": "Pergunta favorita para filtrar quem conhece SQL na prática.",
    },
    {
        "category": "sql_perf",
        "question": "O que é SARGability e dê 3 exemplos de quebra?",
        "answer": "SARGable = Search Argument Able (permite Index Seek). Quebras clássicas: 1) `YEAR(Data) = 2026` (trocar por `Data >= '2026-01-01' AND Data < '2027-01-01'`); 2) `LIKE '%texto'` (curinga inicial); 3) Conversão implícita `VARCHAR` vs `NVARCHAR` ou `ISNULL(col, '') = 'X'`.",
        "tip": "Regra mental: 'Nunca embrulhe a coluna indexada em função ou cálculo no WHERE'.",
    },
    {
        "category": "sql_perf",
        "question": "Qual a diferença entre Index Seek, Index Scan e Key Lookup?",
        "answer": "Index Seek: navega direto na B-Tree até as chaves desejadas (rápido). Index Scan: percorre todo o índice (caro em tabelas grandes). Key Lookup: Seek no nonclustered que precisa voltar ao clustered para buscar colunas extras — resolvido com `INCLUDE (...)` (Covering Index).",
        "tip": "Mencione `SET STATISTICS IO, TIME ON` para medir Logical Reads antes e depois do ajuste.",
    },
    {
        "category": "sql_perf",
        "question": "Como reduzir bloqueios (blocking/deadlocks) em um SQL Server OLTP?",
        "answer": "1) Transações curtas (jamais chamar API externa dentro de transação); 2) Índices bons (menos linhas bloqueadas); 3) Updates/Deletes em lotes (evita Lock Escalation); 4) Acessar tabelas na mesma ordem; 5) Avaliar RCSI em vez de espalhar `WITH (NOLOCK)`.",
        "tip": "Diferencie `Blocking` (espera temporária) de `Deadlock` (ciclo infinito -> erro 1205).",
    },
    {
        "category": "api_integration",
        "question": "Resumo rápido dos códigos HTTP críticos em entrevistas",
        "answer": "200 OK | 201 Created | 204 No Content | 400 Bad Request (sintaxe) | 401 Unauthorized (não autenticado) | 403 Forbidden (sem permissão) | 404 Not Found | 409 Conflict (estado/duplicidade) | 422 Unprocessable Entity (regra/validação) | 429 Too Many Requests | 500 Internal Error | 502/503/504 (gateway/indisponível/timeout).",
        "tip": "Saiba de cor: 401 vs 403 e 400 vs 409 vs 422.",
    },
    {
        "category": "api_integration",
        "question": "Como garantir resiliência em integrações entre sistemas?",
        "answer": "Timeouts explícitos (connect + read) + Retries apenas em falhas transitórias (429/502/503/504/rede) + Exponential Backoff com Jitter + Respeitar `Retry-After` + `Idempotency-Key` para evitar duplicidade + Circuit Breaker + DLQ/Outbox + `X-Correlation-Id` nos logs.",
        "tip": "Essa resposta cobre 90% das perguntas de arquitetura de integração!",
    },
]


def get_questions(category: str | None = None) -> list[dict[str, Any]]:
    if not category or category == "all":
        # Default full interview exam = 30 interview questions (excludes warmup sql_basics)
        return [q for q in QUESTIONS if q["category"] != "sql_basics"]
    if category == "everything":
        return list(QUESTIONS)
    return [q for q in QUESTIONS if q["category"] == category]
