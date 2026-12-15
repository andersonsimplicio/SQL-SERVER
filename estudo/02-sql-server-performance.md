# 02. SQL Server — Performance, Índices, Planos de Execução e Locks

Este módulo traduz conceitos que costumam parecer assustadores (índices B-Tree, SARGability, Planos de Execução, Locks e RCSI) usando **analogias simples** antes de ir para o vocabulário técnico de entrevista.

---

## 1. Índices: A Analogia do Livro Técnico

Imagine uma tabela `Pedidos` com **5 milhões de linhas** como se fosse um livro gigante de 5.000 páginas:

| Conceito SQL Server | Analogia do Livro | O que acontece na prática |
| :--- | :--- | :--- |
| **Heap** (tabela sem índice clustered) | Folhas soltas jogadas fora de ordem | Para achar um pedido, o SQL precisa folhear todas as páginas (**Table Scan**). |
| **Índice `CLUSTERED`** (máx. 1 por tabela) | O próprio livro ordenado fisicamente por nº do Pedido (`PedidoId`) | Como só existe 1 ordem física possível, só pode haver **1 Clustered** por tabela. Ideal: chave estreita, única, estática e crescente (`INT`/`BIGINT IDENTITY`). |
| **Índice `NONCLUSTERED`** (vários por tabela) | **Índice remissivo** no final do livro (ex.: ordenado por `DataPedido` apontando para o `PedidoId`) | Estrutura B-Tree separada. Acelera buscas por outras colunas sem reordenar a tabela inteira. |
| **`Key Lookup`** | Você acha a data no índice remissivo, pega o `PedidoId` e tem que **voltar às páginas do livro** para ler `ValorTotal` | Em 10 linhas é rápido; em 50.000 linhas vira um gargalo enorme de leitura! |
| **Covering Index (`INCLUDE`)** | Além da data e do `PedidoId`, o índice remissivo já anota o `ValorTotal` ali mesmo! | O SQL responde a consulta lendo **só o índice**, sem precisar voltar na tabela (**elimina o `Key Lookup`**!). |

### Exemplo prático de Covering Index e Regra E-I-I
```sql
CREATE NONCLUSTERED INDEX IX_Pedidos_Status_Data
ON Pedidos (Status, DataPedido)   -- Colunas-chave: 1º Igualdade (=), 2º Intervalo (>=, <)
INCLUDE (ValorTotal);             -- Colunas apenas do SELECT (ficam só no nível folha)
```
> **Trade-off de entrevista:** índices aceleram leituras (`SELECT`), mas têm custo em escritas (`INSERT`/`UPDATE`/`DELETE`) e ocupam memória (Buffer Pool) e disco. Não crie índices à toa!

---

## 2. SARGability: A Analogia da Lista Telefônica

**SARGable** (*Search ARGument ABLE*) significa escrever o `WHERE` de um jeito que permita ao SQL Server usar o índice (**Index Seek**), em vez de ler tudo linha por linha (**Index/Table Scan**).

**Analogia:** em uma lista telefônica ordenada por sobrenome:
- Procurar quem começa com `'Silva'` (`LIKE 'Silva%'`) → você abre direto na letra **S** (**Index Seek**).
- Procurar quem termina com `'Silva'` (`LIKE '%Silva'`) → a ordem alfabética não ajuda; você precisa ler a lista inteira da página 1 até a última (**Scan**).

A mesma coisa acontece quando você aplica uma **função sobre uma coluna indexada no `WHERE`**: o SQL Server não consegue usar a ordenação do índice porque o resultado da função não está indexado!

| ❌ Não-SARGable (força Scan) | ✅ SARGable (permite Index Seek) |
| :--- | :--- |
| `WHERE YEAR(DataPedido) = 2026` | `WHERE DataPedido >= '2026-01-01' AND DataPedido < '2027-01-01'` |
| `WHERE DATEDIFF(DAY, DataPedido, GETDATE()) <= 30` | `WHERE DataPedido >= DATEADD(DAY, -30, GETDATE())` |
| `WHERE ISNULL(Status, '') = 'PAGO'` | `WHERE Status = 'PAGO'` |
| `WHERE Nome LIKE '%Silva'` | `WHERE Nome LIKE 'Silva%'` (ou Full-Text Search) |
| `WHERE Valor * 1.1 > 1000` | `WHERE Valor > 1000 / 1.1` |
| Coluna `VARCHAR(11)` filtrada com parâmetro `NVARCHAR(11)` | Alinhar o tipo do parâmetro no código/ORM para `VARCHAR` (evita `CONVERT_IMPLICIT`) |

