# 04. Roteiro de Estudo Pré-Entrevista & Perguntas Clássicas

Use este roteiro para organizar seu estudo antes da entrevista técnica aproveitando todos os recursos do simulado.

---

## Plano de Estudo Recomendado (Ciclo de 3 a 4 horas)

### Bloco 1 — SQL Server: Consultas & Otimização (~60 min)
1. Leia o guia **01. SQL Server — Consultas e Otimização**.
2. Abra a aba **Lab SQL Server** e resolva os desafios **1 a 7** e **9 a 11** sem olhar o gabarito primeiro.
3. Faça o **Simulado Quiz** filtrado em *SQL Server: Consultas & Otimização* no **Modo Estudo**.

### Bloco 2 — SQL Server: Performance & Manutenção (~60 min)
1. Leia o guia **02. SQL Server — Performance, Planos de Execução, Índices e Locks**.
2. No **Lab SQL Server**, resolva o **Desafio 8 (SARGability)** observando a mudança no Plano de Execução (`Scan` → `Covering Index Seek`) e o **Desafio 12**. Teste também rodar uma query com `WITH (NOLOCK)` e `SELECT *` para ver os alertas do analisador.
3. Faça o **Simulado Quiz** filtrado em *SQL Server: Performance & Manutenção* no **Modo Estudo**.

### Bloco 3 — Integração via API & Troubleshooting (~60 min)
1. Leia o guia **03. Integração via API — Conceitos, Contratos e Troubleshooting**.
2. Abra a aba **Lab API & HTTP** e complete as **8 Missões Práticas** — experimente quebrar propositalmente o JSON (`400`), enviar token expirado (`401`) ou readonly (`403`) e reutilizar `Idempotency-Key` com valor diferente (`409`).
3. Faça o **Simulado Quiz** filtrado em *Integração via API* no **Modo Estudo**.

### Bloco 4 — Simulação Real de Entrevista (~30–45 min)
1. Revise os **Flashcards & Tabela HTTP**.
2. Faça o **Simulado Completo (30 questões)** em **Modo Entrevista (cronometrado)**.
3. Revise todas as questões que errou e pratique explicar as respostas **em voz alta** em 30–60 segundos!

---

## Top 10 Perguntas Clássicas de Entrevista (e o que o entrevistador quer ouvir)

1. **Qual a diferença entre `WHERE` e `HAVING`?**
   - *Fale:* ordem lógica; `WHERE` filtra linhas antes do `GROUP BY` (e usa índice); `HAVING` filtra grupos depois da agregação.
2. **Por que `LEFT JOIN` às vezes se comporta como `INNER JOIN`?**
   - *Fale:* colocar condição da tabela direita no `WHERE` elimina linhas onde ela veio `NULL`; o filtro deve ir no `ON`.
3. **Como você pega o último registro de cada cliente?**
   - *Fale:* `CTE` + `ROW_NUMBER() OVER (PARTITION BY ClienteId ORDER BY Data DESC, Id DESC)` + `WHERE rn = 1`.
4. **O que é SARGability? Dê um exemplo.**
   - *Fale:* manter a coluna indexada isolada no `WHERE` para permitir `Index Seek` (ex.: trocar `YEAR(Data) = 2026` por `Data >= '2026-01-01' AND Data < '2027-01-01'` e evitar `CONVERT_IMPLICIT`).
5. **Qual a diferença entre `CLUSTERED` e `NONCLUSTERED`, e o que faz o `INCLUDE`?**
   - *Fale:* Clustered define ordem física da tabela (máx. 1); Nonclustered é B-Tree separada com ponteiro para o clustered; `INCLUDE` cria Covering Index eliminando `Key Lookup`.
6. **Você usa `WITH (NOLOCK)` para melhorar performance?**
   - *Fale:* "Não como padrão!" Cite Dirty Reads e linhas duplicadas/omitidas, e sugira **RCSI** ou **Read Replica**.
7. **Como evitar bloqueios e deadlocks em OLTP?**
   - *Fale:* transações curtas (jamais chamar API externa dentro da transação), acesso na mesma ordem, bons índices, batching em updates grandes e RCSI.
8. **Qual a diferença entre `401` e `403`, e entre `400`, `409` e `422`?**
   - *Fale:* `401` = não autenticado; `403` = autenticado sem permissão; `400` = sintaxe inválida; `422` = validação/regra de negócio; `409` = conflito de estado/duplicidade.
9. **Como evitar cobrança/pedido duplicado quando uma API dá timeout?**
   - *Fale:* `Idempotency-Key` no header + validação no destino com constraint `UNIQUE` + hash do payload (`409` se divergir) + resposta em replay.
10. **Como projetar retries seguros em integrações?**
    - *Fale:* retentar só falhas transitórias (`429`/`502`/`503`/`504`/timeout), respeitar `Retry-After`, usar **Exponential Backoff + Jitter**, timeouts explícitos, Circuit Breaker e DLQ/Outbox.

---

## Red Flags para Evitar na Entrevista
- Dizer que `WITH (NOLOCK)` "sempre deixa a query mais rápida sem efeitos colaterais".
- Dizer que "basta criar índice em todas as colunas da tabela".
- Usar `NOT IN (SELECT ...)` sem mencionar o risco de `NULL`.
- Dizer que faria retry automático para `400` ou `422`, ou retry em loop sem backoff/jitter.
- Chamar API externa dentro de uma transação aberta no SQL Server.
