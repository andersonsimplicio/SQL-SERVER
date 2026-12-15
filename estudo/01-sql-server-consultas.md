# 01. SQL Server — Consultas Intermediárias e Avançadas

Agora que você relembrou `SELECT`, `WHERE`, `NULL`, `GROUP BY`, `HAVING` e `JOIN` no **Módulo 0**, vamos construir as habilidades intermediárias e avançadas que mais caem em entrevistas de SQL Server: **ordem lógica**, **armadilhas de `LEFT JOIN`/`NULL`**, **Subqueries**, **CTEs (`WITH`)** e **Funções de Janela (`OVER`)**.

---

## 1. A Ordem Lógica de Execução (o segredo para entender qualquer erro SQL)

Nós escrevemos `SELECT` no começo, mas o SQL Server **processa** a query nesta ordem:

```text
1. FROM / JOIN          -> Junta as tabelas
2. WHERE                -> Filtra linhas individuais
3. GROUP BY             -> Separa em grupos ("pilhas")
4. HAVING               -> Filtra grupos já somados/contados
5. SELECT (+ Window Fn) -> Calcula colunas, aliases e ROW_NUMBER() / SUM() OVER()
6. DISTINCT             -> Remove duplicatas
7. ORDER BY             -> Ordena o resultado final
8. TOP / OFFSET-FETCH   -> Limita quantas linhas devolver
```

### 3 consequências práticas que caem em entrevista
1. **Alias criado no `SELECT` não existe no `WHERE`** (o `WHERE` roda no passo 2; o alias nasce no passo 5), mas funciona no `ORDER BY` (passo 7).
2. **`ROW_NUMBER()` não pode ir no `WHERE`** (nasce no passo 5). Para filtrar `rn = 1`, embrulhamos a query em uma **CTE** ou subquery e filtramos fora!
3. **Filtro da tabela direita no `WHERE` destrói o `LEFT JOIN`** (veja a seguir).

---

## 2. `LEFT JOIN` sem Armadilhas e Anti-Join Seguro

### O erro mais comum de `LEFT JOIN`
Suponha que queremos **todos os clientes** e quantos pedidos **`PAGO`** cada um fez (mostrando `0` para quem não tem pedido pago):

```sql
-- ERRADO: o WHERE roda DEPOIS do LEFT JOIN.
-- Para clientes sem pedido, p.Status é NULL -> NULL = 'PAGO' é falso -> o cliente some!
SELECT c.Nome, COUNT(p.PedidoId) AS QtdPagos
FROM Clientes c
LEFT JOIN Pedidos p ON p.ClienteId = c.ClienteId
WHERE p.Status = 'PAGO'
GROUP BY c.Nome;

-- CORRETO: coloque a condição da tabela direita dentro do ON!
SELECT c.Nome, COUNT(p.PedidoId) AS QtdPagos
FROM Clientes c
LEFT JOIN Pedidos p
  ON p.ClienteId = c.ClienteId
 AND p.Status = 'PAGO'
GROUP BY c.Nome;
```

### Anti-Join: como encontrar quem NÃO está na outra tabela
Pergunta clássica: *"Liste os clientes que nunca fizeram pedido."*

```sql
-- JEITO SEGURO 1: LEFT JOIN + IS NULL
SELECT c.ClienteId, c.Nome
FROM Clientes c
LEFT JOIN Pedidos p ON p.ClienteId = c.ClienteId
WHERE p.PedidoId IS NULL;

-- JEITO SEGURO 2: NOT EXISTS
SELECT c.ClienteId, c.Nome
FROM Clientes c
WHERE NOT EXISTS (
    SELECT 1 FROM Pedidos p WHERE p.ClienteId = c.ClienteId
);

-- ARMADILHA PARA EVITAR: NOT IN (SELECT ...)
-- Se a subquery retornar UM único NULL, a consulta inteira devolve 0 linhas!
```

---

## 3. Subqueries → CTEs (`WITH`) → Tabelas Temporárias (`#Temp`)

### Começando pela Subquery ("uma consulta dentro da outra")
Pense em uma subquery quando você precisa descobrir um número primeiro e usá-lo como filtro:
```sql
-- Exemplo: produtos com preço acima da média geral
SELECT ProdutoId, Nome, PrecoUnitario
FROM Produtos
WHERE PrecoUnitario > (SELECT AVG(PrecoUnitario) FROM Produtos);
```
Se a subquery depender de uma coluna da tabela externa (ex.: média **da mesma categoria**), ela se chama **Subquery Correlacionada**:
```sql
SELECT p.ProdutoId, p.Nome, p.Categoria, p.PrecoUnitario
FROM Produtos p
WHERE p.PrecoUnitario > (
    SELECT AVG(p2.PrecoUnitario)
    FROM Produtos p2
    WHERE p2.Categoria = p.Categoria
);
```

### Evoluindo para CTE (`WITH`) — "dar um nome temporário para organizar o raciocínio"
Quando a query começa a ter subqueries dentro de subqueries, fica difícil de ler. A **CTE** (*Common Table Expression*) resolve isso criando etapas nomeadas no topo:

