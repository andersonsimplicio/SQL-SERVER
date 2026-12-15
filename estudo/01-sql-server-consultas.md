# 01. SQL Server — Consultas e Otimização (Sincronizado com o Podcast)

> **Como estudar este módulo:** Dê play no podcast **`01-sql-server-consultas.mp3`** (16m55s) acima e acompanhe o texto. Clique nos marcadores **`[🎧 MM:SS]`** para saltar direto para cada explicação do áudio!

---

## Abertura: A Cozinha Fora de Ordem `[🎧 00:00]`

Imagine chegar a um restaurante, fazer seu pedido, e o chef decidir preparar a **sobremesa primeiro**, escolher os pratos de cerâmica e **só no final** tirar o papelzinho do bolso para ler qual era o prato principal! Parece absurdo — mas é exatamente assim que o motor relacional do SQL Server processa suas instruções por baixo dos panos.

Entender essa mecânica encerra a fase de "digitar código e cruzar os dedos" e coloca você no nível de quem projeta queries seguras para entrevistas e produção.

---

## 1. Ordem Sintática vs. Ordem Lógica de Execução `[🎧 01:34]`

Nós escrevemos `SELECT` no topo da query, mas o `SELECT` fica esperando "num limbo" — como o **título de um livro que a editora só lê depois de revisar todos os capítulos** (`[🎧 02:05]`). O motor processa nesta ordem real:

![Ordem Lógica de Execução do SQL e comparação visual entre GROUP BY e Funções de Janela OVER()](./img/02-sql-ordem-logica-window.jpg)

### O Paradoxo Temporal do Alias e do `ROW_NUMBER()` `[🎧 02:49]`
- Criar `ValorTotal AS total` no **`SELECT` (passo 5)** e tentar filtrar `WHERE total > 1000` no **`WHERE` (passo 2)** quebra a query: no passo 2 esse apelido ainda nem nasceu!
- O mesmo vale para **`ROW_NUMBER()`**: funções de janela só existem no passo 5 (`SELECT`). Para filtrar `rn = 1`, precisamos encapsular a consulta em uma **CTE** ou subquery para reiniciar a ordem lógica.

---

## 2. A "Armadilha Invisível" do `LEFT JOIN` `[🎧 03:49]`

O erro mais traiçoeiro em relatórios corporativos acontece quando você busca **todos os clientes** (`LEFT JOIN Pedidos`) e coloca `WHERE p.Status = 'PAGO'`:

![Guia Visual de JOINs em SQL Server: INNER JOIN, LEFT JOIN, Anti-Join e pegadinha WHERE vs ON](./img/01-sql-joins-visual.jpg)

Para clientes sem pedido, `p.Status` chega no `WHERE` como `NULL`. Como `NULL = 'PAGO'` resulta em *UNKNOWN* (falso), o motor elimina esses clientes silenciosamente e transforma seu `LEFT JOIN` em um `INNER JOIN` **sem exibir nenhum erro na tela**!

```sql
-- ✅ CORRETO: filtre a tabela direita dentro da cláusula ON!
SELECT c.ClienteId, c.Nome, COUNT(p.PedidoId) AS QtdPagos
FROM Clientes c
LEFT JOIN Pedidos p
  ON p.ClienteId = c.ClienteId
 AND p.Status = 'PAGO'
GROUP BY c.ClienteId, c.Nome;
```

---

## 3. Anti-Joins e a "Armadilha Mortal" do `NOT IN` `[🎧 05:38]`

Na **Lógica de Três Valores** (*Three-Valued Logic*: `TRUE`, `FALSE`, `UNKNOWN`), perguntar `ClienteId NOT IN (1, 2, NULL)` equivale a:
`ClienteId <> 1 AND ClienteId <> 2 AND ClienteId <> NULL`.

Como `ClienteId <> NULL` é `UNKNOWN`, toda a cadeia `AND` colapsa para `UNKNOWN` e a consulta inteira retorna **zero linhas**!

```sql
-- ✅ SEGUROS CONTRA NULL: NOT EXISTS ou LEFT JOIN + IS NULL
SELECT c.ClienteId, c.Nome
FROM Clientes c
WHERE NOT EXISTS (
    SELECT 1 FROM Pedidos p WHERE p.ClienteId = c.ClienteId
);
```

---

## 4. A Miragem das CTEs (`WITH`), `#TempTable` e o Perigo das `@Variaveis` `[🎧 06:58]`

### CTE (`WITH`): Miragem no Deserto `[🎧 07:23]`
A CTE parece uma tabela sólida no script, mas para o otimizador do SQL Server ela é apenas uma expressão expandida **inline** (como uma view temporária válida só para a instrução seguinte).
- Se você referenciar a mesma CTE pesada **3 vezes** na mesma query, o SQL Server injeta e **recalcula o código 3 vezes**, triturando a CPU!
- Quando precisar reutilizar um resultado intermediário grande ou criar índice próprio, grave em uma **Tabela Temporária (`#TempTable`)** no `TempDB`.

### O Perigo das Variáveis de Tabela (`@Tabela`) `[🎧 08:19]`
Esqueça o mito de que `@tabela` "vive só na RAM e é sempre mais rápida":
- Variáveis de tabela historicamente **não mantêm estatísticas/histogramas** de distribuição — o otimizador chuta que ela tem **1 única linha**!
- Se você despejar **1 milhão de registros** dentro dela, o motor aloca uma fração mínima de memória e o excesso transborda violentamente para o disco (**`TempDB Spill`**).

