# 01. SQL Server — Consultas e Otimização

Este guia cobre tudo o que você precisa dominar antes de resolver os desafios do **Lab SQL Server** e responder perguntas técnicas de escrita e leitura de consultas.

---

## 1. Ordem Lógica de Execução de uma Query SQL

Muita gente escreve SQL na ordem sintática (`SELECT ... FROM ... WHERE ...`), mas o SQL Server **avalia** as cláusulas nesta ordem:

```text
1. FROM / JOIN          -> Monta o conjunto base de tabelas
2. WHERE                -> Filtra linhas individuais
3. GROUP BY             -> Agrupa as linhas filtradas
4. HAVING               -> Filtra os grupos já agregados
5. SELECT (+ Window Fn) -> Calcula expressões, aliases e funções OVER()
6. DISTINCT             -> Remove linhas duplicadas
7. ORDER BY             -> Ordena o resultado final
8. TOP / OFFSET-FETCH   -> Recorta a quantidade de linhas retornadas
```

### Por que isso cai em entrevista?
1. **Você não pode usar um alias do `SELECT` no `WHERE`** (o `WHERE` roda no passo 2; o alias nasce no passo 5), mas pode usá-lo no `ORDER BY` (passo 7).
2. **Você não pode colocar `ROW_NUMBER()` no `WHERE`** porque funções de janela só são calculadas no passo 5 (`SELECT`). Solução: envolver em CTE ou subquery e filtrar fora.
3. **Filtro no `WHERE` sobre tabela de `LEFT JOIN` quebra o `LEFT JOIN`** (veja a seguir).

---

## 2. JOINs e Anti-Joins (e a armadilha do `LEFT JOIN`)

| Tipo | Comportamento |
| :--- | :--- |
| `INNER JOIN` | Retorna apenas linhas que existem em **ambas** as tabelas. |
| `LEFT [OUTER] JOIN` | Retorna **todas** as linhas da tabela esquerda + correspondências da direita (ou `NULL` quando não houver). |
| `RIGHT JOIN` | Simétrico ao `LEFT JOIN` (na prática, prefira reescrever como `LEFT JOIN` para legibilidade). |
| `FULL OUTER JOIN` | Retorna tudo dos dois lados, preenchendo com `NULL` o que não casar. |
| `CROSS JOIN` | Produto cartesiano (cada linha de A combinada com cada linha de B). |

### Armadilha clássica: `LEFT JOIN` com filtro no `WHERE`
```sql
-- ERRADO: vira um INNER JOIN disfarçado!
-- Para clientes sem pedido, p.Status é NULL -> NULL = 'PAGO' é UNKNOWN (descartado).
SELECT c.Nome, COUNT(p.PedidoId) AS QtdPagos
FROM Clientes c
LEFT JOIN Pedidos p ON p.ClienteId = c.ClienteId
WHERE p.Status = 'PAGO'
GROUP BY c.Nome;

-- CORRETO: filtro da tabela direita vai no ON!
SELECT c.Nome, COUNT(p.PedidoId) AS QtdPagos
FROM Clientes c
LEFT JOIN Pedidos p
  ON p.ClienteId = c.ClienteId
 AND p.Status = 'PAGO'
GROUP BY c.Nome;
```
> **Atenção ao `COUNT`:** com `LEFT JOIN`, use `COUNT(p.PedidoId)` e **não** `COUNT(*)`. Um cliente sem pedidos ainda aparece em 1 linha com `p.PedidoId = NULL`: `COUNT(*)` retornaria `1`, enquanto `COUNT(p.PedidoId)` retorna `0`!

### Anti-Join (encontrar quem NÃO tem registro na outra tabela)
```sql
-- OPÇÃO 1 (Recomendada): NOT EXISTS
SELECT c.ClienteId, c.Nome
FROM Clientes c
WHERE NOT EXISTS (
    SELECT 1 FROM Pedidos p WHERE p.ClienteId = c.ClienteId
);

-- OPÇÃO 2 (Também segura): LEFT JOIN + IS NULL
SELECT c.ClienteId, c.Nome
FROM Clientes c
LEFT JOIN Pedidos p ON p.ClienteId = c.ClienteId
WHERE p.PedidoId IS NULL;

-- EVITE: NOT IN (armadilha mortal de NULL!)
-- Se existir UM único NULL em Pedidos.ClienteId, a query inteira retorna 0 linhas!
SELECT c.ClienteId, c.Nome
FROM Clientes c
WHERE c.ClienteId NOT IN (SELECT ClienteId FROM Pedidos);
```

---

## 3. CTEs (`WITH`), Subqueries e Tabelas Temporárias

### CTE (Common Table Expression)
```sql
WITH PedidosPagos AS (
    SELECT ClienteId, PedidoId, DataPedido, ValorTotal
    FROM Pedidos
    WHERE Status = 'PAGO'
)
SELECT ClienteId, COUNT(*) AS Qtd, SUM(ValorTotal) AS Total
FROM PedidosPagos
GROUP BY ClienteId;
```

### Mitos e verdades sobre CTE no SQL Server
- **Escopo**: existe apenas para a **única instrução SQL** imediatamente seguinte.
- **Não garante materialização**: o otimizador expande a CTE inline (como uma view temporária). Se você referenciar a mesma CTE pesada 3 vezes na mesma query, o SQL Server pode executar o cálculo 3 vezes!
- **Quando trocar CTE por `#TempTable`?** Quando o conjunto intermediário é grande, será reutilizado várias vezes ou precisa de **índice próprio** e **estatísticas** para o otimizador gerar um plano melhor.
- **CTE vs `@TableVariable`**: variáveis de tabela não mantêm estatísticas detalhadas de distribuição (frequentemente o otimizador estima 1 linha em versões antigas), enquanto `#TempTable` possui estatísticas reais e permite índices não-clusterizados arbitrários.

