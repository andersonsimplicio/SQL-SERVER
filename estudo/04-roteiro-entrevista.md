# 04. Roteiro Passo a Passo — Do Aquecimento até a Entrevista

Este roteiro organiza sua jornada **sem pular etapas**, construindo confiança primeiro na base do SQL até dominar os cenários avançados de SQL Server e APIs.

---

## Trilha Progressiva Recomendada

### Etapa 1 — Reconstruir a Base SQL (~45 min)
1. Leia o **[Módulo 0 — Aquecimento SQL do Zero]**.
2. Vá no **Lab SQL Server** e resolva os **6 desafios da Trilha de Aquecimento** (`Aquecimento 1` a `6`).
3. Vá no **Simulado Quiz**, escolha **`Nível 0: Aquecimento SQL — Fundamentos (8 questões)`** em *Modo Estudo* até acertar 100%.

### Etapa 2 — Subir para SQL Intermediário & Avançado (~60 min)
1. Leia o **[Módulo 1 — Consultas Intermediárias e Avançadas]**.
2. No **Lab SQL Server**, resolva os desafios **1 a 7** e **9 a 11** (*Trilha Entrevista*).
3. Faça o **Simulado Quiz** filtrado em *SQL Server: Consultas & Otimização (10 questões)* em *Modo Estudo*.

### Etapa 3 — Performance, Planos, Índices e Locks (~60 min)
1. Leia o **[Módulo 2 — Performance, Índices, Planos e Locks]**.
2. No **Lab SQL Server**, resolva o **Desafio 8 (SARGability)** vendo o plano mudar de `Scan` para `Covering Index Seek`, e o **Desafio 12**.
3. Faça o **Simulado Quiz** filtrado em *SQL Server: Performance & Manutenção (10 questões)* em *Modo Estudo*.

### Etapa 4 — Integração via API & Troubleshooting (~60 min)
1. Leia o **[Módulo 3 — Integração via API]**.
2. Abra o **Lab API & HTTP** e conclua as **8 Missões Práticas** (teste também quebrar JSON, trocar tokens e gerar `409 Conflict`).
3. Faça o **Simulado Quiz** filtrado em *Integração via API (10 questões)* em *Modo Estudo*.

### Etapa 5 — Simulação Real de Entrevista (~35 min)
1. Passe pelos **Flashcards & Tabela HTTP** para fixação rápida.
2. No **Simulado Quiz**, selecione **`Todos os temas de Entrevista (30 questões)`** em **Modo Entrevista (cronometrado)**.
3. Revise cada erro e treine explicar as respostas **em voz alta** em 30–60 segundos!

---

## Top 10 Perguntas Clássicas de Entrevista (Cola Rápida)

1. **`WHERE` vs `HAVING`?** → `WHERE` filtra linhas antes do `GROUP BY` (usa índice); `HAVING` filtra grupos depois da agregação.
2. **Por que `LEFT JOIN` pode virar `INNER JOIN`?** → Filtro da tabela direita no `WHERE` descarta os `NULL`; mova o filtro para o `ON`.
3. **Como pegar o último pedido de cada cliente?** → `CTE` + `ROW_NUMBER() OVER (PARTITION BY ClienteId ORDER BY DataPedido DESC, PedidoId DESC)` + `WHERE rn = 1`.
4. **O que é SARGability?** → Manter a coluna indexada isolada no `WHERE` para obter `Index Seek` (ex.: `Data >= '2026-01-01' AND Data < '2027-01-01'` em vez de `YEAR(Data) = 2026`).
5. **`CLUSTERED` vs `NONCLUSTERED` e `INCLUDE`?** → Clustered = ordem física da tabela (máx. 1); Nonclustered = B-Tree separada; `INCLUDE` cria Covering Index eliminando `Key Lookup`.
6. **Usar `WITH (NOLOCK)` sempre?** → Não! Gera Dirty Reads e linhas duplicadas/puladas; prefira **RCSI** ou **Read Replica**.
7. **Como evitar blocking e deadlocks em OLTP?** → Transações curtas (nunca chamar API HTTP dentro de transação!), mesma ordem de acesso, bons índices, batching em updates grandes e RCSI.
8. **`401` vs `403`, e `400` vs `409` vs `422`?** → `401` não autenticado; `403` sem permissão; `400` sintaxe inválida; `422` validação/regra; `409` conflito de estado.
9. **Como evitar cobrança duplicada em timeout de API?** → `Idempotency-Key` + constraint `UNIQUE` no banco + hash do payload (`409` se divergir).
10. **Como fazer retry seguro?** → Só em falhas transitórias (`429`/`502`/`503`/`504`/rede), respeitando `Retry-After`, com **Exponential Backoff + Jitter**, timeouts, Circuit Breaker e DLQ/Outbox.

---

## Red Flags para Nunca Dizer na Entrevista
- *"Eu coloco `WITH (NOLOCK)` em todas as queries para ficar rápido."*
- *"Se ficar lento, eu crio índice em todas as colunas."*
- *"Para saber quem não tem pedido eu uso `NOT IN (SELECT ...)`"* (sem avisar do risco de `NULL`).
- *"Se a API der erro 400 ou 422, eu faço retry até passar."*
- *"Abro uma transação no SQL Server, chamo a API do parceiro e só depois dou commit."*
