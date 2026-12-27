/* ============================================================================
   03 — Programação T-SQL: View, Inline TVF, Stored Procedure e Trigger
   ============================================================================ */
USE SimuladoLab;
GO

/* 1. View */
CREATE OR ALTER VIEW dbo.vw_PedidosPagos2026
AS
SELECT
    p.PedidoId,
    c.Nome AS Cliente,
    p.DataPedido,
    p.ValorTotal,
    ISNULL(p.Desconto, 0) AS Desconto,
    p.ValorTotal - ISNULL(p.Desconto, 0) AS ValorLiquido
FROM dbo.Pedidos p
INNER JOIN dbo.Clientes c ON c.ClienteId = p.ClienteId
WHERE p.Status = N'PAGO'
  AND p.DataPedido >= '2026-01-01'
  AND p.DataPedido <  '2027-01-01';
GO

/* 2. Inline Table-Valued Function (melhor performance que Scalar Function) */
CREATE OR ALTER FUNCTION dbo.fn_ResumoCliente(@ClienteId INT)
RETURNS TABLE
AS
RETURN (
    SELECT
        c.ClienteId,
        c.Nome,
        COUNT(p.PedidoId) AS QtdPedidosPagos,
        ISNULL(SUM(p.ValorTotal - ISNULL(p.Desconto, 0)), 0) AS TotalLiquido
    FROM dbo.Clientes c
    LEFT JOIN dbo.Pedidos p
        ON p.ClienteId = c.ClienteId
       AND p.Status = N'PAGO'
    WHERE c.ClienteId = @ClienteId
    GROUP BY c.ClienteId, c.Nome
);
GO

/* 3. Stored Procedure transacional com TRY...CATCH e THROW */
CREATE OR ALTER PROCEDURE dbo.usp_AplicarDescontoPedido
    @PedidoId     INT,
    @NovoDesconto DECIMAL(12,2)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    IF @NovoDesconto < 0
        THROW 50001, N'Desconto não pode ser negativo.', 1;

    BEGIN TRY
        BEGIN TRANSACTION;

        UPDATE dbo.Pedidos
        SET Desconto = @NovoDesconto
        WHERE PedidoId = @PedidoId
          AND Status <> N'CANCELADO';

        IF @@ROWCOUNT = 0
            THROW 50002, N'Pedido não encontrado ou cancelado.', 1;

        COMMIT TRANSACTION;

        SELECT PedidoId, Status, ValorTotal, Desconto
        FROM dbo.Pedidos
        WHERE PedidoId = @PedidoId;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        THROW;
    END CATCH;
END;
GO

/* 4. Tabela + Trigger de auditoria (set-based usando inserted e deleted) */
IF OBJECT_ID(N'dbo.AuditoriaStatusPedido', N'U') IS NULL
CREATE TABLE dbo.AuditoriaStatusPedido (
    AuditId      INT IDENTITY(1,1) NOT NULL PRIMARY KEY CLUSTERED,
    PedidoId     INT NOT NULL,
    StatusAntigo NVARCHAR(20) NOT NULL,
    StatusNovo   NVARCHAR(20) NOT NULL,
    AlteradoEm   DATETIME2(0) NOT NULL DEFAULT (SYSUTCDATETIME()),
    UsuarioBanco SYSNAME      NOT NULL DEFAULT (SUSER_SNAME())
);
GO

CREATE OR ALTER TRIGGER dbo.trg_Pedidos_AuditStatus
ON dbo.Pedidos
AFTER UPDATE
AS
BEGIN
    SET NOCOUNT ON;
    IF NOT UPDATE(Status) RETURN;

    INSERT INTO dbo.AuditoriaStatusPedido (PedidoId, StatusAntigo, StatusNovo)
    SELECT i.PedidoId, d.Status, i.Status
    FROM inserted i
    INNER JOIN deleted d ON d.PedidoId = i.PedidoId
    WHERE ISNULL(d.Status, N'') <> ISNULL(i.Status, N'');
END;
GO

/* Testes rápidos */
SELECT TOP (5) * FROM dbo.vw_PedidosPagos2026 ORDER BY ValorLiquido DESC;
SELECT c.Estado, r.* FROM dbo.Clientes c CROSS APPLY dbo.fn_ResumoCliente(c.ClienteId) r ORDER BY r.TotalLiquido DESC;
GO