### Subqueries
- **Não-correlacionada**: roda independente da query externa (ex.: `WHERE PrecoUnitario > (SELECT AVG(PrecoUnitario) FROM Produtos)`).
- **Correlacionada**: referencia coluna da query externa (ex.: média da *própria categoria*). Em grandes volumes, compare com `JOIN` ou Window Function (`AVG() OVER (PARTITION BY Categoria)`).

---

## 4. Funções de Janela (`OVER`)

Funções de janela calculam agregações ou rankings **sem colapsar as linhas** (ao contrário do `GROUP BY`).

### Ranking: `ROW_NUMBER` vs `RANK` vs `DENSE_RANK`
Para valores `[500, 500, 300]`:
- `ROW_NUMBER()` → `1, 2, 3` (sempre único; ótimo para deduplicação e Top-1 por grupo)
- `RANK()` → `1, 1, 3` (empata e pula posição)
- `DENSE_RANK()` → `1, 1, 2` (empata sem pular posição)

### Padrão nº 1 de entrevista: Último pedido de cada cliente (Top-1 por grupo)
```sql
WITH Ultimos AS (
    SELECT
        ClienteId,
        PedidoId,
        DataPedido,
        ValorTotal,
        ROW_NUMBER() OVER (
            PARTITION BY ClienteId
            ORDER BY DataPedido DESC, PedidoId DESC -- desempate determinístico!
        ) AS rn
    FROM Pedidos
)
SELECT ClienteId, PedidoId, DataPedido, ValorTotal
FROM Ultimos
WHERE rn = 1;
```

### Soma Acumulada (Running Total) e `LAG`/`LEAD`
```sql
SELECT
    PedidoId,
    DataPedido,
    ValorTotal,
    SUM(ValorTotal) OVER (
        PARTITION BY ClienteId
        ORDER BY DataPedido ASC, PedidoId ASC
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS AcumuladoCliente,
    LAG(ValorTotal) OVER (
        PARTITION BY ClienteId
        ORDER BY DataPedido ASC, PedidoId ASC
    ) AS ValorPedidoAnterior
FROM Pedidos
WHERE Status = 'PAGO';
```
> **Dica de Ouro para SQL Server:** sempre especifique `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` em acumulados. Sem isso, o padrão SQL é `RANGE`, que força um *Window Spool* em disco no `TempDB`!

---

## 5. Agregações e Tratamento de Nulos (`ISNULL`, `COALESCE`, `NULLIF`)

### `WHERE` vs `HAVING`
- Filtre tudo que **não depende de agregação** no `WHERE` (reduz linhas antes do `GROUP BY` e permite uso de índice).
- Use `HAVING` somente para condições sobre agregados (`HAVING SUM(ValorTotal) > 7000`, `HAVING COUNT(*) > 1`).

### Regras de `NULL` que derrubam candidatos
1. `NULL` significa **desconhecido** (lógica de 3 valores: `TRUE`, `FALSE`, `UNKNOWN`).
2. `col = NULL` e `col <> NULL` resultam em `UNKNOWN`. Use sempre `IS NULL` / `IS NOT NULL`.
3. Aritmética com `NULL` gera `NULL`: `3200 - NULL = NULL`! Sempre proteja colunas anuláveis: `SUM(ValorTotal - ISNULL(Desconto, 0))`.
4. `COUNT(col)`, `SUM(col)` e `AVG(col)` **ignoram `NULL`**. Para `[100, NULL, 200, NULL]`, `AVG(col) = 150`, mas `AVG(ISNULL(col, 0)) = 75`.

### `ISNULL` vs `COALESCE` no SQL Server

| Característica | `ISNULL(a, b)` | `COALESCE(a, b, c, ...)` |
| :--- | :--- | :--- |
| Padrão | Exclusivo T-SQL (SQL Server) | ANSI SQL (portável) |
| Argumentos | Apenas 2 | 2 ou mais |
| Tipo do retorno | Herda tipo e tamanho do **1º argumento** (pode truncar `b`!) | Segue **precedência de tipos** do SQL Server |
| Subquery interna | Avaliada 1 vez | Traduzido para `CASE WHEN ...` (subquery pode rodar **2 vezes**!) |

### `NULLIF(a, b)`
Retorna `NULL` se `a = b`, senão retorna `a`. Uso clássico para evitar **divisão por zero**:
```sql
SELECT ValorPago / NULLIF(Quantidade, 0) AS TicketMedio;
```

### `UNION` vs `UNION ALL`
- `UNION` concatena **e remove duplicatas** (custo de `Sort` ou `Hash Match`).
- `UNION ALL` apenas concatena (muito mais rápido). **Use `UNION ALL` por padrão**, salvo se precisar deduplicar.

---

## Como responder em 30 segundos na entrevista
- *"Quando usar CTE vs `#TempTable`?"* → "Uso CTE para organizar queries complexas e aplicar `ROW_NUMBER()` com clareza; quando o resultado intermediário é volumoso, reutilizado várias vezes ou precisa de índice/estatísticas próprias, prefiro `#TempTable`."
- *"Qual o cuidado com `NULL`?"* → "Nunca usar `= NULL` nem `NOT IN` com subquery anulável (prefiro `NOT EXISTS`), lembrar que aritmética com `NULL` zera a expressão para `NULL` e que `AVG`/`COUNT(col)` ignoram nulos."
