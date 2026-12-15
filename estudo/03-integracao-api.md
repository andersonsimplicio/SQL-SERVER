# 03. Integração via API — Do Básico ao Troubleshooting

Este módulo começa relembrando a anatomia de uma chamada HTTP e evolui até os conceitos de confiabilidade, contratos e troubleshooting cobrados em entrevistas (e praticados nas 8 missões do **Lab API & HTTP**).

---

## 1. Visão Geral Visual & Anatomia de uma Requisição HTTP

Antes de entrar nos detalhes, observe no diagrama abaixo o **ciclo completo de uma integração resiliente** (autenticação JWT, `Idempotency-Key`, falha transitória `503`, *Exponential Backoff + Jitter*, replay idempotente, `409 Conflict` e resumo dos códigos `2xx`/`4xx`/`5xx`):

![Fluxo de Integração via API Resiliente: Idempotência, Status Codes, Backoff + Jitter e Retry](./img/05-api-resiliente-idempotencia.jpg)

Quando um sistema (ex.: seu ERP ou backend) conversa com outro via API REST, ele troca mensagens com 4 peças:

```text
REQUISIÇÃO (Cliente -> Servidor)              RESPOSTA (Servidor -> Cliente)
├── Método HTTP (GET, POST, PATCH...)         ├── Código de Status (200, 201, 401, 422, 503...)
├── URL / Rota (/v1/orders?limit=2)           ├── Headers (Content-Type, Retry-After, X-Correlation-Id)
├── Headers (Authorization, Content-Type...)  └── Body (JSON ou XML, ou vazio no 204)
└── Body (JSON ou XML, quando envia dados)
```

---

## 2. Métodos HTTP: Quando usar cada um?

| Método | Para que serve | Seguro (só leitura)? | Idempotente (repetir = mesmo estado)? |
| :--- | :--- | :---: | :---: |
| `GET` | Consultar 1 recurso ou lista | Sim | Sim |
| `POST` | Criar novo recurso ou disparar ação | Não | **Não** (use `Idempotency-Key`!) |
| `PUT` | Substituir o recurso **inteiro** | Não | Sim |
| `PATCH` | Atualizar **apenas alguns campos** | Não | Depende |
| `DELETE` | Remover recurso | Não | Sim (recurso continua removido) |

> **Exemplo rápido (`PUT` vs `PATCH`):** para mudar só o `status` do pedido `108` para `'PAGO'`, use **`PATCH /orders/108`** com `{"status": "PAGO"}`. Se usar `PUT` com apenas 1 campo, a API exige todos os campos obrigatórios (substituição completa).

---

## 3. Códigos de Status HTTP — Guia de Diagnóstico Rápido

Pense nas centenas como "de quem é a culpa":
- **`2xx` (Deu certo!)**
  - `200 OK` (sucesso com resposta), `201 Created` (criado + header `Location`), `204 No Content` (sucesso sem corpo, comum em `DELETE`).
- **`4xx` (Erro do Cliente — quase nunca retentar cegamente!)**
  - **`400 Bad Request`**: sintaxe errada (JSON quebrado, parâmetro inválido).
  - **`401 Unauthorized`**: **autenticação falhou** (*"quem é você?"* — token ausente, inválido ou expirado). Ação: renovar token.
  - **`403 Forbidden`**: **autorização falhou** (*"sei quem você é, mas não tem permissão/escopo"*).
  - **`404 Not Found`**: rota ou ID não existe.
  - **`409 Conflict`**: conflito com estado atual (duplicidade ou `Idempotency-Key` reutilizada com payload diferente).
  - **`422 Unprocessable Entity`**: JSON válido, mas regra de negócio rejeitou (ex.: `amount: -50`).
  - **`429 Too Many Requests`**: limite de chamadas excedido (*Rate Limit*). **Pode retentar**, respeitando `Retry-After`!
- **`5xx` (Erro no Servidor / Rede — candidatos a retry!)**
  - `500 Internal Server Error` (falha inesperada), `502 Bad Gateway`, `503 Service Unavailable`, `504 Gateway Timeout`.

