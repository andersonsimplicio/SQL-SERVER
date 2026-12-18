# Simulado Técnico — SQL Server & Integração via API

Aplicação web local, rápida e **sem dependências externas** (Python 3 + SQLite 3 real) feita para estudar e praticar para entrevistas técnicas de **SQL Server** e **Integração via API**.

## O que está incluído

0. **Material de Estudo Progressivo (`estudo/` + aba na interface web)**:
   - `estudo/00-aquecimento-sql-do-zero.md`: Aquecimento SQL do Zero (tabelas, PK/FK, `SELECT`/`WHERE`/`ORDER BY`/`TOP`, `NULL`, `GROUP BY`/`HAVING`, `INNER JOIN` vs `LEFT JOIN` e mini-simulação prática).
   - `estudo/01-sql-server-consultas.md`: Intermediário → Avançado em Consultas (ordem lógica, armadilhas de `LEFT JOIN`/`NULL`, Subqueries, CTEs vs `#TempTable`, Window Functions `ROW_NUMBER`/`OVER`).
   - `estudo/02-sql-server-performance.md`: Performance, Índices, Planos de Execução e Locks explicados com analogias reais (Livro/Lista Telefônica/Planilha Compartilhada).
   - `estudo/03-integracao-api.md`: Integração via API do básico ao troubleshooting (`GET/POST/PUT/PATCH/DELETE`, Status Codes, OAuth 2.0/JWT/API Key, JSON/XML, Paginação, `Idempotency-Key`, Retries/Backoff/DLQ/Outbox).
   - `estudo/04-roteiro-entrevista.md`: Roteiro passo a passo em 5 etapas (do Aquecimento ao Simulado Cronometrado), Top 10 perguntas clássicas e Red Flags.
1. **Simulado Quiz (38 questões: 8 de Aquecimento Nível 0 + 30 de Entrevista)** em *Modo Estudo* (feedback imediato + dica de entrevista) e *Modo Entrevista* (cronometrado + revisão final):
   - SQL Server: Consultas & Otimização (`JOIN`s, CTEs `WITH`, subqueries, `ROW_NUMBER`/`OVER`, agregações, `ISNULL`/`COALESCE`, armadilhas de `NULL`).
   - SQL Server: Performance & Manutenção (planos de execução, índices `CLUSTERED`/`NONCLUSTERED`, Covering Index `INCLUDE`, SARGability, locks/blocking/deadlocks, `NOLOCK` vs RCSI, impacto em OLTP).
   - Integração via API (verbos HTTP, códigos `2xx`/`400`/`401`/`403`/`404`/`409`/`422`/`429`/`5xx`, OAuth/JWT/API Key, JSON/XML, paginação Offset vs Cursor, `Idempotency-Key`, timeouts/retries/backoff/DLQ).
2. **Laboratório SQL Server (Emulador Real sobre SQLite)**:
   - Banco relacional pré-populado (`Clientes`, `Produtos`, `Pedidos`, `ItensPedido`, `Pagamentos`, `LogsIntegracao`) com índices realistas e casos de `NULL`.
   - Camada de compatibilidade T-SQL: suporta `ISNULL`, `TOP N`, `YEAR`/`MONTH`/`DAY`, `LEN`, `LEFT`, `RIGHT`, `CHARINDEX`, `DATEDIFF`, `GETDATE`, `WITH (NOLOCK)` (com alerta didático!).
   - **18 Desafios Práticos Guiados** (6 de **Aquecimento SQL** + 12 de **Entrevista / Avançado**) com correção automática de resultado **e** verificação de Plano de Execução (`Index Seek` vs `Scan`) + Analisador de SARGability.
3. **Lab SQL (Sem Dicas) — Do `SELECT` Básico ao Avançado**:
   - **15 Desafios Práticos do Zero** (5 Básicos + 5 Intermediários + 5 Avançados) **sem código pré-preenchido, sem dicas e sem gabarito**.
   - **Aba Retrátil de Conceitos** (retraída por padrão) com modelo genérico de sintaxe, checklist mental e pegadinhas para revisar enquanto testa (incluindo biblioteca interativa de 6 conceitos no *Modo Livre*).
4. **Laboratório API & Troubleshooting (Mock API Real)**:
   - Endpoints reais em `/mock-api/v1/orders`, `/mock-api/v1/payments` e `/mock-api/v1/flaky/sync`.
   - **8 Missões Práticas** cobrindo `401` vs `403`, `400` vs `422`, `Idempotency-Key` + `409 Conflict`, `PATCH` vs `PUT`, paginação por cursor, XML + `X-API-Key`, falha transitória `503` + `Retry-After` e `DELETE` (`204`/`404`).
5. **Flashcards, Tabela Rápida HTTP e Painel de Progresso** persistido em SQLite (`data/study_progress.db`).
6. **Skill de Estudo no Workspace** em `.agents/skills/sql-server-api-interview/` com guias de referência prontos.

## Como Executar (Inclusive em Outros Computadores)

### 1. Popular a base de dados local (`data/lab_sql.db` e `data/study_progress.db`)

```bash
python3 seed_db.py
```

*(Opções úteis: `python3 seed_db.py --reset-progress` para zerar também o histórico de progresso, ou `python3 seed_db.py --data-dir ./meu_dir`.)*

### 2. Iniciar a aplicação web

```bash
python3 app.py --port 8000
```

Abra no navegador: `http://127.0.0.1:8000`

## Como Rodar os Testes Automatizados

```bash
python3 -m unittest discover -s tests -v
```
