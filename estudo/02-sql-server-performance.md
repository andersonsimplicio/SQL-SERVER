# 02. SQL Server — Performance, Índices, Planos e Locks (Sincronizado com o Podcast)

> **Como estudar este módulo:** Dê play no podcast **`02-sql-server-performance.mp3`** (21m00s) acima e acompanhe a aula. Clique nos botões **`[🎧 MM:SS]`** para saltar o áudio direto para cada tópico, analogia e pegadinha de produção!

---

## Abertura: O Pesadelo da Black Friday `[🎧 00:00]`

Dia mais movimentado do ano — uma Black Friday da vida: alguém escreve uma consulta simples só para filtrar pedidos por ano. No ambiente de desenvolvimento, ela roda em **1 milissegundo** (`[🎧 00:18]`). Em produção, **derruba o servidor**, trava milhares de usuários e custa uma fortuna em vendas perdidas.

A grande armadilha da engenharia de dados é tratar o banco como uma **"caixa mágica"** `[🎧 01:24]`, sem enxergar o tráfego pesado acontecendo por baixo dos panos: **I/O de disco, alocação de memória RAM (*Buffer Pool*) e gestão de concorrência** `[🎧 01:40]`. Para tornar esse mundo concreto, o episódio usa duas analogias centrais `[🎧 01:13]`: **o livro gigante de 5.000 páginas** e **a lista telefônica**.

---

## 1. Estrutura Física & Índices — Analogia do Livro de 5.000 Páginas `[🎧 02:00]`

Imagine a tabela `Pedidos` com **5 milhões de linhas** não como uma planilhazinha, mas como um **livro gigantesco de 5.000 páginas**:

![Índices SQL Server (Clustered, Nonclustered + Key Lookup, Covering Index INCLUDE) e SARGability (Scan vs Seek)](./img/03-sql-indices-sargability.jpg)

| Estrutura | Analogia do Podcast | Como funciona no SQL Server |
| :--- | :--- | :--- |
| **Heap** `[🎧 02:15]` | **Folhas soltas jogadas no chão** | Sem índice clustered: achar o **pedido nº 42** exige um **`Table Scan`**, forçando disco e CPU a lerem e carregarem na RAM todas as **5.000 páginas** uma por uma `[🎧 02:30]`. |
| **`CLUSTERED` Index** `[🎧 02:53]` | **Encadernar o livro em ordem lógica** | É a própria tabela fisicamente ordenada no disco (**máximo 1 por tabela**, pois o mesmo livro físico não pode estar ordenado de duas formas ao mesmo tempo `[🎧 03:11]`). |
| **`IDENTITY` vs. `GUID`** `[🎧 03:21]` | **Anotar na última página vs. abrir o meio do livro** | ID sequencial (`INT`/`BIGINT IDENTITY`) escreve sempre no fim de forma contínua `[🎧 04:07]`. Um `GUID` aleatório (`NEWID()`) obriga o banco a abrir o meio do livro e empurrar páginas → ***Page Split*** e fragmentação `[🎧 03:43]` `[🎧 04:00]`. |
| **`NONCLUSTERED` + *Key Lookup*** `[🎧 04:36]` | **Índice remissivo + livro de receitas na pág. 200 indo ao supermercado buscar 1 ingrediente por vez** `[🎧 05:17]` | B-Tree separada (ex.: por `DataPedido` apontando a página original). Se a query pedir colunas fora do índice (`ValorTotal`, `Nome`), faz saltos físicos de volta à tabela (**`Key Lookup`**): invisível em **10 linhas**, mas **50.000 viagens de I/O aleatório** em alto volume `[🎧 05:58]`. |
| **Covering Index (`INCLUDE`)** `[🎧 06:16]` | **Anotar valor e nome direto na margem do índice remissivo** | Embute colunas extras nas folhas do índice, eliminando o `Key Lookup`. **Trade-off `[🎧 06:45]`:** toda atualização na tabela exige atualizar o índice, e excesso de colunas no `INCLUDE` infla disco e devora RAM com cópias redundantes `[🎧 07:03]`. |

