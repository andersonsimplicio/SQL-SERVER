# 03. Integração via API — Do Básico ao Troubleshooting

Este módulo começa relembrando a anatomia de uma chamada HTTP e evolui até os conceitos de **autenticação, contratos, paginação em escala, idempotência, resiliência e troubleshooting** cobrados em entrevistas (e praticados ao vivo nas 8 missões do **Lab API & HTTP**).

---

## 1. Visão Geral Visual & Anatomia de uma Requisição HTTP

Antes de entrar nos detalhes, observe no diagrama abaixo o **ciclo completo de uma integração resiliente** (autenticação JWT, `Idempotency-Key`, falha transitória `503`, *Exponential Backoff + Jitter*, replay idempotente, `409 Conflict` e resumo dos códigos `2xx`/`4xx`/`5xx`):

![Fluxo de Integração via API Resiliente: Idempotência, Status Codes, Backoff + Jitter e Retry](./img/05-api-resiliente-idempotencia.jpg)

Quando um sistema (ex.: seu ERP ou backend) conversa com outro via API REST, ele troca mensagens compostas por 4 peças:

```text
REQUISIÇÃO (Cliente -> Servidor)              RESPOSTA (Servidor -> Cliente)
├── Método HTTP (GET, POST, PATCH...)         ├── Código de Status (200, 201, 401, 422, 503...)
├── URL / Rota (/v1/orders?limit=2)           ├── Headers (Content-Type, Retry-After, X-Correlation-Id)
├── Headers (Authorization, Content-Type...)  └── Body (JSON ou XML, ou vazio no 204)
└── Body (JSON ou XML, quando envia dados)
```

---

## 2. Métodos HTTP, Autenticação & Paginação em Escala

O infográfico abaixo resume os três pilares que mais geram confusão técnica em integrações reais (e que caem direto em entrevistas): **Auth (`OAuth 2.0/JWT` vs. `API Key`)**, **Semântica HTTP (`PUT` vs. `PATCH`, `Content-Type` vs. `Accept`)** e **Paginação (`Offset` vs. `Cursor/Keyset`)**:

![API REST na Prática: Autenticação OAuth 2.0/JWT vs API Key, PUT vs PATCH, Content-Type vs Accept e Paginação Offset vs Cursor](./img/03-api-auth-paginacao-http.jpg)

### Métodos HTTP: Quando usar cada um?

| Método | Para que serve | Seguro (só leitura)? | Idempotente (repetir = mesmo estado)? |
| :--- | :--- | :---: | :---: |
| `GET` | Consultar 1 recurso ou lista | Sim | Sim |
| `POST` | Criar novo recurso ou disparar ação | Não | **Não** (proteja com `Idempotency-Key`!) |
| `PUT` | Substituir o recurso **inteiro** | Não | Sim |
| `PATCH` | Atualizar **apenas alguns campos** | Não | Depende |
| `DELETE` | Remover recurso | Não | Sim (recurso continua removido) |

> **Exemplo rápido (`PUT` vs. `PATCH`):** para mudar apenas o `status` do pedido `108` para `'PAGO'`, use **`PATCH /orders/108`** com `{"status": "PAGO"}`. Se usar `PUT` enviando só 1 campo, a API exige todos os campos obrigatórios (substituição integral) ou sobrescreve os demais com vazio/padrão!

---

## 3. Códigos de Status HTTP — Guia de Diagnóstico Rápido

Pense nas centenas como **"de quem é a responsabilidade e devo retentar?"**:

| Faixa / Código | Significado | Cenário típico | Fazer Retry? |
| :--- | :--- | :--- | :--- |
| **`200` / `201` / `204`** | Sucesso | `200 OK` com corpo; `201 Created` (+ header `Location`); `204 No Content` (sem corpo, comum em `DELETE`) | Não |
| **`400 Bad Request`** | Sintaxe inválida | JSON malformado, tipo de campo errado ou parâmetro de query inválido | **Não** (corrigir payload) |
| **`401 Unauthorized`** | Falha de **autenticação** (*"quem é você?"*) | Token ausente, inválido ou expirado | Só **após renovar o token** |
| **`403 Forbidden`** | Falha de **autorização** (*"sei quem você é, mas sem permissão"*) | Token válido sem escopo/role (ex.: token *read-only* tentando `POST`/`DELETE`) | **Não** |
| **`404 Not Found`** | Recurso inexistente | Rota errada ou ID não encontrado | **Não** |
| **`409 Conflict`** | Conflito de estado | Duplicidade ou `Idempotency-Key` reutilizada com payload divergente | **Não** (reconciliar estado) |
| **`422 Unprocessable`** | Regra de negócio / validação | JSON válido, mas valor negativo (`amount: -50`) ou transição de status proibida | **Não** (corrigir dados) |
| **`429 Too Many Req`** | *Rate Limit* excedido | Muitas chamadas em pouco tempo | **Sim**, respeitando `Retry-After` |
| **`500`/`502`/`503`/`504`** | Falha no servidor / gateway / timeout | Instabilidade upstream ou manutenção | **Sim** (Backoff + Jitter + Idempotência) |

