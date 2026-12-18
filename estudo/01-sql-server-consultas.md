# 01. SQL Server — Consultas e Otimização (Sincronizado com o Podcast)

> **Como estudar este módulo:** Dê play no podcast **`01-sql-server-consultas.mp3`** (16m55s) acima e acompanhe o texto. Clique em qualquer marcador **`[🎧 MM:SS]`** para saltar direto para a explicação correspondente no áudio!

---

## Abertura: A Cozinha Fora de Ordem `[🎧 00:00]`

Imagine chegar a um restaurante, fazer seu pedido e o chef decidir preparar a **sobremesa primeiro**, escolher os pratos de cerâmica onde a comida será servida e **só no final** tirar o papelzinho do bolso para ler qual era o prato principal! Parece absurdo — mas é exatamente assim que o motor relacional do SQL Server processa suas instruções por baixo dos panos.

- **Fim do "digitar e cruzar os dedos" `[🎧 00:56]`:** dominar como o motor realmente pensa é o atalho para **deixar de apagar incêndio de performance em produção** `[🎧 01:07]`.
- **SQL é uma linguagem declarativa `[🎧 01:13]`:** nós pedimos o resultado final desejado, mas não ditamos o passo a passo de como chegar lá. Por isso, quando um relatório vem errado ou demora uma eternidade, precisamos olhar a verdadeira lista de tarefas da cozinha: a **Ordem Lógica de Execução**.

---

## 1. Ordem Sintática vs. Ordem Lógica de Execução `[🎧 01:34]`

Escrevemos `SELECT` na primeira linha, mas o `SELECT` fica aguardando **"num limbo"** — como o **título de um livro que a editora só lê depois de revisar todos os capítulos** `[🎧 02:05]`. O motor precisa primeiro construir o **universo matemático** sobre o qual vai trabalhar `[🎧 02:12]`:

1. **`FROM` e `JOIN` `[🎧 02:18]`:** carrega as tabelas e monta o produto cartesiano / relacionamentos iniciais.
2. **`WHERE` `[🎧 02:31]`:** filtra as linhas brutas uma a uma sobre essa fundação.
3. **`GROUP BY` `[🎧 02:36]`:** consolida as linhas em grupos.
4. **`HAVING` `[🎧 02:40]`:** filtra os blocos já agregados.
5. **`SELECT` (e Funções de Janela) `[🎧 02:45]`:** só agora o motor avalia expressões, aliases e `OVER()`, seguido por `ORDER BY` e `TOP`/`OFFSET`.

![Ordem Lógica de Execução do SQL e comparação visual entre GROUP BY e Funções de Janela OVER()](./img/02-sql-ordem-logica-window.jpg)

### O Paradoxo Temporal do Alias e do `ROW_NUMBER()` `[🎧 02:49]`

A temporalidade define o que é visível para o motor em cada etapa — essa é uma das armadilhas que mais reprovam em testes técnicos `[🎧 03:14]`:

- **Alias no `WHERE` quebra a query `[🎧 02:53]`:** se você cria `ValorTotal AS total` no **`SELECT` (passo 5)** e tenta usar `WHERE total > 1000` no **`WHERE` (passo 2)**, o banco reclama que `total` não existe porque o **"batismo do alias"** só acontece no passo 5 `[🎧 03:09]`.
- **`ROW_NUMBER()` direto no `WHERE` dá erro imediato `[🎧 03:22]`:** funções de janela operam sobre o conjunto já filtrado e agrupado, então só são calculadas na fase do `SELECT`. Para filtrar `rn = 1`, precisamos encapsular o cálculo em uma **CTE** ou subconsulta para **forçar a ordem de execução a reiniciar** `[🎧 03:39]`.

---

## 2. A "Armadilha Invisível" do `LEFT JOIN` `[🎧 04:04]`

Se o passo 2 (`WHERE`) atua de forma tão agressiva logo após o passo 1 (`FROM`/`JOIN`), um filtro mal posicionado pode **destruir os relacionamentos recém-montados** — gerando **relatórios financeiros corrompidos de forma silenciosa**, sem exibir nenhum erro na tela `[🎧 04:11]`!

