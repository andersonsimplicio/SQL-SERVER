"""Real Mock Integration API & 8 Interactive Troubleshooting Missions.

Implements real HTTP integration endpoints under `/mock-api/v1/...`:
- Authentication: Bearer token (admin / readonly / expired) & X-API-Key
- Status codes: 200, 201, 204, 400, 401, 403, 404, 409, 422, 429, 500, 503
- Payloads: JSON & XML (Accept / Content-Type negotiation)
- Pagination: offset/limit AND cursor/keyset
- Idempotency: Idempotency-Key replay (200/201 with X-Idempotent-Replay: true) & 409 Conflict on payload mismatch
- Transient failure simulation: flaky endpoint returning 503 + Retry-After on first attempt, succeeding on retry
"""

from __future__ import annotations

import hashlib
import json
import threading
import xml.etree.ElementTree as ET
from typing import Any
from urllib.parse import parse_qs, urlparse


VALID_TOKENS = {
    "tok-admin-2026": {"sub": "erp-integrator", "scopes": ["orders:read", "orders:write", "orders:delete", "payments:write"]},
    "tok-readonly-2026": {"sub": "bi-reporter", "scopes": ["orders:read"]},
}
EXPIRED_TOKENS = {"tok-expired-2025"}
VALID_API_KEYS = {
    "ak-partner-999": {"sub": "legacy-xml-erp", "scopes": ["orders:read", "orders:write"]},
}