```sql
WITH PedidosPagos AS (
    SELECT ClienteId, PedidoId, ValorTotal
    FROM Pedidos
    WHERE Status = 'PAGO'
)
SELECT ClienteId, COUNT(*) AS Qtd, SUM(ValorTotal) AS Total
FROM PedidosPagos
GROUP BY ClienteId;
```

### O que o entrevistador pergunta sobre CTE vs `#TempTable`?
- **CTE**: existe apenas para a **única instrução** logo abaixo dela. Melhora legibilidade e permite recursão (árvores/hierarquias), mas **não cria tabela em disco automaticamente** — o SQL Server a expande inline.
- **`#TempTable`**: use quando o resultado intermediário for grande, for reutilizado várias vezes em passos seguintes ou precisar de **índice próprio e estatísticas** para melhorar a performance.

---

## 4. Funções de Janela (`OVER`) — Explicadas de Forma Visual

### A diferença fundamental entre `GROUP BY` e `OVER()`
- **`GROUP BY` esmaga as linhas**: se o cliente 1 tem 4 pedidos, vira **1 linha** só com o total.
- **Função de Janela (`OVER`) mantém TODAS as 4 linhas**, mas adiciona uma coluna extra calculada olhando para a "janela" (grupo) daquela linha!

```sql
SELECT PedidoId,
       ClienteId,
       ValorTotal,
       SUM(ValorTotal) OVER (PARTITION BY ClienteId) AS TotalDoCliente
FROM Pedidos
WHERE Status = 'PAGO';
```
*(Leia `PARTITION BY ClienteId` como "calcule a soma separadamente por cliente, sem colapsar as linhas!")*

### Ranking: `ROW_NUMBER()` vs `RANK()` vs `DENSE_RANK()`
Para os valores empatados `[500, 500, 300]`:
- `ROW_NUMBER()` → `1, 2, 3` (numeração sempre única — ideal para deduplicação e Top-1 por cliente).
- `RANK()` → `1, 1, 3` (empata e pula o número 2).
- `DENSE_RANK()` → `1, 1, 2` (empata sem pular números).

### Padrão nº 1 de Entrevista: "Último pedido de cada cliente" (`CTE + ROW_NUMBER`)
Passo 1: numerar os pedidos de cada cliente do mais recente (`rn = 1`) para o mais antigo.
Passo 2: filtrar `WHERE rn = 1` fora da CTE!

```sql
WITH Ranked AS (
    SELECT ClienteId, PedidoId, DataPedido, ValorTotal,
           ROW_NUMBER() OVER (
               PARTITION BY ClienteId
               ORDER BY DataPedido DESC, PedidoId DESC -- desempate determinístico
           ) AS rn
    FROM Pedidos
)
SELECT ClienteId, PedidoId, DataPedido, ValorTotal
FROM Ranked
WHERE rn = 1;
```

### Soma Acumulada (Running Total) e `LAG`/`LEAD`
```sql
SELECT PedidoId,
       DataPedido,
       ValorTotal,
       SUM(ValorTotal) OVER (
           ORDER BY DataPedido ASC, PedidoId ASC
           ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
       ) AS TotalAcumulado,
       LAG(ValorTotal) OVER (ORDER BY DataPedido ASC, PedidoId ASC) AS PedidoAnterior
FROM Pedidos
WHERE ClienteId = 1 AND Status = 'PAGO';
```
> **Dica de SQL Server Sênior:** Sempre escreva `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`. Sem `ROWS`, o padrão SQL é `RANGE`, que costuma criar *Window Spool* em disco no `TempDB`!

---

## 5. Aprofundando em `NULL` (`ISNULL` vs `COALESCE` vs `NULLIF`) e `UNION`

| Função | Como funciona no SQL Server | Ponto de atenção na entrevista |
| :--- | :--- | :--- |
| `ISNULL(a, b)` | T-SQL, aceita **2 argumentos** | O resultado herda o **tipo/tamanho do 1º argumento** (se `a` for `VARCHAR(3)`, trunca `b`!). |
| `COALESCE(a, b, c)` | Padrão ANSI, aceita **N argumentos** | Usa precedência de tipos; vira `CASE` internamente (subquery dentro dele pode rodar **2 vezes**). |
| `NULLIF(a, b)` | Devolve `NULL` se `a = b`, senão `a` | Excelente para evitar divisão por zero: `Valor / NULLIF(Qtd, 0)`. |

- **`UNION` vs `UNION ALL`**: `UNION` elimina duplicatas (fazendo `Sort`/`Hash` caro); **`UNION ALL`** apenas empilha os resultados e é muito mais rápido. Use `UNION ALL` por padrão!

---

## Próximo Passo Prático
Vá ao **Lab SQL Server** e resolva os desafios **1 a 7** e **9 a 11** (Trilha Entrevista) — cada um pratica exatamente um bloco deste módulo!