```sql
-- Regra E-I-I: Equality (=) primeiro, Inequality (>=, <) depois, INCLUDE para colunas do SELECT
CREATE NONCLUSTERED INDEX IX_Pedidos_Status_Data
ON Pedidos (Status, DataPedido)
INCLUDE (ValorTotal);
```

---

## 2. SARGability — A Analogia da Lista Telefônica `[🎧 07:18]`

De que adianta desenhar o índice perfeito se a forma de escrever o `WHERE` faz o otimizador ignorá-lo? **`SARGable`** (*Search Argument Able*) `[🎧 07:43]` mede a capacidade do `WHERE` de usar a árvore B-Tree em uma busca direta (**`Index Seek`**) em vez de varrer tudo (**`Scan`**).

Na lista telefônica ordenada por sobrenome `[🎧 08:07]`:
- `LIKE 'Silva%'` (curinga no final) → abre direto na letra **S** (**`Index Seek`**).
- `LIKE '%Silva'` (curinga no começo) → a ordem alfabética não ajuda; varre da 1ª à última página (**`Scan`**).

### Por que o otimizador não traduz `YEAR(DataPedido) = 2026` sozinho? `[🎧 08:31]`

A pergunta provocativa do episódio: *`YEAR(DataPedido)` parece mais limpo — por que invalida o índice?*
- O índice armazena a **data inteira estática** em ordem cronológica, não o resultado derivado de `YEAR()` `[🎧 09:04]`.
- Aplicar função na coluna obriga o motor a ler **linha por linha**, rodar a função na CPU e só depois comparar — equivale a procurar na lista telefônica todas as pessoas cuja **3ª letra do sobrenome seja "L"** `[🎧 09:35]`.
- **Regra de ouro `[🎧 09:47]`:** isole a **coluna bruta** de um lado e faça todos os cálculos apenas no parâmetro do outro lado!

| ❌ Não-SARGable (força Scan) | ✅ SARGable (permite Index Seek) |
| :--- | :--- |
| `WHERE YEAR(DataPedido) = 2026` | `WHERE DataPedido >= '2026-01-01' AND DataPedido < '2027-01-01'` `[🎧 09:58]` |
| `WHERE ISNULL(Status, '') = 'PAGO'` `[🎧 10:08]` | `WHERE Status = 'PAGO'` (tratar parâmetros nulos na lógica) |
| `WHERE DATEDIFF(DAY, DataPedido, GETDATE()) <= 30` `[🎧 10:16]` | `WHERE DataPedido >= DATEADD(DAY, -30, GETDATE())` |
| `WHERE Nome LIKE '%Silva'` | `WHERE Nome LIKE 'Silva%'` |
| **Conversão Implícita `[🎧 10:22]`:** coluna `VARCHAR` (**1 byte/char**) filtrada por parâmetro `NVARCHAR` Unicode (**2 bytes/char**) | Alinhar o tipo do parâmetro no código/ORM para `VARCHAR` — sem isso o SQL "tenta ser legal" e converte silenciosamente **todas as linhas** da coluna (`CONVERT_IMPLICIT`), forçando `Scan` `[🎧 10:51]`! |

---

## 3. Plano de Execução, *Logical Reads*, *Spill* e Operadores de JOIN `[🎧 11:16]`

Arquitetura não vive de otimismo `[🎧 11:23]`: provamos matematicamente que a query melhorou lendo a mente do otimizador através do **Plano de Execução** ("o mapa do tesouro").

![Plano de Execução no SQL Server: leitura da direita para a esquerda, Logical Reads (8 KB), Triângulo Amarelo (Spill to TempDB) e os 3 operadores físicos de JOIN](./img/02-sql-plano-execucao-joins-spill.jpg)

### Leitura Direita → Esquerda & *Logical Reads* `[🎧 11:40]`