API_MISSIONS: list[dict[str, Any]] = [
    {
        "id": "api-01",
        "title": "1. Diagnóstico 401 vs 403 (Autenticação e Escopo)",
        "difficulty": "Fácil",
        "topic": "Auth / Bearer Token",
        "scenario": (
            "A requisição abaixo está retornando `401 Unauthorized` (token expirado) e, se usar o token somente leitura, "
            "retorna `403 Forbidden` ao tentar criar um pedido. Corrija o header `Authorization` usando o token com escopo de escrita "
            "(`Bearer tok-admin-2026`) para criar o pedido com sucesso (`201 Created`)."
        ),
        "hint": "Troque `tok-expired-2025` por `tok-admin-2026` no header `Authorization`.",
        "preset": {
            "method": "POST",
            "path": "/mock-api/v1/orders",
            "headers": {
                "Authorization": "Bearer tok-expired-2025",
                "Content-Type": "application/json",
            },
            "body": json.dumps({"customer_id": 1, "amount": 1500.0, "currency": "BRL"}, indent=2),
        },
        "expected": {"status": 201, "method": "POST", "path_prefix": "/mock-api/v1/orders"},
        "explanation": (
            "`401` indica token ausente/expirado/inválido (autenticação). `403` indica token válido, mas sem permissão/escopo (`orders:write`). "
            "Com `tok-admin-2026` o recurso é criado com `201 Created`."
        ),
    },
    {
        "id": "api-02",
        "title": "2. Validação 400 (JSON inválido) vs 422 (Regra de Negócio)",
        "difficulty": "Fácil",
        "topic": "Status Codes 400 vs 422",
        "scenario": (
            "Teste enviar o payload atual (que tem `amount: -50` e `currency: 'XYZ'`) e veja o `422 Unprocessable Entity` com os detalhes dos campos. "
            "Depois corrija o payload (`amount > 0` e `currency: 'BRL'`) para obter `201 Created`!"
        ),
        "hint": "Altere `amount` para um valor positivo (ex.: `450.00`) e `currency` para `'BRL'` ou `'USD'`.",
        "preset": {
            "method": "POST",
            "path": "/mock-api/v1/orders",
            "headers": {
                "Authorization": "Bearer tok-admin-2026",
                "Content-Type": "application/json",
            },
            "body": json.dumps({"customer_id": 2, "amount": -50, "currency": "XYZ"}, indent=2),
        },
        "expected": {"status": 201, "method": "POST", "path_prefix": "/mock-api/v1/orders"},
        "explanation": (
            "`400 Bad Request` serve para JSON malformado/erro sintático. `422 Unprocessable Entity` indica JSON bem-formado que falhou na validação de domínio."
        ),
    },
    {
        "id": "api-03",
        "title": "3. Idempotência em Pagamentos (Idempotency-Key)",
        "difficulty": "Médio",
        "topic": "Idempotência & 409 Conflict",
        "scenario": (
            "Envie uma cobrança para `POST /mock-api/v1/payments` **duas vezes seguidas** com a mesma `Idempotency-Key` e o mesmo payload. "
            "Na 2ª chamada, o servidor deve responder com `X-Idempotent-Replay: true` sem duplicar a cobrança! "
            "(Bônus: experimente mudar o `amount` mantendo a mesma chave e observe o `409 Conflict`.)"
        ),
        "hint": "Clique em 'Enviar Requisição' uma vez (cria `201`), depois clique uma segunda vez sem alterar nada para receber `X-Idempotent-Replay: true`.",
        "preset": {
            "method": "POST",
            "path": "/mock-api/v1/payments",
            "headers": {
                "Authorization": "Bearer tok-admin-2026",
                "Content-Type": "application/json",
                "Idempotency-Key": "pay-order-105-attempt-1",
            },
            "body": json.dumps({"order_id": 105, "amount": 3200.0, "method": "PIX"}, indent=2),
        },
        "expected": {"require_header": ("X-Idempotent-Replay", "true"), "method": "POST", "path_prefix": "/mock-api/v1/payments"},
        "explanation": (
            "A `Idempotency-Key` garante que retries após timeouts de rede não gerem cobranças duplicadas. "
            "Reutilizar a mesma chave com payload diferente retorna `409 Conflict`."
        ),
    },
    {
        "id": "api-04",
        "title": "4. Atualização Parcial com PATCH vs PUT",
        "difficulty": "Fácil",
        "topic": "HTTP Methods",
        "scenario": (
            "Atualize **apenas** o campo `status` do pedido `108` para `'PAGO'` usando o verbo HTTP adequado para atualização parcial (`PATCH`) "
            "em `/mock-api/v1/orders/108`."
        ),
        "hint": "Mude o método de `PUT` para `PATCH` (um `PUT` parcial falha com `422` por faltar campos obrigatórios do recurso completo).",
        "preset": {
            "method": "PUT",
            "path": "/mock-api/v1/orders/108",
            "headers": {
                "Authorization": "Bearer tok-admin-2026",
                "Content-Type": "application/json",
            },
            "body": json.dumps({"status": "PAGO"}, indent=2),
        },
        "expected": {"status": 200, "method": "PATCH", "path_prefix": "/mock-api/v1/orders/108"},
        "explanation": (
            "`PUT` exige a representação completa do recurso (substituição total). `PATCH` aplica modificações parciais sem sobrescrever outros campos."
        ),
    },
    {
        "id": "api-05",
        "title": "5. Paginação por Cursor (Keyset Pagination)",
        "difficulty": "Médio",
        "topic": "Paginação",
        "scenario": (
            "Faça primeiro uma chamada em `GET /mock-api/v1/orders?limit=2` e observe o `next_cursor` retornado no JSON. "
            "Em seguida, busque a **2ª página** passando `?limit=2&cursor=<valor_do_next_cursor>`."
        ),
        "hint": "Execute primeiro `?limit=2`, copie o `next_cursor` (ex.: `102`) e envie `GET /mock-api/v1/orders?limit=2&cursor=102`.",
        "preset": {
            "method": "GET",
            "path": "/mock-api/v1/orders?limit=2",
            "headers": {
                "Authorization": "Bearer tok-readonly-2026",
            },
            "body": "",
        },
        "expected": {"status": 200, "method": "GET", "require_query_param": "cursor"},
        "explanation": (
            "Paginação por cursor (`WHERE id > cursor`) mantém performance O(log N) via Index Seek no SQL Server e evita duplicar/pular registros quando novos dados entram."
        ),
    },
    {
        "id": "api-06",
        "title": "6. Integração Legada com XML + API Key",
        "difficulty": "Médio",
        "topic": "XML & Content Negotiation & API Key",
        "scenario": (
            "Um ERP legado autentica via header `X-API-Key: ak-partner-999` e espera resposta em **XML** (`Accept: application/xml`). "
            "Configure os headers corretos para buscar `/mock-api/v1/orders/101` em formato XML."
        ),
        "hint": "Adicione `X-API-Key: ak-partner-999` e `Accept: application/xml` nos headers.",
        "preset": {
            "method": "GET",
            "path": "/mock-api/v1/orders/101",
            "headers": {
                "Accept": "application/json",
            },
            "body": "",
        },
        "expected": {"status": 200, "method": "GET", "require_content_type_contains": "application/xml"},
        "explanation": (
            "Content negotiation via `Accept: application/xml` e autenticação via header `X-API-Key` (nunca na querystring!) são comuns em integrações com ERPs legados."
        ),
    },
    {
        "id": "api-07",
        "title": "7. Tratamento de Falha Transitória 503 + Retry-After",
        "difficulty": "Médio",
        "topic": "Timeouts & Retentativas",
        "scenario": (
            "O endpoint `/mock-api/v1/flaky/sync?job_id=sync-2026` simula instabilidade: na 1ª tentativa retorna `503 Service Unavailable` "
            "com header `Retry-After: 2`. Envie a 1ª requisição para ver o erro transitório e faça a **retentativa** (2ª chamada com o mesmo `job_id`) até obter `200 OK`!"
        ),
        "hint": "Clique em 'Enviar Requisição' (receberá `503` + `Retry-After`), depois clique novamente para simular o retry bem-sucedido (`200 OK`).",
        "preset": {
            "method": "POST",
            "path": "/mock-api/v1/flaky/sync?job_id=sync-2026",
            "headers": {
                "Authorization": "Bearer tok-admin-2026",
                "Content-Type": "application/json",
                "Idempotency-Key": "sync-job-2026",
            },
            "body": json.dumps({"batch": "daily-orders"}, indent=2),
        },
        "expected": {"status": 200, "method": "POST", "path_prefix": "/mock-api/v1/flaky/sync"},
        "explanation": (
            "Erros `503`/`429` são transitórios: o cliente deve respeitar `Retry-After`, aplicar Exponential Backoff + Jitter e sempre usar `Idempotency-Key` para segurança."
        ),
    },
    {
        "id": "api-08",
        "title": "8. DELETE Idempotente e 404 Not Found",
        "difficulty": "Fácil",
        "topic": "DELETE & 204 vs 404",
        "scenario": (
            "Delete o pedido `113` (que está cancelado) usando `DELETE /mock-api/v1/orders/113` com token de admin (`tok-admin-2026`) "
            "para receber `204 No Content`. (Bônus: chame novamente e veja `404 Not Found` — o estado final do servidor permanece idêntico!)"
        ),
        "hint": "Troque o token para `tok-admin-2026` (o `tok-readonly-2026` retorna `403 Forbidden`) e execute `DELETE /mock-api/v1/orders/113`.",
        "preset": {
            "method": "DELETE",
            "path": "/mock-api/v1/orders/113",
            "headers": {
                "Authorization": "Bearer tok-readonly-2026",
            },
            "body": "",
        },
        "expected": {"status": 204, "method": "DELETE", "path_prefix": "/mock-api/v1/orders/113"},
        "explanation": (
            "`DELETE` bem-sucedido sem corpo de resposta retorna `204 No Content`. O método é idempotente quanto ao estado do servidor (o recurso continua ausente após múltiplas chamadas)."
        ),
    },
]