> **Experimente agora no Lab SQL Server!** Abra o **Desafio 8 (SARGability)**, rode primeiro com `YEAR(DataPedido) = 2026` e olhe o painel **Plano de Execução**; depois troque para o intervalo `>= '2026-01-01' AND < '2027-01-01'` e veja ele mudar para **`Covering Index Seek`**!

---

## 3. Como Ler um Plano de Execução sem Medo

O Plano de Execução mostra o caminho exato que o SQL Server escolheu para buscar os dados.

### 4 coisas para olhar primeiro
1. **Leia da direita para a esquerda**: os dados fluem das pontas direitas até o `SELECT` na esquerda; setas grossas = muitas linhas.
2. **Ative `SET STATISTICS IO, TIME ON`**: olhe **`Logical Reads`** (páginas de 8 KB lidas da memória). Reduzir *Logical Reads* é a forma mais objetiva de provar que uma otimização funcionou.
3. **Procure os vilões clássicos**:
   - `Table Scan` / `Clustered Index Scan` em tabela grande com filtro seletivo;
   - `Key Lookup` em alto volume (resolva com `INCLUDE`);
   - **Triângulo amarelo**: `Spill to TempDB` (faltou RAM para `Sort`/`Hash` e despejou em disco) ou `CONVERT_IMPLICIT`;
   - Grande diferença entre **Estimated Rows** e **Actual Rows** → estatísticas vencidas (`UPDATE STATISTICS`) ou **Parameter Sniffing**.
4. **Operadores de JOIN**:
   - `Nested Loops`: ótimo para poucas linhas + `Index Seek`;
   - `Merge Join`: muito rápido quando os dois lados já vêm ordenados;
   - `Hash Match`: bom para grandes volumes sem ordenação, mas consome memória.

---

## 4. Locks, Blocking, Deadlocks e Impacto em OLTP

### Analogia da Planilha Compartilhada
Em um banco **OLTP** (transacional, com centenas de vendas acontecendo ao mesmo tempo), o SQL Server usa **locks (cadeados)** para ninguém corromper os dados do outro:
- **Lock `S` (Shared / Leitura)**: várias pessoas podem ler a linha ao mesmo tempo, mas ninguém pode editar enquanto leem.
- **Lock `X` (Exclusive / Escrita)**: quem está fazendo `INSERT`/`UPDATE`/`DELETE` tranca a linha exclusivamente até dar `COMMIT` ou `ROLLBACK`.
- **Lock `U` (Update)**: trava temporária usada ao procurar linhas para atualizar (evita deadlocks de conversão `S → X`).
- **Lock Escalation**: se um `UPDATE` travar mais de ~5.000 linhas de uma vez, o SQL Server pode trancar a **tabela inteira**! Solução: atualizar/deletar em lotes menores (*batching*, ex.: `TOP (2000)`).

### Blocking vs Deadlock
- **Blocking (Fila de espera)**: Sessão B espera Sessão A terminar a transação. Normal por milissegundos; vira incidente se durar segundos/minutos.
- **Deadlock (Impasse circular — Erro `1205`)**: Sessão A travou `Pedidos` e quer `Pagamentos`; Sessão B travou `Pagamentos` e quer `Pedidos`. Ninguém anda! O SQL Server mata uma vítima e faz rollback.
- **Como prevenir Deadlocks e Blocking**:
  1. **Transações curtas** (regra de ouro: **nunca chame uma API HTTP externa dentro de uma transação SQL aberta!**).
  2. Acessar tabelas sempre na **mesma ordem**.
  3. Criar bons índices (um `Index Seek` trava poucas linhas; um `Scan` trava muito mais!).

### Por que `WITH (NOLOCK)` é perigoso e o que usar no lugar?
- `WITH (NOLOCK)` (`READ UNCOMMITTED`) lê sem esperar locks `X`, mas pode ler **dados não confirmados (Dirty Reads)** que depois sofrem rollback, além de **duplicar ou pular linhas** durante reorganizações de página.
- **Solução profissional**: **RCSI** (`READ_COMMITTED_SNAPSHOT ON`). O SQL Server mantém versões antigas das linhas no `TempDB` — assim **leitores não bloqueiam escritores e vice-versa**, mantendo os dados consistentes!

### Por que um relatório pesado derruba o OLTP?
Um relatório varrendo milhões de linhas compete pelos mesmos recursos das vendas em tempo real:
1. **Expulsa páginas quentes da RAM** (*Buffer Pool churn*, derrubando *Page Life Expectancy*);
2. **Enche o `TempDB`** com spills de `Sort`/`Hash`;
3. **Aumenta CPU, I/O e Blocking**.
**Mitigação**: otimizar query/índices, limitar janela de datas/paginar ou jogar relatórios analíticos para uma **Read-Only Replica** (Always On AG) / Data Warehouse.
