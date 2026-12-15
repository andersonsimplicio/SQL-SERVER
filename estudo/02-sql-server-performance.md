# 02. SQL Server — Performance, Índices, Planos e Locks (Sincronizado com o Podcast)

> **Como estudar este módulo:** Dê play no podcast **`02-sql-server-performance.mp3`** (21m00s) acima e acompanhe a aula. Clique nos botões **`[🎧 MM:SS]`** para pular o áudio direto para cada tópico e analogia!

---

## Abertura: O Pesadelo da Black Friday `[🎧 00:00]`

Sexta-feira de Black Friday: aquela query simples de filtrar pedidos por ano rodava em **1 milissegundo** em desenvolvimento, mas em produção derrubou o sistema e travou milhares de compradores. Isso acontece quando tratamos o SQL Server como uma "caixa mágica" sem enxergar **I/O de disco, memória RAM (Buffer Pool) e concorrência**.

---

## 1. Estrutura Física & Índices — Analogia do Livro de 5.000 Páginas `[🎧 02:00]`

Imagine a tabela `Pedidos` com **5 milhões de linhas** como um livro gigante de **5.000 páginas**:

![Índices SQL Server (Clustered, Nonclustered + Key Lookup, Covering Index INCLUDE) e SARGability (Scan vs Seek)](./img/03-sql-indices-sargability.jpg)

| Estrutura | Analogia do Podcast | Como funciona no SQL Server |
| :--- | :--- | :--- |
| **Heap** `[🎧 02:00]` | **Folhas soltas jogadas no chão** | Sem índice clustered: achar o **pedido nº 42** exige ler todas as 5.000 páginas (**Table Scan**). |
| **`CLUSTERED` Index** `[🎧 02:45]` | **Encadernar o livro em ordem** | Define a ordem física dos dados no disco (**máximo 1 por tabela**). |
| **`IDENTITY` vs. `GUID`** `[🎧 03:21]` | **Anotar na última página vs. abrir o meio do livro** | Chave sequencial (`INT`/`BIGINT IDENTITY`) grava sempre no fim; `GUID` aleatório (`NEWID()`) abre o meio do livro causando ***Page Split*** e fragmentação! |
| **`NONCLUSTERED` + *Key Lookup*** `[🎧 04:19]` | **Índice remissivo + livro de receitas na pág. 200 indo ao supermercado buscar cada ingrediente** | B-Tree separada (ex.: por `DataPedido`). Se o `SELECT` pedir colunas ausentes (`ValorTotal`, `Nome`), faz ***Key Lookup*** na tabela principal: invisível em **10 linhas**, mas **50.000 saltos aleatórios** em alto volume! |
| **Covering Index (`INCLUDE`)** `[🎧 06:16]` | **Anotar valor e nome direto na margem do índice remissivo** | Inclui colunas extras no nível folha, zerando o *Key Lookup*. **Trade-off:** índices demais deixam `INSERT`/`UPDATE`/`DELETE` lentos e inflam RAM/disco! |

```sql
-- Regra E-I-I: Equality (=) primeiro, Inequality (>=, <) depois, INCLUDE para colunas do SELECT
CREATE NONCLUSTERED INDEX IX_Pedidos_Status_Data
ON Pedidos (Status, DataPedido)
INCLUDE (ValorTotal);
```

---

## 2. SARGability — A Analogia da Lista Telefônica `[🎧 07:18]`

**SARGable** (*Search Argument Able*) significa deixar a **coluna bruta isolada** no `WHERE` para o motor fazer **`Index Seek`** em vez de **`Scan`**.

Na lista telefônica ordenada por sobrenome (`[🎧 08:07]`):
- `LIKE 'Silva%'` (curinga no final) → abre direto na letra **S** (**`Index Seek`**).
- `LIKE '%Silva'` (curinga no início) → a ordem alfabética não ajuda; lê todas as páginas (**`Scan`**).
- `YEAR(DataPedido) = 2026` (`[🎧 08:43]`) → invalida a B-Tree e equivale a procurar todas as pessoas cuja **3ª letra do sobrenome seja "L"**!

| ❌ Não-SARGable (força Scan) | ✅ SARGable (permite Index Seek) |
| :--- | :--- |
| `WHERE YEAR(DataPedido) = 2026` | `WHERE DataPedido >= '2026-01-01' AND DataPedido < '2027-01-01'` `[🎧 09:58]` |
| `WHERE DATEDIFF(DAY, DataPedido, GETDATE()) <= 30` | `WHERE DataPedido >= DATEADD(DAY, -30, GETDATE())` `[🎧 10:07]` |
| `WHERE ISNULL(Status, '') = 'PAGO'` | `WHERE Status = 'PAGO'` |
| `WHERE Nome LIKE '%Silva'` | `WHERE Nome LIKE 'Silva%'` |
| **Conversão Implícita** `[🎧 10:26]`: coluna `VARCHAR` (**1 byte/char**) filtrada por parâmetro `NVARCHAR` Unicode (**2 bytes/char**) | Alinhar o tipo do parâmetro no código/ORM para `VARCHAR` (evita `CONVERT_IMPLICIT` em todas as linhas!) |

---

## 3. Plano de Execução, *Logical Reads*, *Spill* e Operadores de JOIN `[🎧 11:16]`

