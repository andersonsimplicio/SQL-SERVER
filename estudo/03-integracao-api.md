# 03. Integração via API — Conceitos, Contratos e Troubleshooting

Este guia prepara você para todas as perguntas de integração entre sistemas e para as 8 missões práticas do **Lab API & HTTP**.

---

## 1. Métodos HTTP (Verbos)

| Método | Semântica | Seguro (Read-only)? | Idempotente? | Exemplo |
| :--- | :--- | :---: | :---: | :--- |
| `GET` | Consultar recurso ou lista | Sim | Sim | `GET /v1/orders/101` |
| `POST` | Criar recurso / disparar ação | Não | Não* | `POST /v1/orders` |
| `PUT` | **Substituir completamente** o recurso | Não | Sim | `PUT /v1/orders/108` |
| `PATCH` | **Atualizar parcialmente** campos específicos | Não | Depende | `PATCH /v1/orders/108` |
| `DELETE` | Remover recurso | Não | Sim | `DELETE /v1/orders/113` |

> **Dica de entrevista:**
> - **Seguro (*Safe*)** = não altera o estado do servidor (`GET`, `HEAD`).
> - **Idempotente** = executar 1 vez ou N vezes deixa o servidor no **mesmo estado final** (`GET`, `PUT`, `DELETE`).
> - `POST` **não** é idempotente por padrão — por isso usamos `Idempotency-Key` em pagamentos e criação de pedidos!

---

## 2. Códigos de Status HTTP & Decisão de Troubleshooting

### Família `2xx` (Sucesso)
- **`200 OK`**: sucesso com corpo na resposta (`GET`, `PUT`, `PATCH`).
- **`201 Created`**: novo recurso criado (`POST`), idealmente acompanhado do header `Location: /v1/orders/200`.
- **`202 Accepted`**: requisição aceita para processamento **assíncrono** (fila/worker).
- **`204 No Content`**: sucesso sem corpo de resposta (muito usado em `DELETE`).

### Família `4xx` (Erro do Cliente — quase nunca fazer retry cego!)
- **`400 Bad Request`**: erro sintático (JSON malformado, campo de tipo inválido, query param inválido). **Ação**: corrigir requisição.
- **`401 Unauthorized`**: falha de **autenticação** (*quem é você?* — token ausente, inválido ou expirado). **Ação**: renovar access token e repetir.
- **`403 Forbidden`**: falha de **autorização** (*sei quem você é, mas você não tem permissão/escopo*). **Ação**: revisar escopos OAuth / RBAC / IP allowlist.
- **`404 Not Found`**: rota ou ID inexistente.
- **`409 Conflict`**: conflito com estado atual do recurso (ex.: duplicidade, concorrência otimista com `ETag`, ou `Idempotency-Key` reutilizada com payload diferente).
- **`422 Unprocessable Entity`**: sintaxe JSON válida, mas violou regra de validação/negócio (ex.: `amount: -50`, `currency: "XYZ"`).
- **`429 Too Many Requests`**: limite de taxa (*Rate Limit*) excedido. **Único 4xx comum que pede retry**, respeitando o header `Retry-After`!

### Família `5xx` (Erro do Servidor / Infraestrutura — candidatos a retry!)
- **`500 Internal Server Error`**: falha inesperada no servidor (exceção não tratada, deadlock no banco).
- **`502 Bad Gateway`**: proxy/gateway recebeu resposta inválida do upstream.
- **`503 Service Unavailable`**: serviço temporariamente indisponível ou sobrecarregado (pode vir com `Retry-After`).
- **`504 Gateway Timeout`**: proxy/gateway não recebeu resposta a tempo do upstream.

---

## 3. Autenticação & Autorização em Integrações

### OAuth 2.0 (`client_credentials`) + JWT (`Authorization: Bearer <token>`)
- **Padrão recomendado** para integrações sistema-a-sistema (M2M / backend-to-backend).
- Fluxo: a aplicação envia `client_id` + `client_secret` ao Authorization Server e recebe um **Access Token (JWT)** com expiração curta (ex.: 15–60 min) e **escopos granulares** (`orders:read`, `payments:write`).
- **JWT** possui 3 partes base64url separadas por ponto (`Header.Payload.Signature`): é **assinado** (garante integridade), **não criptografado** por padrão — nunca coloque senhas ou dados sensíveis no payload do JWT!
- **Troubleshooting comum de `401`**: token expirado sem cache/refresh proativo, *clock skew* (relógio dessincronizado entre servidores) ou falta do prefixo `Bearer `.

### API Key (`X-API-Key`)
- Chave estática que identifica o cliente/parceiro.
- **Regra de segurança**: sempre enviar no **header HTTP** sobre **HTTPS** — **nunca** na URL (`?api_key=...`), pois URLs ficam gravadas em logs de proxies, load balancers e histórico.

---

## 4. Payloads JSON vs XML e Content Negotiation

