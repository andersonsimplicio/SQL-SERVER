# 02. SQL Server — Performance, Planos de Execução, Índices e Locks

Este guia prepara você para perguntas de nível pleno/sênior sobre tuning, leitura de planos, SARGability, bloqueios e saúde de ambientes transacionais (OLTP).

---

## 1. Leitura de Planos de Execução (Execution Plans)

O plano de execução é o "mapa" que o otimizador baseado em custo (Cost-Based Optimizer) montou para executar sua query.

### Como ler na prática
1. **Fluxo de dados**: leia da **direita para a esquerda** e de cima para baixo (cada operador entrega linhas ao operador à esquerda).
2. **Espessura das setas**: setas grossas indicam grande volume de linhas trafegando entre operadores.
3. **Estimated vs Actual Plan**: sempre prefira o **Actual Execution Plan** junto com:
   ```sql
   SET STATISTICS IO, TIME ON;
   ```
   A métrica mais confiável para comparar otimizações é **`Logical Reads`** (quantidade de páginas de 8 KB lidas do Buffer Pool). Menos *logical reads* = menos CPU, menos I/O e menos contenção.

### Principais operadores para reconhecer
- **`Clustered Index Seek` / `Index Seek`** (Bom): navega direto pela árvore B-Tree até as chaves buscadas.
- **`Table Scan` / `Clustered Index Scan` / `Index Scan`** (Atenção): lê a tabela ou o índice inteiro. Aceitável em tabelas minúsculas ou quando a query realmente precisa de grande parte dos dados; ruim em buscas seletivas em tabelas grandes.
- **`Key Lookup (Clustered)`** (Alerta): fez Seek no índice nonclustered, mas precisou voltar linha a linha ao índice clustered para buscar colunas que estavam no `SELECT` e faltavam no índice.
- **`Sort` / `Hash Match`** com **triângulo amarelo**: indica **Spill to TempDB** (a memória concedida não bastou e o SQL Server despejou dados temporários em disco!).
- **Operadores de JOIN**:
  - `Nested Loops`: ideal para poucas linhas na entrada externa + `Index Seek` na interna.
  - `Merge Join`: muito rápido quando ambas as entradas já vêm ordenadas pela chave do join.
  - `Hash Match`: comum em grandes volumes sem ordenação; consome memória (pode dar spill).
- **Estimated Rows muito diferente de Actual Rows**: sinal clássico de **estatísticas desatualizadas** (`UPDATE STATISTICS`) ou **Parameter Sniffing** (o plano compilado para um parâmetro atípico ficou ruim para outros valores).

---

## 2. Índices: `CLUSTERED` vs `NONCLUSTERED` e Covering Index

### Índice `CLUSTERED`
- **No máximo 1 por tabela**, porque o nível folha do índice clustered **é a própria tabela** ordenada fisicamente pela chave.
- Tabela sem índice clustered é chamada de **Heap** (inserções sem ordem; buscas sem índice fazem *Table Scan*; lookups usam RID).
- **Boa chave clustered**: **N-U-S-E** (*Narrow* / estreita, *Unique* / única, *Static* / não muda, *Ever-increasing* / crescente como `INT`/`BIGINT IDENTITY`) para evitar *page splits* e fragmentação (por isso `GUID` aleatório `NEWID()` como clustered costuma fragmentar muito — se precisar de GUID, use `NEWSEQUENTIALID()`).

### Índice `NONCLUSTERED`
- Estrutura B-Tree separada da tabela. Pode haver vários por tabela.
- Contém as **colunas-chave** ordenadas + o **ponteiro** para a linha (que é a chave do índice clustered, ou RID se for heap).