def _order_to_xml(order: dict[str, Any]) -> str:
    root = ET.Element("Order")
    for k, v in order.items():
        el = ET.SubElement(root, str(k))
        el.text = "" if v is None else str(v)
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode")


def _orders_list_to_xml(items: list[dict[str, Any]], next_cursor: int | None) -> str:
    root = ET.Element("OrdersResponse")
    if next_cursor is not None:
        nc = ET.SubElement(root, "NextCursor")
        nc.text = str(next_cursor)
    list_el = ET.SubElement(root, "Items")
    for o in items:
        item_el = ET.SubElement(list_el, "Order")
        for k, v in o.items():
            el = ET.SubElement(item_el, str(k))
            el.text = "" if v is None else str(v)
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode")


class MockApiService:
    """Thread-safe in-memory mock integration API with authentic REST/XML/Idempotency semantics."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        with self._lock:
            self._next_order_id = 200
            self._next_payment_id = 500
            self._orders: dict[int, dict[str, Any]] = {
                101: {"id": 101, "customer_id": 1, "status": "PAGO", "amount": 3700.0, "currency": "BRL"},
                102: {"id": 102, "customer_id": 2, "status": "PAGO", "amount": 1200.0, "currency": "BRL"},
                105: {"id": 105, "customer_id": 1, "status": "PAGO", "amount": 3200.0, "currency": "BRL"},
                108: {"id": 108, "customer_id": 4, "status": "PENDENTE", "amount": 1800.0, "currency": "BRL"},
                113: {"id": 113, "customer_id": 5, "status": "CANCELADO", "amount": 1500.0, "currency": "BRL"},
                116: {"id": 116, "customer_id": 9, "status": "PENDENTE", "amount": 2500.0, "currency": "BRL"},
            }
            self._idempotency_store: dict[str, dict[str, Any]] = {}
            self._flaky_attempts: dict[str, int] = {}

    def _authenticate(self, headers: dict[str, str]) -> tuple[dict[str, Any] | None, tuple[int, dict[str, Any]] | None]:
        low = {k.lower(): v.strip() for k, v in headers.items()}
        auth = low.get("authorization", "")
        api_key = low.get("x-api-key", "")

        if auth:
            if not auth.lower().startswith("bearer "):
                return None, (401, {"error": "invalid_auth_scheme", "message": "Use `Authorization: Bearer <token>`."})
            token = auth[7:].strip()
            if token in EXPIRED_TOKENS:
                return None, (401, {"error": "token_expired", "message": "Access token expirado. Renove via OAuth 2.0."})
            if token in VALID_TOKENS:
                return VALID_TOKENS[token], None
            return None, (401, {"error": "invalid_token", "message": "Token Bearer inválido."})

        if api_key:
            if api_key in VALID_API_KEYS:
                return VALID_API_KEYS[api_key], None
            return None, (401, {"error": "invalid_api_key", "message": "X-API-Key inválida."})

        return None, (401, {"error": "missing_credentials", "message": "Informe `Authorization: Bearer <token>` ou `X-API-Key`."})

    def _has_scope(self, principal: dict[str, Any], scope: str) -> bool:
        return scope in principal.get("scopes", [])

    def handle(
        self,
        method: str,
        raw_path: str,
        headers: dict[str, str],
        body_text: str,
    ) -> tuple[int, dict[str, str], str]:
        """Process a `/mock-api/v1/...` request and return `(status_code, response_headers, body_str)`."""
        method = method.upper()
        parsed = urlparse(raw_path)
        path = parsed.path.rstrip("/")
        qs = parse_qs(parsed.query)
        low_headers = {k.lower(): v.strip() for k, v in headers.items()}
        wants_xml = "application/xml" in low_headers.get("accept", "").lower() or "text/xml" in low_headers.get("accept", "").lower()
        corr_id = low_headers.get("x-correlation-id") or f"corr-{hashlib.sha1((method + raw_path).encode()).hexdigest()[:8]}"

        def resp_json(status: int, payload: Any, extra_headers: dict[str, str] | None = None) -> tuple[int, dict[str, str], str]:
            hdrs = {"Content-Type": "application/json; charset=utf-8", "X-Correlation-Id": corr_id}
            if extra_headers:
                hdrs.update(extra_headers)
            if status == 204:
                return 204, hdrs, ""
            return status, hdrs, json.dumps(payload, ensure_ascii=False, indent=2)

        def resp_xml(status: int, xml_body: str, extra_headers: dict[str, str] | None = None) -> tuple[int, dict[str, str], str]:
            hdrs = {"Content-Type": "application/xml; charset=utf-8", "X-Correlation-Id": corr_id}
            if extra_headers:
                hdrs.update(extra_headers)
            return status, hdrs, xml_body

        # Optional simulated failures via header for experimentation
        sim_fail = low_headers.get("x-simulate-status", "")
        if sim_fail == "429":
            return resp_json(429, {"error": "rate_limit_exceeded", "message": "Limite de requisições atingido."}, {"Retry-After": "3"})
        if sim_fail == "500":
            return resp_json(500, {"error": "internal_server_error", "message": "Erro inesperado no servidor."})

        principal, auth_err = self._authenticate(headers)
        if auth_err:
            status, payload = auth_err
            return resp_json(status, payload, {"WWW-Authenticate": 'Bearer realm="mock-api"'})
        assert principal is not None

        with self._lock:
            # --- 1. Flaky sync endpoint (503 on 1st call, 200 on retry) ---
            if path == "/mock-api/v1/flaky/sync" and method == "POST":
                if not self._has_scope(principal, "orders:write"):
                    return resp_json(403, {"error": "insufficient_scope", "required_scope": "orders:write"})
                job_id = (qs.get("job_id") or ["default"])[0]
                attempt = self._flaky_attempts.get(job_id, 0) + 1
                self._flaky_attempts[job_id] = attempt
                if attempt == 1:
                    return resp_json(
                        503,
                        {
                            "error": "service_unavailable",
                            "message": "Upstream temporariamente indisponível. Aplique backoff e retente.",
                            "attempt": attempt,
                            "job_id": job_id,
                        },
                        {"Retry-After": "2"},
                    )
                return resp_json(
                    200,
                    {
                        "status": "synced",
                        "job_id": job_id,
                        "attempt": attempt,
                        "idempotency_key": low_headers.get("idempotency-key"),
                        "message": "Sincronização concluída com sucesso após retentativa!",
                    },
                )

            # --- 2. Payments endpoint with Idempotency-Key ---
            if path == "/mock-api/v1/payments" and method == "POST":
                if not self._has_scope(principal, "payments:write"):
                    return resp_json(403, {"error": "insufficient_scope", "required_scope": "payments:write"})
                try:
                    data = json.loads(body_text) if body_text.strip() else None
                except json.JSONDecodeError:
                    return resp_json(400, {"error": "malformed_json", "message": "Corpo JSON inválido (erro de sintaxe)."})
                if not isinstance(data, dict):
                    return resp_json(400, {"error": "invalid_payload", "message": "Esperado objeto JSON."})

                idem_key = low_headers.get("idempotency-key", "")
                payload_hash = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()

                if idem_key and idem_key in self._idempotency_store:
                    saved = self._idempotency_store[idem_key]
                    if saved["hash"] != payload_hash:
                        return resp_json(
                            409,
                            {
                                "error": "idempotency_conflict",
                                "message": "Esta `Idempotency-Key` já foi usada com um payload diferente!",
                                "idempotency_key": idem_key,
                            },
                        )
                    return resp_json(saved["status"], saved["response"], {"X-Idempotent-Replay": "true"})

                errors = []
                if not isinstance(data.get("order_id"), int):
                    errors.append("`order_id` deve ser inteiro.")
                if not isinstance(data.get("amount"), (int, float)) or data["amount"] <= 0:
                    errors.append("`amount` deve ser maior que zero.")
                if data.get("method") not in ("PIX", "CARTAO", "BOLETO"):
                    errors.append("`method` deve ser PIX, CARTAO ou BOLETO.")
                if errors:
                    return resp_json(422, {"error": "validation_failed", "details": errors})

                pid = self._next_payment_id
                self._next_payment_id += 1
                created = {
                    "payment_id": pid,
                    "order_id": data["order_id"],
                    "amount": float(data["amount"]),
                    "method": data["method"],
                    "status": "APROVADO",
                    "idempotency_key": idem_key or None,
                }
                if idem_key:
                    self._idempotency_store[idem_key] = {"hash": payload_hash, "status": 201, "response": created}
                return resp_json(201, created, {"X-Idempotent-Replay": "false"})

            # --- 3. Orders collection: GET (offset & cursor pagination) and POST ---
            if path == "/mock-api/v1/orders":
                if method == "GET":
                    if not self._has_scope(principal, "orders:read"):
                        return resp_json(403, {"error": "insufficient_scope", "required_scope": "orders:read"})
                    ordered = [self._orders[k] for k in sorted(self._orders.keys())]
                    try:
                        limit = max(1, min(50, int((qs.get("limit") or ["10"])[0])))
                    except ValueError:
                        return resp_json(400, {"error": "invalid_query", "message": "`limit` deve ser inteiro."})

                    if "cursor" in qs:
                        try:
                            cursor_id = int(qs["cursor"][0])
                        except ValueError:
                            return resp_json(400, {"error": "invalid_cursor", "message": "`cursor` deve ser inteiro."})
                        filtered = [o for o in ordered if o["id"] > cursor_id]
                        page_items = filtered[:limit]
                        next_cursor = page_items[-1]["id"] if len(filtered) > limit else None
                        if wants_xml:
                            return resp_xml(200, _orders_list_to_xml(page_items, next_cursor))
                        return resp_json(
                            200,
                            {
                                "pagination_mode": "cursor",
                                "limit": limit,
                                "cursor": cursor_id,
                                "next_cursor": next_cursor,
                                "has_more": next_cursor is not None,
                                "items": page_items,
                            },
                        )

                    try:
                        offset = max(0, int((qs.get("offset") or ["0"])[0]))
                    except ValueError:
                        return resp_json(400, {"error": "invalid_offset", "message": "`offset` deve ser inteiro."})
                    page_items = ordered[offset : offset + limit]
                    next_cursor = page_items[-1]["id"] if (offset + limit) < len(ordered) else None
                    if wants_xml:
                        return resp_xml(200, _orders_list_to_xml(page_items, next_cursor))
                    return resp_json(
                        200,
                        {
                            "pagination_mode": "offset",
                            "offset": offset,
                            "limit": limit,
                            "total": len(ordered),
                            "next_cursor": next_cursor,
                            "items": page_items,
                        },
                    )

                if method == "POST":
                    if not self._has_scope(principal, "orders:write"):
                        return resp_json(403, {"error": "insufficient_scope", "required_scope": "orders:write"})
                    try:
                        data = json.loads(body_text) if body_text.strip() else None
                    except json.JSONDecodeError:
                        return resp_json(400, {"error": "malformed_json", "message": "JSON malformado (400 Bad Request)."})
                    if not isinstance(data, dict):
                        return resp_json(400, {"error": "invalid_body", "message": "Body deve ser um objeto JSON."})

                    errors = []
                    if not isinstance(data.get("customer_id"), int) or data["customer_id"] <= 0:
                        errors.append("`customer_id` deve ser inteiro positivo.")
                    if not isinstance(data.get("amount"), (int, float)) or data["amount"] <= 0:
                        errors.append("`amount` deve ser numérico e maior que 0.")
                    if data.get("currency") not in ("BRL", "USD", "EUR"):
                        errors.append("`currency` deve ser BRL, USD ou EUR.")
                    if errors:
                        return resp_json(422, {"error": "unprocessable_entity", "details": errors})

                    oid = self._next_order_id
                    self._next_order_id += 1
                    order = {
                        "id": oid,
                        "customer_id": data["customer_id"],
                        "status": data.get("status", "PENDENTE"),
                        "amount": float(data["amount"]),
                        "currency": data["currency"],
                    }
                    self._orders[oid] = order
                    if wants_xml:
                        return resp_xml(201, _order_to_xml(order), {"Location": f"/mock-api/v1/orders/{oid}"})
                    return resp_json(201, order, {"Location": f"/mock-api/v1/orders/{oid}"})

            # --- 4. Single Order: GET, PUT, PATCH, DELETE ---
            if path.startswith("/mock-api/v1/orders/"):
                id_part = path.split("/")[-1]
                if not id_part.isdigit():
                    return resp_json(400, {"error": "invalid_id", "message": "ID do pedido deve ser numérico."})
                oid = int(id_part)

                if method == "GET":
                    if not self._has_scope(principal, "orders:read"):
                        return resp_json(403, {"error": "insufficient_scope", "required_scope": "orders:read"})
                    order = self._orders.get(oid)
                    if not order:
                        return resp_json(404, {"error": "not_found", "message": f"Pedido {oid} não encontrado."})
                    if wants_xml:
                        return resp_xml(200, _order_to_xml(order))
                    return resp_json(200, order)

                if method == "PUT":
                    if not self._has_scope(principal, "orders:write"):
                        return resp_json(403, {"error": "insufficient_scope", "required_scope": "orders:write"})
                    if oid not in self._orders:
                        return resp_json(404, {"error": "not_found", "message": f"Pedido {oid} não encontrado."})
                    try:
                        data = json.loads(body_text)
                    except json.JSONDecodeError:
                        return resp_json(400, {"error": "malformed_json", "message": "JSON malformado."})
                    required = {"customer_id", "status", "amount", "currency"}
                    missing = sorted(required - set(data.keys())) if isinstance(data, dict) else sorted(required)
                    if missing:
                        return resp_json(
                            422,
                            {
                                "error": "incomplete_put_representation",
                                "message": "`PUT` substitui o recurso inteiro e exige todos os campos obrigatórios. Para atualização parcial, use `PATCH`.",
                                "missing_fields": missing,
                            },
                        )
                    updated = {
                        "id": oid,
                        "customer_id": data["customer_id"],
                        "status": data["status"],
                        "amount": float(data["amount"]),
                        "currency": data["currency"],
                    }
                    self._orders[oid] = updated
                    return resp_json(200, updated)

                if method == "PATCH":
                    if not self._has_scope(principal, "orders:write"):
                        return resp_json(403, {"error": "insufficient_scope", "required_scope": "orders:write"})
                    order = self._orders.get(oid)
                    if not order:
                        return resp_json(404, {"error": "not_found", "message": f"Pedido {oid} não encontrado."})
                    try:
                        data = json.loads(body_text)
                    except json.JSONDecodeError:
                        return resp_json(400, {"error": "malformed_json", "message": "JSON malformado."})
                    if not isinstance(data, dict) or not data:
                        return resp_json(400, {"error": "empty_patch", "message": "Informe ao menos um campo para PATCH."})
                    allowed = {"status", "amount", "currency"}
                    for k, v in data.items():
                        if k not in allowed:
                            return resp_json(422, {"error": "invalid_field", "message": f"Campo `{k}` não pode ser alterado via PATCH."})
                        if k == "status" and v not in ("PENDENTE", "PAGO", "CANCELADO"):
                            return resp_json(422, {"error": "invalid_status", "message": "Status deve ser PENDENTE, PAGO ou CANCELADO."})
                        order[k] = float(v) if k == "amount" else v
                    return resp_json(200, order)

                if method == "DELETE":
                    if not self._has_scope(principal, "orders:delete"):
                        return resp_json(403, {"error": "insufficient_scope", "required_scope": "orders:delete"})
                    if oid not in self._orders:
                        return resp_json(404, {"error": "not_found", "message": f"Pedido {oid} não encontrado (ou já removido)."})
                    del self._orders[oid]
                    return resp_json(204, None)

        return resp_json(404, {"error": "route_not_found", "message": f"Rota `{method} {path}` não encontrada na Mock API."})


def check_api_mission(
    mission_id: str,
    method: str,
    raw_path: str,
    status: int,
    response_headers: dict[str, str],
) -> tuple[bool, str]:
    """Validate whether an executed Mock API call satisfies the mission criteria."""
    mission = next((m for m in API_MISSIONS if m["id"] == mission_id), None)
    if not mission:
        return False, "Missão não encontrada."

    exp = mission["expected"]
    parsed = urlparse(raw_path)
    qs = parse_qs(parsed.query)
    low_resp = {k.lower(): v for k, v in response_headers.items()}

    if "method" in exp and method.upper() != exp["method"]:
        return False, f"Esperado método `{exp['method']}`, enviado `{method.upper()}`."
    if "path_prefix" in exp and not parsed.path.startswith(exp["path_prefix"]):
        return False, f"Rota esperada iniciando com `{exp['path_prefix']}`."
    if "status" in exp and status != exp["status"]:
        return False, f"Status obtido: `{status}` (esperado: `{exp['status']}`). Veja o corpo da resposta e tente ajustar!"
    if "require_header" in exp:
        hk, hv = exp["require_header"]
        if low_resp.get(hk.lower(), "").lower() != hv.lower():
            return False, (
                f"Ainda falta receber o header `{hk}: {hv}` (atual: `{low_resp.get(hk.lower(), 'ausente')}`). "
                "Reenvie a mesma requisição para testar o replay idempotente!"
            )
    if "require_query_param" in exp:
        qp = exp["require_query_param"]
        if qp not in qs or not qs[qp][0]:
            return False, f"Inclua o parâmetro de paginação `{qp}` na URL (ex.: `?limit=2&cursor=102`)."
    if "require_content_type_contains" in exp:
        ct = low_resp.get("content-type", "").lower()
        if exp["require_content_type_contains"] not in ct:
            return False, f"A resposta veio como `{ct}`. Envie `Accept: application/xml` para negociar XML!"

    return True, f"Missão concluída! {mission['explanation']}"