![Guia Visual de JOINs em SQL Server: INNER JOIN, LEFT JOIN, Anti-Join e pegadinha WHERE vs ON](./img/01-sql-joins-visual.jpg)

### O que acontece nos bastidores `[🎧 04:46]`

Suponha que você queira listar **todos os clientes** (tenham pedido ou não), mostrando apenas os pedidos com `Status = 'PAGO'`:

1. No **passo 1 (`LEFT JOIN`)**, o motor traz o cliente sem pedido e **injeta `NULL`** na coluna `p.Status` `[🎧 05:00]`.
2. Se você colocou `WHERE p.Status = 'PAGO'`, no **passo 2** o banco pergunta: *"`NULL` é igual a `'PAGO'`?"* `[🎧 05:05]`.
3. O resultado é **`UNKNOWN` (desconhecido)** — a linha inteira é **exterminada** do resultado final `[🎧 05:11]`! Seu `LEFT JOIN` virou silenciosamente um **`INNER JOIN`** e clientes inteiros evaporaram sem nenhum alerta `[🎧 05:18]`.

```sql
-- ❌ ARMADILHA INVISÍVEL: o WHERE descarta os NULLs e transforma LEFT JOIN em INNER JOIN
SELECT c.ClienteId, c.Nome, COUNT(p.PedidoId) AS QtdPagos
FROM Clientes c
LEFT JOIN Pedidos p ON p.ClienteId = c.ClienteId
WHERE p.Status = 'PAGO'
GROUP BY c.ClienteId, c.Nome;

-- ✅ SOLUÇÃO ESTRUTURAL: filtre a tabela direita dentro da cláusula ON! [🎧 05:27]
SELECT c.ClienteId, c.Nome, COUNT(p.PedidoId) AS QtdPagos
FROM Clientes c
LEFT JOIN Pedidos p
  ON p.ClienteId = c.ClienteId
 AND p.Status = 'PAGO'
GROUP BY c.ClienteId, c.Nome;
```

---

## 3. Anti-Joins e a "Armadilha Mortal" do `NOT IN` `[🎧 05:38]`

Quando queremos encontrar quem **não tem registro** na outra tabela (*Anti-Join*), usar `NOT IN (SELECT ...)` é uma **armadilha mortal** `[🎧 05:50]` por causa da **Lógica de Três Valores** (*Three-Valued Logic*: `TRUE`, `FALSE`, `UNKNOWN`) `[🎧 06:04]`.

Veja como o SQL Server expande `ClienteId NOT IN (1, 2, NULL)` `[🎧 06:08]`:

```text
ClienteId <> 1  AND  ClienteId <> 2  AND  ClienteId <> NULL (UNKNOWN)
```

Como toda a cadeia está conectada por `AND`, **um único `NULL` dentro da subquery colapsa a corrente inteira para `UNKNOWN`** `[🎧 06:23]`! A consulta está sintaticamente perfeita, não mostra erro, mas **aniquila a operação e retorna 0 linhas** `[🎧 06:37]`.

```sql
-- ✅ RECOMENDAÇÃO SEGURA CONTRA NULL: NOT EXISTS (ou LEFT JOIN + IS NULL) [🎧 06:46]
SELECT c.ClienteId, c.Nome
FROM Clientes c
WHERE NOT EXISTS (
    SELECT 1
    FROM Pedidos p
    WHERE p.ClienteId = c.ClienteId
);
```

---

## 4. A Miragem das CTEs (`WITH`), `#TempTable` e o Perigo das `@Variaveis` `[🎧 06:58]`

### CTE (`WITH`): Miragem no Deserto `[🎧 07:05]`

Visualmente, CTEs são excelentes para quebrar monólitos gigantes de código em blocos elegantes e legíveis `[🎧 07:10]`. O mito perigoso é achar que a CTE cria uma tabela real na memória `[🎧 07:18]`:

- Para o otimizador do SQL Server, a CTE é uma **miragem no deserto** `[🎧 07:24]` — uma **expansão inline** `[🎧 07:40]`. Toda vez que a query aponta para ela, o motor recria o cálculo do zero.
- Se você referenciar uma CTE pesada **3 vezes** na mesma consulta, o SQL Server injeta o código dela **3 vezes na árvore de execução**, triturando a CPU `[🎧 07:45]`.
- **Quando trocar para `#TempTable` `[🎧 08:00]`:** gravar o resultado intermediário fisicamente no disco do `TempDB` compensa muito — você **salva a CPU** `[🎧 08:17]`, pode criar índices próprios e o otimizador conta com **estatísticas e histogramas precisos** `[🎧 08:38]`.

