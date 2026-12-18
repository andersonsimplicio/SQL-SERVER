# 04. Roteiro Passo a Passo — Do Aquecimento até a Entrevista

Este roteiro organiza sua jornada **sem pular etapas**, construindo confiança primeiro na fundação do SQL até dominar os cenários avançados de **SQL Server (Consultas, Performance, Planos e Locks)** e **Integrações via API**.

![Roteiro de Preparação em 5 Etapas: Do Aquecimento SQL à Entrevista Técnica, com comparação entre Red Flags e Postura Sênior](./img/04-roteiro-jornada-entrevista.jpg)

---

## Trilha Progressiva Recomendada (~4h20 no total)

### Etapa 1 — Reconstruir a Base SQL (~45 min)
1. Ouça o podcast e leia o **Módulo 00 — Aquecimento SQL do Zero** (com os 5 infográficos de ER, `SELECT`/`AND`/`OR`, `NULL`, Fichas na Mesa e `JOIN`s).
2. Vá no **Lab SQL Server** e resolva os **6 desafios da Trilha de Aquecimento** (`Aquecimento 1` a `6`).
3. Vá no **Simulado Quiz**, escolha **`Nível 0: Aquecimento SQL — Fundamentos (8 questões)`** em *Modo Estudo* até acertar 100%.

### Etapa 2 — Subir para SQL Intermediário & Avançado (~60 min)
1. Ouça o podcast e leia o **Módulo 01 — Consultas e Otimização** (Ordem Lógica, `LEFT JOIN` vs `WHERE`, `NOT IN` + `NULL`, CTE vs `#TempTable` vs `@Tabela`, Window Functions `ROWS` vs `RANGE`, `ISNULL` vs `COALESCE` e `UNION ALL`).
2. No **Lab SQL Server**, resolva os desafios **1 a 7** e **9 a 11** (*Trilha Entrevista*).
3. Faça o **Simulado Quiz** filtrado em *Nível 1: SQL Server — Consultas & Otimização (10 questões)* em *Modo Estudo*.

### Etapa 3 — Performance, Planos, Índices e Locks (~60 min)
1. Ouça o podcast e leia o **Módulo 02 — Performance, Índices, Planos e Locks** (Heap/Clustered/Nonclustered/Covering `INCLUDE`, SARGability, `Logical Reads`, `Spill to TempDB`, Operadores de JOIN, Locks `S`/`X`/`U`, *Lock Escalation*, *Deadlock* `1205`, `NOLOCK` vs `RCSI` e *Read Replicas*).
2. No **Lab SQL Server**, resolva o **Desafio 8 (SARGability)** vendo o plano mudar de `Scan` para `Covering Index Seek`, e o **Desafio 12**.
3. Faça o **Simulado Quiz** filtrado em *Nível 2: SQL Server — Performance & Manutenção (10 questões)* em *Modo Estudo*.

### Etapa 4 — Integração via API & Troubleshooting (~60 min)
1. Leia o **Módulo 03 — Integração via API** (Auth OAuth/JWT vs API Key, `PUT` vs `PATCH`, Status Codes, Paginação Offset vs Cursor, `Idempotency-Key`, Backoff + Jitter e Transactional Outbox).
2. Abra o **Lab API & HTTP** e conclua as **8 Missões Práticas** (teste também quebrar JSON, trocar tokens e provocar `409 Conflict`).
3. Faça o **Simulado Quiz** filtrado em *Nível 3: Integração via API & Troubleshooting (10 questões)* em *Modo Estudo*.

### Etapa 5 — Simulação Real de Entrevista (~35 min)
1. Passe pelos **Flashcards & Guia** (incluindo a Tabela Rápida de Status HTTP & Retry) para fixação acelerada.
2. No **Simulado Quiz**, selecione **`Simulado Entrevista Completo (30 questões)`** em **Modo Entrevista (cronometrado)**.
3. Revise cada erro e treine explicar as respostas **em voz alta** em 30–60 segundos usando o formato **"Problema → Causa Raiz → Solução + Trade-off"**!

---