### O verdadeiro árbitro de performance: *Logical Reads* `[🎧 12:12]`
- Leia o plano **da direita para a esquerda** observando a espessura das setas.
- Não confie apenas no tempo de relógio (**10 segundos** sob estresse vs. **1 segundo** de madrugada). Ative **`SET STATISTICS IO, TIME ON`** e compare **`Logical Reads`** (páginas de **8 KB** lidas da memória): cair de **500.000 páginas** para **100 páginas** é prova matemática de otimização!

### Memória, *Parameter Sniffing*, *Spill to TempDB* e JOINs `[🎧 12:51]`
- **Estimativa errada (`Estimated` vs. `Actual Rows`):** causada por estatísticas velhas ou ***Parameter Sniffing*** (plano compilado para um parâmetro pequeno reusado para um gigante).
- **Triângulo Amarelo (*Spill to TempDB*) `[🎧 13:13]`:** tentar organizar uma biblioteca inteira numa mesa pequena demais e ter que empilhar livros no corredor (disco rígido)!
- **Operadores de JOIN `[🎧 13:48]`:**
  - **`Nested Loops`:** pega cada linha de A e busca em B (excelente para volumes pequenos + *Seek*).
  - **`Merge Join`:** funciona como um **zíper** (velocíssimo, exige ambos os lados já ordenados).
  - **`Hash Match`:** "monstro do Big Data" que cria uma tabela de espalhamento na RAM — maior risco de *Spill to TempDB* quando a estimativa erra.

---

## 4. Concorrência OLTP: Locks, *Lock Escalation*, Deadlocks e RCSI `[🎧 14:26]`

Ao sair do "modo um jogador" para centenas de acessos simultâneos (como vários usuários editando a **mesma célula de uma planilha compartilhada**), entram os mecanismos de proteção do SQL Server:

![Concorrência no SQL Server OLTP: Blocking (Fila de Espera), Deadlock (Erro 1205) e WITH (NOLOCK) vs RCSI](./img/04-sql-locks-deadlock-rcsi.jpg)

### Locks (`S`, `X` e `U`) e *Lock Escalation* `[🎧 14:44]`
- **`S` (Shared):** leitura simultânea; incompatível com `X`.
- **`X` (Exclusive):** escrita exclusiva até `COMMIT`/`ROLLBACK`.
- **`U` (Update) `[🎧 15:48]`:** funciona como um **"pedágio de passagem exclusiva"** antes da gravação real, formando fila ordenada em vez de colisão de conversão `S → X`.
- ***Lock Escalation* (`[🎧 15:57]`):** um `UPDATE` acima de **~5.000 linhas** faz o motor trancar a **tabela inteira**! Solução sem comprar hardware: atualizar em lotes menores (**`Batching`** com **`TOP (2000)`**).

### *Deadlocks* (Erro `1205`) — A Ponte Estreita e o Guincho `[🎧 16:40]`
Dois carros entram em lados opostos de uma **ponte estreita** (Transação A trava `Clientes` e pede `Vendas`; Transação B trava `Vendas` e pede `Clientes`). O SQL Server age como um **guincho que joga um dos carros no rio** (elege a vítima mais barata de desfazer e aplica `ROLLBACK` — erro `1205`).
- **Prevenção:** acessar tabelas sempre na **mesma ordem**, usar *Seeks* limpos e **JAMAIS chamar uma API HTTP externa dentro de uma transação SQL aberta** (`[🎧 17:46]`)!

### A "Roleta Russa" do `WITH (NOLOCK)` vs. `RCSI` & Réplicas de Leitura `[🎧 18:05]`
- **`WITH (NOLOCK)`** é uma roleta russa: permite ***Dirty Reads*** (ler pedido que depois sofre rollback) e **duplicar ou pular linhas** durante movimentação de páginas!
- **`RCSI` (*Read Committed Snapshot Isolation*):** mantém versões anteriores no `TempDB` — leitores não bloqueiam escritores e escritores não bloqueiam leitores, mantendo dados consistentes!
- ***Buffer Pool Churn* `[🎧 19:24]`:** mesmo com RCSI, relatórios gigantes expulsam dados quentes da RAM; a solução arquitetural é isolá-los em uma **Réplica de Leitura (*Read-Only Replica*)**.

---

## Encerramento & A Provocação Arquitetural sobre o `TempDB` `[🎧 19:56]`

> **Pergunta final do episódio `[🎧 20:18]`:** *"Em um sistema de altíssima escala com dezenas de milhares de microatualizações por segundo sob RCSI, até que ponto o versionamento de linhas não incha o `TempDB` transformando-o no novo gargalo do servidor?"*
>
> **Como responder em nível sênior na entrevista:** Sim, o *Version Store* do `TempDB` é exatamente o ponto de atenção do RCSI! Por isso, em alta escala precisamos: 1) manter transações de leitura/escrita **curtas** (uma transação aberta por 30 minutos impede o *cleanup* de todas as versões geradas nesse período!); 2) dimensionar o `TempDB` em SSD/NVMe rápido com múltiplos arquivos de dados iguais (evitando contenção de alocação); 3) no SQL Server 2019+, avaliar **ADR (*Accelerated Database Recovery*)**, que move o versionamento persistente (*PVS*) para dentro do próprio banco de usuário, aliviando drasticamente o `TempDB`!

**Próximo passo:** abra o **Desafio 8 (SARGability)** no **Lab SQL Server** e veja ao vivo o plano mudar de `Scan` para `Covering Index Seek`!
