/* ============================================================================
   01 — Consultas T-SQL (Playground no banco SimuladoLab)
   Dica: selecione apenas o bloco desejado e execute!
   ============================================================================ */
USE SimuladoLab;
GO

/* 1. Visão geral dos clientes (observe NULL em Email e Segmento) */
SELECT
    c.ClienteId,
    c.Nome,
    ISNULL(c.Email, N'(sem e-mail)')    AS EmailTratado,
    COALESCE(c.Segmento, N'Não definido') AS SegmentoTratado,
    c.Estado,
    c.Ativo
FROM dbo.Clientes c
ORDER BY c.ClienteId;
GO

/* 2. LEFT JOIN + Contagem correta (COUNT(p.PedidoId) evita contar NULL como 1) */
SELECT
    c.ClienteId,
    c.Nome,
    COUNT(p.PedidoId)                          AS QtdPedidosPagos,
    ISNULL(SUM(p.ValorTotal - ISNULL(p.Desconto, 0)), 0) AS FaturamentoLiquido
FROM dbo.Clientes c
LEFT JOIN dbo.Pedidos p
    ON p.ClienteId = c.ClienteId
   AND p.Status = N'PAGO'
GROUP BY c.ClienteId, c.Nome
ORDER BY FaturamentoLiquido DESC, c.ClienteId ASC;
GO

/* 3. CTE + Window Function: maior pedido pago por cliente */
WITH RankingPedidos AS (
    SELECT
        p.ClienteId,
        p.PedidoId,
        p.DataPedido,
        p.ValorTotal,
        ROW_NUMBER() OVER (
            PARTITION BY p.ClienteId
            ORDER BY p.ValorTotal DESC, p.PedidoId ASC
        ) AS rn
    FROM dbo.Pedidos p
    WHERE p.Status = N'PAGO'
)
SELECT
    c.Nome,
    r.PedidoId,
    r.DataPedido,
    r.ValorTotal
FROM RankingPedidos r
INNER JOIN dbo.Clientes c ON c.ClienteId = r.ClienteId
WHERE r.rn = 1
ORDER BY r.ValorTotal DESC;
GO