## Top 10 Perguntas Clássicas de Entrevista (Cola Rápida)

| # | Pergunta do Entrevistador | Resposta Direta (30–60s) |
| :---: | :--- | :--- |
| **1** | **`WHERE` vs. `HAVING`?** | `WHERE` filtra linhas brutas antes do `GROUP BY` (pode usar índice); `HAVING` filtra grupos prontos depois da agregação. |
| **2** | **Por que `LEFT JOIN` pode virar `INNER JOIN`?** | Filtrar coluna da tabela direita no `WHERE` descarta os `NULL`s (`UNKNOWN`); mova o filtro para a cláusula `ON`. |
| **3** | **Como pegar o último pedido de cada cliente?** | `CTE` + `ROW_NUMBER() OVER (PARTITION BY ClienteId ORDER BY DataPedido DESC, PedidoId DESC)` + `WHERE rn = 1`. |
| **4** | **O que é SARGability?** | Deixar a coluna indexada isolada no `WHERE` para obter `Index Seek` (ex.: `Data >= '2026-01-01' AND Data < '2027-01-01'` em vez de `YEAR(Data) = 2026`) e evitar `CONVERT_IMPLICIT` (`VARCHAR` vs `NVARCHAR`). |
| **5** | **`CLUSTERED` vs. `NONCLUSTERED` e `INCLUDE`?** | `CLUSTERED` define a ordem física da tabela (máx. 1); `NONCLUSTERED` é uma B-Tree separada; `INCLUDE` cria *Covering Index* eliminando `Key Lookup` (com trade-off em escritas/RAM). |
| **6** | **Usar `WITH (NOLOCK)` sempre?** | **Não!** Gera *Dirty Reads* e linhas duplicadas/puladas; prefira **RCSI** (com atenção ao `TempDB`/ADR) ou **Read Replica** para relatórios pesados. |
| **7** | **Como evitar blocking e deadlocks em OLTP?** | Transações curtas (**nunca** chamar API HTTP dentro de transação!), mesma ordem de acesso às tabelas, *Seeks* limpos, `Batching` (`TOP 2000`) em updates grandes e RCSI. |
| **8** | **`401` vs. `403`, e `400` vs. `409` vs. `422`?** | `401` não autenticado; `403` sem permissão; `400` sintaxe inválida; `422` regra de negócio/validação; `409` conflito de estado. |
| **9** | **Como evitar cobrança duplicada em timeout de API?** | `Idempotency-Key` (UUID) + constraint `UNIQUE` no banco + hash do payload (`X-Idempotent-Replay` se igual, `409 Conflict` se divergir). |
| **10** | **Como fazer retry seguro em integrações?** | Só em falhas transitórias (`429`/`502`/`503`/`504`/rede), respeitando `Retry-After`, com **Exponential Backoff + Jitter**, timeouts explícitos, Circuit Breaker e **Transactional Outbox + DLQ**. |

---

## Red Flags vs. Postura Sênior na Entrevista

- ❌ *"Eu coloco `WITH (NOLOCK)` em todas as queries para ficar rápido."* → ✅ Explique o risco de *Dirty Read*/duplicação e proponha **RCSI** ou **Read Replica**.
- ❌ *"Se ficar lento, eu crio índice em todas as colunas."* → ✅ Explique o trade-off de escrita/RAM, a regra **E-I-I + `INCLUDE`** e valide com **`Logical Reads`**.
- ❌ *"Para saber quem não tem pedido eu uso `NOT IN (SELECT ...)`."* → ✅ Avise sobre o colapso com `NULL` na lógica de 3 valores e use **`NOT EXISTS`** ou **`LEFT JOIN + IS NULL`**.
- ❌ *"Se a API der erro 400 ou 422, eu faço retry até passar."* → ✅ Diferencie erros definitivos (`4xx` exceto `429`) de falhas transitórias (`429`/`5xx`/timeout).
- ❌ *"Abro uma transação no SQL Server, chamo a API do parceiro e só depois dou commit."* → ✅ Nunca cruze fronteira de rede com lock aberto; use **Transactional Outbox + worker assíncrono + DLQ**.