### O Perigo das Variáveis de Tabela (`@Tabela`) `[🎧 08:19]`

Esqueça o mito de que `@tabela` *"vive só na RAM e é sempre mais rápida"* — esse mito já derrubou muitos sistemas críticos `[🎧 08:27]`:

- O calcanhar de Aquiles da `@tabela` é a **ausência de estatísticas detalhadas** `[🎧 08:32]`. Historicamente, o motor olha para ela e **estima apenas 1 única linha** `[🎧 08:42]`!
- Se você despejar **1 milhão de registros** dentro dela, o motor gera um plano pensado para 1 linha e aloca uma **mixaria de RAM** `[🎧 08:52]`. Na execução real, tudo transborda violentamente para o disco (**`TempDB Spill`**), destruindo o tempo de resposta da aplicação `[🎧 09:03]`.

![Comparação entre CTE (expansão inline), #TempTable (estatísticas reais) e @VariavelTabela (TempDB Spill), mais RANGE vs. ROWS (Window Spool em disco)](./img/01-sql-cte-temp-var-window.jpg)

---

## 5. Funções de Janela (`OVER`), Medalhas e o "Assassino de Discos" `[🎧 09:13]`

Funções de janela (`OVER()`) mudaram o jogo da análise de dados: permitem calcular agregações pesadas **sem perder a individualidade de cada linha** (ao contrário do `GROUP BY`, que esmaga linhas em grupos) `[🎧 09:28]`.

### Rankings diante de empates `[500, 500, 300]` — Analogia das Medalhas `[🎧 09:37]`

| Função | Resultado para `[500, 500, 300]` | Comportamento destacado no Podcast |
| :--- | :---: | :--- |
| **`ROW_NUMBER()`** | `1, 2, 3` | Não perdoa empates (atribuição única); **padrão nº 1 em entrevistas** para pegar último pedido do cliente ou deduplicar dados `[🎧 09:45]` |
| **`RANK()`** | `1, 1, 3` | Aceita o empate, mas pune o salto lógico: *"a medalha de prata não existe porque tivemos dois ouros"* `[🎧 10:02]` |
| **`DENSE_RANK()`** | `1, 1, 2` | Mantém o empate no topo e entrega posição `2` ao próximo, garantindo continuidade `[🎧 10:17]` |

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

### "O Assassino de Discos" em *Running Totals*: `RANGE` vs. `ROWS` `[🎧 10:25]`

Ao calcular somas acumuladas (*Running Totals*) com `SUM(ValorTotal) OVER (ORDER BY DataPedido)`, se você **omitir** a cláusula de frame:

- O SQL Server assume o padrão ANSI **`RANGE`** `[🎧 10:48]`, que exige que valores empatados no critério de ordenação exibam o mesmo total acumulado.
- Para cumprir isso, o motor não pode simplesmente ir somando linha a linha — ele faz **leituras antecipadas** das próximas linhas `[🎧 11:02]`, abandona a memória rápida e cria um **`Window Spool` gravado diretamente no disco rígido** `[🎧 11:17]` — martelando o disco sem nenhum erro na tela!

```sql
-- ✅ DICA DE OURO: declare ROWS explicitamente para somar em memória sem Window Spool! [🎧 10:37]
SELECT PedidoId, DataPedido, ValorTotal,
       SUM(ValorTotal) OVER (
           ORDER BY DataPedido ASC, PedidoId ASC
           ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
       ) AS TotalAcumulado
FROM Pedidos
WHERE ClienteId = 1 AND Status = 'PAGO';
```

---

## 6. O "Fantasma" do `NULL`: `ISNULL`, `COALESCE`, `AVG`, `NULLIF` e `UNION` `[🎧 11:31]`

Na lógica de três valores, `NULL` é a **falta completa de conhecimento** — nunca `0` nem string vazia `[🎧 11:44]`. Na **aritmética destrutiva**, *"o desconhecido engole a certeza"*: `3200 - NULL = NULL` `[🎧 11:53]`.

![Armadilhas de consultas SQL Server: NOT IN com NULL, ISNULL vs. COALESCE, AVG ignorando NULL, NULLIF contra divisão por zero e UNION vs. UNION ALL](./img/01-sql-null-isnull-coalesce-union.jpg)

### `ISNULL` vs. `COALESCE` — A Analogia do Sapato `[🎧 12:05]`

- **`ISNULL(a, b)` `[🎧 12:14]`:** exclusivo do SQL Server (T-SQL), aceita apenas **2 argumentos** e **herda a tipagem puramente do 1º argumento**. Se a coluna for `VARCHAR(3)` e o substituto tiver **10 caracteres**, o motor arranca silenciosamente as 7 letras finais — mutila o dado sem aviso, como *"calçar um sapato cortando fora os próprios dedos do pé"* `[🎧 12:54]`.
- **`COALESCE(a, b, ...)` `[🎧 12:18]` `[🎧 13:02]`:** padrão ANSI, aceita vários argumentos e segue hierarquia rigorosa de tipos sem truncar. **Pegadinha:** por baixo dos panos vira **`CASE WHEN`**, podendo executar uma subquery interna **2 vezes** (uma para checar se é `NULL` e outra para retornar o valor) `[🎧 13:10]`.

### `AVG` com `NULL` e `NULLIF` contra Divisão por Zero `[🎧 13:26]`

- **Agregações ignoram `NULL`:** para `[100, NULL, 200, NULL]`, a soma é `300` dividida por **2 registros válidos** → **`AVG = 150`** (e não `75`!). É a mesma lógica da diferença entre `COUNT(*)` e `COUNT(coluna)` `[🎧 13:46]` — detalhe que muda completamente um dashboard gerencial. Para tratar nulo como zero na média, use `AVG(ISNULL(Desconto, 0))`.
- **`NULLIF` contra Divisão por Zero `[🎧 13:55]`:** envelopar o divisor em `Valor / NULLIF(Divisor, 0)` converte `0` em `NULL`; como matemática com `NULL` retorna `NULL`, a query devolve `NULL` de forma limpa em vez de abortar todo o processamento com erro fatal `[🎧 14:11]`.

### `UNION` vs. `UNION ALL` `[🎧 14:19]`

- **`UNION`:** carrega embutida uma limpeza caríssima de duplicatas — o plano de execução injeta um **`Sort` gigante** ou **`Hash Match` pesado** na memória/CPU só para garantir linhas únicas `[🎧 14:30]`.
- **`UNION ALL`:** apenas anexa os blocos um embaixo do outro sem inspecionar nada `[🎧 14:54]`. **Regra de ouro `[🎧 14:51]`:** padronize sempre `UNION ALL` e só use `UNION` quando remover duplicatas for exigência inegociável do negócio.

---

## Encerramento & O Paradoxo Final do Episódio `[🎧 15:05]`

A verdadeira especialização não é decorar sintaxe de manual — é ter **discernimento** para desenhar soluções com intenção, entendendo o hardware subjacente `[🎧 15:13]`.

> **Paradoxo deixado pelos apresentadores `[🎧 15:35]`:** *"Se na lógica de três valores um `NULL` nunca é matematicamente igual a outro `NULL`, por que o `GROUP BY` (Passo 3) varre silenciosamente todos os registros `NULL` da tabela e agrupa todos eles num único e mesmo balde?"* `[🎧 16:00]`
>
> **Resposta técnica para brilhar na entrevista:** O padrão ANSI SQL define propositalmente duas semânticas distintas: para **comparação (`=` no `WHERE`/`JOIN`)**, `NULL = NULL` resulta em `UNKNOWN`; já para **agrupamento e distinção (`GROUP BY`, `DISTINCT`, `UNION`, `PARTITION BY`)**, o SQL aplica a regra *"not distinct from"* — tratando todos os `NULL`s como pertencentes à mesma categoria ("valor ausente") para que você consiga quantificar quantos registros estão sem preenchimento!

**Próximo passo:** pratique os desafios **1 a 7** e **9 a 11** na **Trilha 2 (Entrevista)** do **Lab SQL Server**!