- **Direção e setas:** no SQL Server, o plano é lido **da direita para a esquerda** — o fluxo nasce nos índices/tabelas à direita e viaja até o resultado à esquerda. **Setas muito grossas** onde não deveriam estar são o primeiro sintoma visual de excesso de linhas trafegando `[🎧 12:00]`.
- **Por que o tempo de relógio engana `[🎧 12:20]`:** a mesma query pode levar **10 segundos** em horário de pico e **1 segundo** de madrugada.
- **O verdadeiro árbitro (`SET STATISTICS IO ON`) `[🎧 12:10]`:** monitore **`Logical Reads`** (páginas de **8 KB** lidas da memória), que são **imutáveis**. Cair de **500.000 páginas** para **100 páginas** é prova matemática incontestável de otimização `[🎧 12:41]`.

### *Parameter Sniffing*, Triângulo Amarelo (*Spill to TempDB*) e JOINs `[🎧 12:51]`

- **Estimativa errada (`Estimated` vs. `Actual Rows`) `[🎧 12:56]`:** ocorre por estatísticas desatualizadas ou ***Parameter Sniffing*** (plano compilado para um parâmetro pequeno e reaproveitado para um parâmetro gigante).
- **Triângulo Amarelo (*Spill to TempDB*) `[🎧 13:12]`:** o servidor gritando por socorro porque a RAM alocada acabou e ele despejou dados no disco — como tentar organizar uma **biblioteca inteira numa mesa pequena demais** e ter que empilhar livros no corredor `[🎧 13:28]`.
- **Os 3 operadores físicos de JOIN `[🎧 13:45]`:**
  - **`Nested Loops`:** pega cada linha de A e busca em B (excelente para volumes pequenos com `Index Seek`).
  - **`Merge Join`:** age como um **zíper** (velocíssimo, mas exige ambos os lados já ordenados).
  - **`Hash Match` `[🎧 14:04]`:** o **"monstro do Big Data"** — cria uma tabela de espalhamento inteira na RAM; é o operador com maior risco de estourar memória e causar *Spill to TempDB* quando a estimativa erra `[🎧 14:15]`.

---

## 4. Concorrência OLTP: Locks, *Lock Escalation*, Deadlocks e RCSI `[🎧 14:26]`

Até aqui estávamos no "modo um jogador". Em um sistema OLTP real com centenas de usuários simultâneos — como várias pessoas editando a **mesma célula de uma planilha compartilhada do Excel** `[🎧 14:44]` — entram os cadeados (**Locks**) para impedir corrupção de dados.

![Concorrência no SQL Server OLTP: Blocking (Fila de Espera), Deadlock (Erro 1205) e WITH (NOLOCK) vs RCSI](./img/04-sql-locks-deadlock-rcsi.jpg)

### Locks (`S`, `X`, `U`) e *Lock Escalation* `[🎧 14:58]`

- **`S` (*Shared Lock*):** leitura simultânea; várias sessões leem a mesma linha enquanto ninguém altera `[🎧 15:02]`.
- **`X` (*Exclusive Lock*):** escrita exclusiva; ninguém lê nem grava até `COMMIT`/`ROLLBACK` `[🎧 15:10]`.
- **`U` (*Update Lock*) `[🎧 15:17]`:** evita congelamento quando duas sessões com lock `S` tentam promover para `X` ao mesmo tempo. Sinaliza intenção precoce de escrita e atua como um **"pedágio de passagem exclusiva"**, formando uma **fila ordenada** em vez de colisão `[🎧 15:48]`.
- ***Lock Escalation* `[🎧 16:00]`:** se um `UPDATE` ultrapassa cerca de **5.000 linhas**, rastrear milhares de cadeados individuais gasta RAM demais — o banco "chuta o balde" e coloca um **cadeadão na tabela inteira**, bloqueando todo mundo `[🎧 16:23]`. **Solução sem comprar RAM:** processar em lotes menores (**`Batching`** com **`TOP (2000)`**, pedaço por pedaço) `[🎧 16:29]`.

### *Deadlocks* (Erro `1205`) — A Ponte Estreita e o Guincho `[🎧 16:40]`