---

## 4. Autenticação: OAuth 2.0 / JWT vs. API Key

- **OAuth 2.0 (`client_credentials`) + JWT (`Authorization: Bearer <token>`):** padrão moderno para integrações sistema-a-sistema (*M2M*). A aplicação troca `client_id`/`client_secret` por um **token temporário** (ex.: 15–60 min) com escopos restritos (`orders:read`, `payments:write`).
- **Armadilha clássica do JWT:** um JWT (`Header.Payload.Signature`) é **assinado**, **NÃO criptografado**! Qualquer pessoa consegue decodificar o payload em Base64 — nunca coloque senhas, chaves privadas ou dados sensíveis dentro do payload!
- **API Key (`X-API-Key`):** chave estática comum em ERPs legados e parceiros. **Sempre** trafegue no **header** sobre **HTTPS** — nunca na URL (`?api_key=...`), pois URLs ficam gravadas em texto puro em logs de proxy, CDN e histórico!

---

## 5. Payloads JSON vs. XML (`Content-Type` e `Accept`)

- **`Content-Type`:** avisa ao servidor qual formato você está **enviando** no body (`application/json` ou `application/xml`).
- **`Accept`:** avisa ao servidor qual formato você quer **receber** na resposta (negociação de conteúdo — ex.: `Accept: application/xml`).
- **JSON:** padrão REST moderno, leve, contrato documentado com **OpenAPI (Swagger)** / **JSON Schema**.
- **XML:** muito presente em ERPs legados, SOAP e NF-e; exige atenção com encoding `UTF-8`, *namespaces*, validação via **XSD** e **segurança contra XXE (*XML External Entity*)** — sempre desabilitar entidades externas no parser XML!

---

## 6. Paginação: Offset/Limit vs. Cursor (Keyset)

- **Offset (`?offset=40000&limit=100`):** fácil de implementar, mas degrada gravemente em páginas altas (o banco lê e descarta 40.000 linhas a cada requisição) e **duplica ou pula registros** se entrarem pedidos novos durante a sincronização.
- **Cursor / Keyset (`?cursor=102&limit=100`):** o cliente envia o último ID/timestamp recebido; no SQL Server isso vira uma query SARGable com **`Index Seek` constante (`O(log N)`)** e consistência total:

```sql
-- Paginação por Cursor (Keyset) no SQL Server: rápida mesmo na página 10.000!
SELECT TOP (100) PedidoId, ClienteId, DataPedido, ValorTotal
FROM Pedidos
WHERE PedidoId > @UltimoPedidoId
ORDER BY PedidoId ASC;
```

---

## 7. Idempotência, Timeouts e Retentativas Seguras

### Por que a `Idempotency-Key` salva você de cobranças duplicadas?

Imagine que seu backend chama `POST /payments` e recebe **timeout** após 5 segundos. O gateway processou a cobrança ou a chamada caiu no meio do caminho? **Você não sabe.**

- **Sem idempotência:** retentar o `POST` pode cobrar o cliente **2 vezes**.
- **Com `Idempotency-Key` (UUID único gerado antes da 1ª tentativa):** o servidor persiste essa chave em uma coluna **`UNIQUE`** no banco junto com o **hash do payload** e o resultado:
  - **Mesma chave + mesmo payload** → devolve o resultado salvo (`X-Idempotent-Replay: true`) sem reprocessar!
  - **Mesma chave + payload diferente** → devolve **`409 Conflict`** protegendo contra corrupção acidental.

### Checklist de Resiliência em Integrações

1. **Timeouts explícitos** (*Connect Timeout* + *Read Timeout*) — nunca deixe chamadas HTTP sem timeout!
2. **Retry seletivo:** apenas em falhas transitórias (timeout/rede, `429`, `502`, `503`, `504`). Jamais faça retry cego em `400`/`403`/`404`/`422`.
3. **Exponential Backoff + Jitter:** aumente a espera (`1s → 2s → 4s`) somando atraso aleatório (*jitter*) para evitar derrubar um parceiro se recuperando (*Retry Storm* / *Thundering Herd*).
4. **Respeite `Retry-After`:** se vier em `429` ou `503`, aguarde exatamente o tempo solicitado.
5. **Circuit Breaker:** interrompe temporariamente chamadas quando o destino está consistentemente fora do ar, evitando esgotar threads e conexões.
6. **Transactional Outbox + DLQ (*Dead-Letter Queue*):** grave o pedido e o evento de integração **na mesma transação do SQL Server** (nunca chame HTTP dentro da transação SQL!), envie via *worker* assíncrono e encaminhe falhas definitivas para uma DLQ com alerta e **`X-Correlation-Id`** nos logs para rastreabilidade ponta a ponta.

---

## Próximo Passo Prático

Abra a aba **Lab API & HTTP** e execute as **8 Missões Práticas** para ver `401`, `403`, `400`, `422`, `409`, `X-Idempotent-Replay`, XML, Cursor e `503 + Retry-After` acontecendo ao vivo!