### Covering Index (`INCLUDE`) — Como matar `Key Lookup`
Suponha a query:
```sql
SELECT PedidoId, DataPedido, ValorTotal
FROM Pedidos
WHERE DataPedido >= '2026-01-01'
  AND DataPedido <  '2027-01-01'
  AND Status = 'PAGO';
```
Se criarmos:
```sql
CREATE NONCLUSTERED INDEX IX_Pedidos_Status_Data
ON Pedidos (Status, DataPedido)
INCLUDE (ValorTotal);
```
- **`(Status, DataPedido)`** são **colunas-chave**: usadas para buscar/ordenar na B-Tree.
- **`INCLUDE (ValorTotal)`** fica apenas no **nível folha** do índice (não infla os nós intermediários) e permite atender o `SELECT` inteiro sem fazer `Key Lookup`! (`PedidoId` já vem de graça se for a chave clustered).

### Regra de Ouro para ordem das colunas em índice composto (E-I-I)
1. **Equality (`=`)** primeiro → `Status`
2. **Inequality (`>=`, `<`, `BETWEEN`)** depois → `DataPedido`
3. **`INCLUDE`** para colunas apenas do `SELECT` → `ValorTotal`

> **Trade-off que todo entrevistador espera ouvir:** índices aceleram `SELECT`, mas tornam `INSERT`/`UPDATE`/`DELETE` mais lentos (cada índice precisa ser mantido) e consomem espaço em disco e no Buffer Pool. Nunca saia criando índices duplicados sem analisar uso (`sys.dm_db_index_usage_stats`).

---

## 3. SARGability (*Search ARGument ABLE*)

Uma cláusula `WHERE` é **SARGable** quando permite ao SQL Server usar a ordenação de um índice (`Index Seek`). A regra é simples: **deixe a coluna indexada isolada de um lado da comparação!**

| Anti-pattern (Não-SARGable → Scan) | Correção SARGable (→ Index Seek) |
| :--- | :--- |
| `WHERE YEAR(DataPedido) = 2026` | `WHERE DataPedido >= '2026-01-01' AND DataPedido < '2027-01-01'` |
| `WHERE DATEDIFF(DAY, DataPedido, GETDATE()) <= 30` | `WHERE DataPedido >= DATEADD(DAY, -30, GETDATE())` |
| `WHERE ISNULL(Status, '') = 'PAGO'` | `WHERE Status = 'PAGO'` (ou `Status = 'PAGO' OR Status IS NULL` se necessário) |
| `WHERE UPPER(Email) = 'A@B.COM'` | Usar collation Case-Insensitive (`CI`) ou coluna computada persistida indexada |
| `WHERE Nome LIKE '%Silva'` | `WHERE Nome LIKE 'Silva%'` (ou Full-Text Search) |
| `WHERE Valor * 1.10 > 1000` | `WHERE Valor > 1000 / 1.10` |
| Coluna `VARCHAR(11)` filtrada por parâmetro `NVARCHAR(11)` | Alinhar o tipo do parâmetro no ORM/código para `VARCHAR` (evita `CONVERT_IMPLICIT`) |

> **Por que usar `>= '2026-01-01' AND < '2027-01-01'` em vez de `BETWEEN`?**
> Porque `BETWEEN '2026-01-01' AND '2026-12-31 23:59:59'` pode perder registros em `23:59:59.997` (ou arredondar para o dia seguinte em `DATETIME`). O intervalo semi-aberto (`>=` e `<`) funciona com precisão perfeita em `DATE`, `DATETIME` e `DATETIME2`!

---

## 4. Locks, Blocking, Deadlocks e Impacto em OLTP

### Principais tipos de Lock
- **`S` (Shared)**: leitura. Vários leitores compartilham `S`, mas `S` é incompatível com `X`.
- **`X` (Exclusive)**: escrita (`INSERT`/`UPDATE`/`DELETE`). Bloqueia outros `S` e `X` até o `COMMIT`/`ROLLBACK`.
- **`U` (Update)**: usado durante a busca de linhas a atualizar antes de converter para `X` — evita deadlocks de conversão `S → X`.
- **`IS` / `IX` (Intent Locks)**: sinalizam na página/tabela que há locks em níveis inferiores (linha/página).