Quando a fila deixa de ser sequencial e vira um impasse circular: dois carros entram de lados opostos em uma **ponte estreita** sem espaço para manobrar nem dar ré (Transação A trava `Clientes` e pede `Vendas`; Transação B trava `Vendas` e pede `Clientes`) `[🎧 17:08]`.

- O SQL Server analisa o grafo de bloqueios e **vem de guincho jogar um dos carros no rio** `[🎧 17:18]`: elege a vítima mais barata de desfazer, aplica `ROLLBACK` (erro `1205`) e libera a ponte `[🎧 17:29]`.
- **Prevenção essencial:** acessar tabelas sempre na mesma ordem, garantir **`Index Seeks` limpos** (porque `Scan` tranca páginas demais `[🎧 17:58]`) e **JAMAIS cruzar fronteira de rede chamando uma API HTTP externa dentro de uma transação SQL aberta** — a latência da internet segura locks e multiplica o engavetamento `[🎧 17:42]`.

### A "Roleta Russa" do `WITH (NOLOCK)` vs. `RCSI` & *Buffer Pool Churn* `[🎧 18:05]`

- **`WITH (NOLOCK)` `[🎧 18:10]`:** é uma **ilusão de performance** / **roleta russa** que sacrifica a veracidade dos dados. Ignora a fila de gravação e permite **`Dirty Reads`** (ler um pedido fantasma que logo sofre rollback `[🎧 18:30]`), além de **ler a mesma linha 2 vezes ou pular registros inteiros** durante movimentação de páginas em disco `[🎧 18:40]`.
- **`RCSI` (*Read Committed Snapshot Isolation*) `[🎧 18:52]`:** muda o paradigma — durante gravações, o motor guarda a versão anterior da linha no **`TempDB`** e redireciona leitores para ela. **Leitores não bloqueiam escritores e escritores não bloqueiam leitores**, mantendo consistência intacta `[🎧 19:16]`.
- ***Buffer Pool Churn* `[🎧 19:25]`:** mesmo sem deadlocks sob RCSI, relatórios gigantes carregam milhões de páginas na RAM e expulsam os dados quentes das vendas em tempo real. A solução arquitetural é isolar relatórios pesados em **Réplicas de Leitura (*Read-Only Replicas*)**, preservando o cache da RAM para operações críticas `[🎧 19:42]`.

---

## Encerramento & A Provocação Arquitetural sobre o `TempDB` `[🎧 19:56]`

Performance é um projeto de múltiplas camadas — dominar essa esteira inteira (índices, SARGability, *Logical Reads* e RCSI) economiza **milhares de dólares em nuvem**: *"não dá mais para só jogar hardware em problema de código"* `[🎧 20:08]`.

> **Provocação final do episódio `[🎧 20:18]`:** *"Em um sistema com dezenas de milhares de microatualizações por segundo sob RCSI, cada alteração cria uma versão fantasma no `TempDB`. Até que ponto o alívio na tabela principal não cria um inchaço explosivo transformando o `TempDB` no novo gargalo do servidor?"*
>
> **Como responder em nível sênior na entrevista:** Sim, o *Version Store* do `TempDB` é o ponto de atenção real do RCSI! Em altíssima escala precisamos:
> 1. Manter transações de leitura e escrita **curtas** (uma transação aberta por 30 minutos impede o *cleanup* de todas as versões geradas naquele intervalo).
> 2. Dimensionar o `TempDB` em discos **SSD/NVMe** rápidos com múltiplos arquivos de dados de mesmo tamanho (evitando contenção de alocação).
> 3. No SQL Server 2019+, avaliar **ADR (*Accelerated Database Recovery*)**, que move o versionamento persistente (*PVS*) para dentro do próprio banco de usuário, aliviando drasticamente o `TempDB`.

**Próximo passo:** abra o **Desafio 8 (SARGability)** no **Lab SQL Server** e observe ao vivo o plano mudar de `Scan` para `Covering Index Seek`!