---

## 5. Funções de Janela (`OVER`), Medalhas e o "Assassino de Discos" `[🎧 09:13]`

Funções de janela analisam os dados **sem colapsar as linhas** (ao contrário do `GROUP BY`).

### Rankings diante de empates `[500, 500, 300]` — Analogia das Medalhas `[🎧 09:37]`
- **`ROW_NUMBER()`** → `1, 2, 3` (sequencial único; padrão nº 1 em entrevistas para deduplicação e pegar o último pedido do cliente).
- **`RANK()`** → `1, 1, 3` (*"a medalha de prata não existe porque tivemos dois ouros"*).
- **`DENSE_RANK()`** → `1, 1, 2` (empata sem pular a numeração seguinte).

```sql
WITH Ultimos AS (
    SELECT ClienteId, PedidoId, DataPedido, ValorTotal,
           ROW_NUMBER() OVER (
               PARTITION BY ClienteId
               ORDER BY DataPedido DESC, PedidoId DESC
           ) AS rn
    FROM Pedidos
)
SELECT ClienteId, PedidoId, DataPedido, ValorTotal
FROM Ultimos
WHERE rn = 1;
```

### "O Assassino de Discos" em *Running Totals*: `ROWS` vs. `RANGE` `[🎧 10:25]`
Ao calcular somas acumuladas com `SUM(ValorTotal) OVER (ORDER BY DataPedido)`, se você omitir o frame, o SQL Server aplica o padrão ANSI **`RANGE`**, que precisa fazer leituras antecipadas para empatar valores iguais — gerando um operador **`Window Spool`** gravado diretamente no disco!

```sql
-- ✅ DICA DE OURO: especifique ROWS explicitamente para evitar Window Spool em disco!
SELECT PedidoId, DataPedido, ValorTotal,
       SUM(ValorTotal) OVER (
           ORDER BY DataPedido ASC, PedidoId ASC
           ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
       ) AS TotalAcumulado
FROM Pedidos
WHERE ClienteId = 1 AND Status = 'PAGO';
```

---

## 6. O "Fantasma" do `NULL`: `ISNULL`, `COALESCE`, `AVG` e `NULLIF` `[🎧 11:31]`

- **Aritmética destrutiva (`[🎧 11:53]`):** `3200 - NULL = NULL` (*"o desconhecido engole a certeza"*).
- **`ISNULL` vs. `COALESCE` — Analogia do Sapato e os Dedos do Pé (`[🎧 12:24]`):**
  - **`ISNULL(a, b)`** (T-SQL, 2 argumentos): herda o tipo/tamanho **exclusivamente do 1º argumento**. Se a coluna tiver `VARCHAR(3)` e o substituto tiver **10 caracteres**, o motor arranca silenciosamente os 7 caracteres finais (*"calçar um sapato cortando fora os próprios dedos do pé"*).
  - **`COALESCE(a, b, ...)`** (ANSI, N argumentos): segue precedência de tipos e não trunca, mas vira **`CASE WHEN`** internamente — se você passar uma subquery dentro dele, ela pode ser executada **2 vezes**!
- **Agregações ignoram `NULL` (`[🎧 13:26]`):** para `[100, NULL, 200, NULL]`, a soma é `300` dividida por `2` → **`AVG = 150`** (e não `75`!). Se quiser tratar nulo como zero na média, use `AVG(ISNULL(Desconto, 0))`.
- **`NULLIF` contra Divisão por Zero (`[🎧 13:55]`):** `Valor / NULLIF(Divisor, 0)` transforma `0` em `NULL` e evita erro fatal que abortaria o processamento.

---

## 7. `UNION` vs. `UNION ALL` `[🎧 14:19]`

- **`UNION`** remove duplicatas rodando uma ordenação gigante (`Sort`) ou `Hash Match` pesado em memória/CPU.
- **`UNION ALL`** apenas empilha os blocos sem inspecionar. **Regra de ouro:** padronize `UNION ALL` e só use `UNION` quando a deduplicação for realmente obrigatória.

---

## Encerramento & O Paradoxo Final do Episódio `[🎧 15:05]`

> **Paradoxo deixado pelos apresentadores `[🎧 15:35]`:** *"Se na lógica de três valores um `NULL` nunca é igual a outro `NULL`, por que o `GROUP BY` (Passo 3) varre todos os registros `NULL` e os junta em um único balde?"*
>
> **Resposta técnica para brilhar na entrevista:** O padrão ANSI SQL define propositalmente duas semânticas diferentes: para **comparação (`=` no `WHERE`/`JOIN`)**, `NULL = NULL` é `UNKNOWN`; já para **agrupamento/distinção (`GROUP BY`, `DISTINCT`, `UNION`, `PARTITION BY`)**, o SQL aplica a regra *"not distinct from"* — tratando todos os `NULL`s como pertencentes à mesma categoria ("valor ausente") para que você consiga quantificar quantos registros estão sem preenchimento!

**Próximo passo:** pratique os desafios **1 a 7** e **9 a 11** na **Trilha 2 (Entrevista)** do **Lab SQL Server**!