### Lock Escalation
Quando um comando adquire ~5.000 locks em uma mesma tabela, o SQL Server pode escalar para um **lock na tabela inteira**, travando outros usuários!
- **Prevenção**: em `UPDATE`/`DELETE` massivos em OLTP, faça **batching** (ex.: `DELETE TOP (2000) ...` em loop com transações curtas).

### Blocking vs Deadlock
- **Blocking (Bloqueio)**: Sessão B espera Sessão A terminar sua transação. É normal por milissegundos, mas grave se durar segundos/minutos. Diagnóstico: `sys.dm_exec_requests`, `sys.dm_os_waiting_tasks` ou `sp_WhoIsActive`.
- **Deadlock (Erro `1205`)**: dependência cíclica (Sessão A trava tabela 1 e quer tabela 2; Sessão B trava tabela 2 e quer tabela 1). O SQL Server detecta o ciclo e encerra uma vítima com rollback.
- **Como prevenir Deadlocks**:
  1. Acessar tabelas/registros sempre na **mesma ordem** nas transações.
  2. Manter **transações curtas** (**nunca fazer chamada HTTP/API externa dentro de uma transação aberta!**).
  3. Ter bons índices (um scan trava muito mais linhas/páginas do que um seek).
  4. Avaliar **RCSI** e implementar retry na aplicação para erro `1205`.

### `WITH (NOLOCK)` vs **RCSI** (`READ_COMMITTED_SNAPSHOT`)
- `WITH (NOLOCK)` (`READ UNCOMMITTED`) lê sem lock `S`, mas pode ler **dados sujos (Dirty Reads)** que depois sofrem rollback, além de **duplicar ou pular linhas** durante *page splits*. Jamais use em cálculos financeiros!
- **RCSI** (padrão no Azure SQL Database): usa versionamento de linhas no `TempDB`. **Leitores não bloqueiam escritores e escritores não bloqueiam leitores**, mantendo consistência de dados commitados!

### Impacto de Consultas Pesadas em Ambiente OLTP
Rodar um relatório analítico pesado (varrendo milhões de linhas) em produção OLTP afeta **todos** os usuários porque:
1. **Buffer Pool Churn**: expulsa páginas "quentes" do OLTP da RAM (derruba *Page Life Expectancy*), forçando leitura em disco.
2. **Contenção no TempDB**: grandes `Sort`/`Hash` dão spill para TempDB.
3. **Picos de CPU, I/O e Blocking**: elevam latência e causam timeouts na aplicação.

**Soluções arquiteturais para citar na entrevista:**
- Otimizar a query (SARGability + Covering Index) e impor paginação/filtro de período;
- Direcionar relatórios pesados para uma **Read-Only Replica** (Always On Availability Groups) ou Data Warehouse;
- Usar *Resource Governor* ou tabelas agregadas / cache para dashboards.

---

## Roteiro de Troubleshooting ("Uma query ficou lenta em produção, o que você faz?")
1. **Medir antes de chutar**: coletar Actual Execution Plan + `SET STATISTICS IO, TIME ON` (olhar `Logical Reads` e `CPU time`).
2. **Checar bloqueios/esperas**: a query está lenta por custo próprio ou está bloqueada (`LCK_M_*`, `sp_WhoIsActive`)?
3. **Analisar o plano**: procurar `Scan` inesperado, `Key Lookup`, `CONVERT_IMPLICIT`, `Spill to TempDB` e divergência `Estimated vs Actual Rows`.
4. **Corrigir**: tornar o `WHERE` SARGable, ajustar/criar Covering Index, atualizar estatísticas ou tratar parameter sniffing.
5. **Validar impacto**: comparar `Logical Reads` antes/depois e checar se o novo índice não penaliza escritas em excesso.
