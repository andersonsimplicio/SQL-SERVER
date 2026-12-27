/* ============================================================================
   04 — Performance, Índices Reais, SARGability e STATISTICS IO
   ============================================================================ */
USE SimuladoLab;
GO

SET STATISTICS IO ON;
SET STATISTICS TIME ON;

/* 1. Não-SARGable (função sobre coluna no WHERE -> força Scan!) */
SELECT PedidoId, DataPedido, ValorTotal
FROM dbo.Pedidos
WHERE YEAR(DataPedido) = 2026
  AND Status = N'PAGO';

/* 2. SARGable (intervalo aberto -> permite Index Seek em IX_Pedidos_DataPedido_Status!) */
SELECT PedidoId, DataPedido, ValorTotal
FROM dbo.Pedidos
WHERE DataPedido >= '2026-01-01'
  AND DataPedido <  '2027-01-01'
  AND Status = N'PAGO';

SET STATISTICS IO OFF;
SET STATISTICS TIME OFF;
GO

/* 3. Criar Índice Filtrado (indexa apenas pedidos PENDENTE) */
IF NOT EXISTS (
    SELECT 1 FROM sys.indexes
    WHERE name = N'IX_Pedidos_Pendentes' AND object_id = OBJECT_ID(N'dbo.Pedidos')
)
CREATE NONCLUSTERED INDEX IX_Pedidos_Pendentes
    ON dbo.Pedidos (DataPedido, ClienteId)
    INCLUDE (ValorTotal)
    WHERE Status = N'PENDENTE';
GO

/* 4. Consultar estatísticas de uso real dos índices via DMV */
SELECT
    OBJECT_NAME(i.object_id) AS Tabela,
    i.name                   AS Indice,
    i.type_desc              AS Tipo,
    ISNULL(s.user_seeks, 0)  AS Seeks,
    ISNULL(s.user_scans, 0)  AS Scans,
    ISNULL(s.user_lookups, 0) AS Lookups,
    ISNULL(s.user_updates, 0) AS Updates
FROM sys.indexes i
LEFT JOIN sys.dm_db_index_usage_stats s
    ON s.object_id = i.object_id
   AND s.index_id  = i.index_id
   AND s.database_id = DB_ID()
WHERE OBJECTPROPERTY(i.object_id, 'IsUserTable') = 1
  AND i.name IS NOT NULL
ORDER BY Tabela, Indice;
GO