---

## 4. Autenticação: OAuth 2.0 / JWT vs API Key

- **OAuth 2.0 (`client_credentials`) + JWT (`Authorization: Bearer <token>`)**: padrão moderno para integrações sistema-a-sistema. O cliente troca `client_id`/`client_secret` por um **token temporário** (ex.: 15–60 min) com escopos específicos (`orders:read`, `payments:write`).
  - **Cuidado**: o JWT é **assinado**, não criptografado — qualquer um pode decodificar o payload em Base64; nunca guarde segredos lá dentro!
- **API Key (`X-API-Key`)**: chave estática comum em parceiros/legados. **Sempre** trafegue no **header** sobre **HTTPS** — nunca na URL (`?api_key=...`), pois vaza em logs!

---

## 5. Payloads JSON vs XML (`Content-Type` e `Accept`)

- **`Content-Type`**: avisa qual formato você está **enviando** no body (`application/json` ou `application/xml`).
- **`Accept`**: avisa qual formato você quer **receber** na resposta.
- **JSON**: padrão REST moderno, leve, contrato via OpenAPI / JSON Schema.
- **XML**: comum em ERPs antigos, SOAP e notas fiscais; exige cuidado com encoding UTF-8, namespaces, XSD e **prevenção contra XXE** (desabilitar entidades externas no parser!).

---

## 6. Paginação: Offset/Limit vs Cursor (Keyset)

- **Offset (`?offset=40000&limit=100`)**: simples, mas fica cada vez mais lento (o banco lê e joga fora 40.000 linhas) e **duplica ou pula itens** se entrarem pedidos novos durante a sincronização.
- **Cursor / Keyset (`?cursor=102&limit=100`)**: envia o último ID lido; no SQL Server vira `WHERE PedidoId > @cursor ORDER BY PedidoId` — faz **`Index Seek` constante (`O(log N)`)** e não perde registros!

---

## 7. Idempotência, Timeouts e Retentativas Seguras

### Por que a `Idempotency-Key` salva você de cobranças duplicadas?
Imagine que seu sistema chama `POST /payments` e recebe **timeout** após 5 segundos. O parceiro cobrou ou a requisição caiu antes? **Você não sabe.**
- **Sem idempotência**: se você retentar o `POST`, o cliente pode ser cobrado **2 vezes**.
- **Com `Idempotency-Key`** (um UUID único gerado antes da tentativa): o servidor grava essa chave em uma coluna **`UNIQUE`** no banco junto com o hash do payload e o resultado:
  - Se o retry chegar com a **mesma chave e mesmo payload** → devolve o resultado salvo (`X-Idempotent-Replay: true`) sem cobrar de novo!
  - Se chegar com a **mesma chave e payload diferente** → devolve **`409 Conflict`**.

### Checklist de Resiliência em Integrações
1. **Timeouts explícitos** (Connect Timeout + Read Timeout) — nunca infinito!
2. **Retry seletivo**: apenas em falhas transitórias (timeout/rede, `429`, `502`, `503`, `504`). Nunca em `400`/`403`/`404`/`422`.
3. **Exponential Backoff + Jitter**: aumentar a espera (`1s → 2s → 4s`) + atraso aleatório (*jitter*) para evitar derrubar o parceiro (*Retry Storm*).
4. **Respeitar `Retry-After`** quando vier em `429`/`503`.
5. **Circuit Breaker**: interrompe temporariamente chamadas quando o destino está fora do ar.
6. **Transactional Outbox + DLQ (Dead-Letter Queue)**: grava no SQL Server o pedido + evento na mesma transação (nunca chamar HTTP dentro da transação!), envia via worker e joga falhas definitivas para uma DLQ com alerta e **`X-Correlation-Id`** nos logs.

---

## Próximo Passo Prático
Abra a aba **Lab API & HTTP** e execute as **8 Missões Práticas** para ver `401`, `403`, `400`, `422`, `409`, `X-Idempotent-Replay`, XML, Cursor e `503 + Retry-After` acontecendo ao vivo!
