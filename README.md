# Simulado Técnico — SQL Server & Integração via API

Aplicação web local, rápida e **sem dependências externas** (Python 3 + SQLite 3 real) feita para estudar e praticar para entrevistas técnicas de **SQL Server** e **Integração via API**.

## O que está incluído

0. **Material de Estudo Pré-Entrevista (`estudo/` + aba na interface web)**:
   - `estudo/01-sql-server-consultas.md`: Ordem lógica, JOINs, Anti-Joins, CTEs vs `#TempTable`, Window Functions, Agregações e `NULL`.
   - `estudo/02-sql-server-performance.md`: Leitura de Planos de Execução, `CLUSTERED`/`NONCLUSTERED`/Covering Index, SARGability, Locks/Blocking/Deadlocks, RCSI vs `NOLOCK` e impacto OLTP.
   - `estudo/03-integracao-api.md`: Verbos HTTP, Status Codes, OAuth 2.0/JWT/API Key, JSON/XML, Paginação Offset vs Cursor, `Idempotency-Key`, Timeouts/Retries/Backoff/Circuit Breaker/DLQ/Outbox.
   - `estudo/04-roteiro-entrevista.md`: Plano de estudo estruturado, Top 10 perguntas clássicas e Red Flags para evitar.
1. **Simulado Quiz (30 questões)** em *Modo Estudo* (feedback imediato + dica de entrevista) e *Modo Entrevista* (cronometrado + revisão final):
   - SQL Server: Consultas & Otimização (`JOIN`s, CTEs `WITH`, subqueries, `ROW_NUMBER`/`OVER`, agregações, `ISNULL`/`COALESCE`, armadilhas de `NULL`).
   - SQL Server: Performance & Manutenção (planos de execução, índices `CLUSTERED`/`NONCLUSTERED`, Covering Index `INCLUDE`, SARGability, locks/blocking/deadlocks, `NOLOCK` vs RCSI, impacto em OLTP).
   - Integração via API (verbos HTTP, códigos `2xx`/`400`/`401`/`403`/`404`/`409`/`422`/`429`/`5xx`, OAuth/JWT/API Key, JSON/XML, paginação Offset vs Cursor, `Idempotency-Key`, timeouts/retries/backoff/DLQ).
2. **Laboratório SQL Server (Emulador Real sobre SQLite)**:
   - Banco relacional pré-populado (`Clientes`, `Produtos`, `Pedidos`, `ItensPedido`, `Pagamentos`, `LogsIntegracao`) com índices realistas e casos de `NULL`.
   - Camada de compatibilidade T-SQL: suporta `ISNULL`, `TOP N`, `YEAR`/`MONTH`/`DAY`, `LEN`, `LEFT`, `RIGHT`, `CHARINDEX`, `DATEDIFF`, `GETDATE`, `WITH (NOLOCK)` (com alerta didático!).
   - **12 Desafios Práticos** com correção automática de resultado **e** verificação de Plano de Execução (`Index Seek` vs `Scan`) + Analisador de SARGability.
3. **Laboratório API & Troubleshooting (Mock API Real)**:
   - Endpoints reais em `/mock-api/v1/orders`, `/mock-api/v1/payments` e `/mock-api/v1/flaky/sync`.
   - **8 Missões Práticas** cobrindo `401` vs `403`, `400` vs `422`, `Idempotency-Key` + `409 Conflict`, `PATCH` vs `PUT`, paginação por cursor, XML + `X-API-Key`, falha transitória `503` + `Retry-After` e `DELETE` (`204`/`404`).
4. **Flashcards, Tabela Rápida HTTP e Painel de Progresso** persistido em SQLite (`data/study_progress.db`).
5. **Skill de Estudo no Workspace** em `.agents/skills/sql-server-api-interview/` com guias de referência prontos.

## Como Executar

```bash
python3 app.py --port 8000
```

Abra no navegador: `http://127.0.0.1:8000`

## Como Rodar os Testes Automatizados

```bash
python3 -m unittest discover -s tests -v
```