- **`Content-Type`**: avisa o servidor qual formato está no **body enviado** (`application/json`, `application/xml`). Enviar errado pode gerar `415 Unsupported Media Type` ou `400`.
- **`Accept`**: informa ao servidor qual formato você deseja **receber** na resposta.
- **JSON**: mais leve, nativo em REST/web, validado via **OpenAPI / JSON Schema**.
- **XML**: muito presente em ERPs legados, SOAP, NF-e e bancos; exige atenção a **namespaces**, **encoding UTF-8**, validação por **XSD** e **segurança contra XXE** (*XML External Entity* — sempre desabilitar DTD/entidades externas no parser!).
- **Datas em APIs**: trafegue sempre em **ISO-8601 com timezone/UTC** (`2026-06-01T12:00:00Z`) para evitar bugs de fuso horário entre sistemas.

---

## 5. Paginação: Offset/Limit vs Cursor (Keyset)

### Offset / Limit (`GET /orders?offset=40000&limit=100`)
- Simples de implementar e permite pular para "página 50".
- **Problemas graves em integrações grandes**:
  1. **Performance degrada linearmente**: `OFFSET 40000` obriga o SQL Server a varrer e descartar 40.000 linhas no índice.
  2. **Inconsistência (drift)**: se um pedido novo entra enquanto você pagina, registros podem aparecer **duplicados** ou ser **pulados**!

### Cursor / Keyset Pagination (`GET /orders?cursor=102&limit=100`)
- A API retorna `next_cursor` (ex.: último `PedidoId` ou token opaco em Base64) e a query no SQL Server executa:
  ```sql
  SELECT TOP (100) PedidoId, ClienteId, ValorTotal
  FROM Pedidos
  WHERE PedidoId > @CursorId
  ORDER BY PedidoId ASC;
  ```
- **Vantagens**: performance **constante `O(log N)`** via `Index Seek` e estabilidade em sincronizações contínuas.

---

## 6. Idempotência, Timeouts e Retentativas Seguras

### O problema clássico do Timeout em Integrações
Seu sistema envia `POST /payments` → aguarda 5 segundos → dá **Read Timeout**.
**Pergunta fatal:** o parceiro cobrou o cliente ou a requisição caiu antes de chegar lá? **Você não sabe!**

### Solução: `Idempotency-Key`
1. Antes de chamar o parceiro, seu sistema gera um UUID único para aquela operação lógica (`Idempotency-Key: pay-order-105-attempt-1`) e persiste localmente.
2. O servidor parceiro verifica a chave em uma tabela com índice **`UNIQUE`** no banco:
   - **Primeira vez**: processa a cobrança, salva `(IdempotencyKey, PayloadHash, StatusCode, ResponseBody)` na mesma transação e retorna `201 Created`.
   - **Retry com mesmo payload**: não cobra de novo! Devolve a resposta salva + `X-Idempotent-Replay: true`.
   - **Mesma chave com payload diferente**: retorna **`409 Conflict`** protegendo contra bug do cliente.

### Estratégia completa de Timeouts e Retries
1. **Configure sempre dois timeouts**: *Connect Timeout* (curto, ex.: 2–3s) e *Read Timeout* (ex.: 5–15s). Nunca deixe timeout infinito (trava threads e esgota pool de conexões!).
2. **Retente apenas falhas transitórias**: timeouts/erros de rede, `429`, `502`, `503`, `504` (e eventualmente `500` se a operação for idempotente). **Nunca** retente `400`, `403`, `404`, `409`, `422`.
3. **Exponential Backoff + Jitter**: aumente o intervalo entre tentativas (`1s → 2s → 4s → 8s`) somando um atraso aleatório (*jitter*) para evitar **Retry Storm / Thundering Herd** (milhares de clientes batendo no mesmo milissegundo e derrubando o parceiro).
4. **Respeite `Retry-After`** em respostas `429` e `503`.
5. **Circuit Breaker**: se o parceiro está falhando consistentemente (ex.: >50% de erros), abra o circuito para falhar rápido sem saturar threads, e teste periodicamente (*half-open*).
6. **DLQ (Dead-Letter Queue) + Transactional Outbox**:
   - **Outbox**: grave o pedido + o evento de integração na **mesma transação SQL Server** (sem chamar HTTP dentro da transação!). Um worker separado envia o evento à API.
   - **DLQ**: se esgotar todas as retentativas ou falhar com `422`, mova para uma fila/tabela de falhas com alerta e reprocessamento seguro depois da correção.
7. **Observabilidade**: propague **`X-Correlation-Id`** em todos os logs e chamadas para rastrear uma transação do começo ao fim entre microsserviços.

---

## Como responder em entrevistas de Troubleshooting
*"A integração de pedidos começou a dar `504 Gateway Timeout` e alguns clientes reclamaram de pedido duplicado. Como você investiga e corrige?"*
1. **Rastreio**: pego o `X-Correlation-Id` nos logs estruturados para ver em qual etapa estourou o tempo e quantos retries ocorreram.
2. **Causa da duplicidade**: o cliente retentou após o `504` sem `Idempotency-Key` (o destino processou lento, mas commitou!).
3. **Causa do `504`**: verifico no banco/APM do destino se há query não-SARGable, bloqueio (`blocking`), payload sem paginação ou *retry storm* sobrecarregando o serviço.
4. **Correção definitiva**: implementar `Idempotency-Key` com constraint `UNIQUE`, ajustar timeouts + Exponential Backoff com Jitter, otimizar a query/paginação no SQL Server e mover integrações não-síncronas para padrão Outbox + fila/DLQ.
