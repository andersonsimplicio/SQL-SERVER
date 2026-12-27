# 05 — SQL Server 2022 Completo: Da Criação às Regras, Procedures, Triggers e Segurança

Este módulo aproveita o **Microsoft SQL Server 2022 real** rodando neste laboratório. Todos os blocos T-SQL abaixo podem ser copiados e executados diretamente na aba **Lab SQL Server → Modo Livre** (inclusive usando `GO`, comentários `/* ... */` e execução por trecho selecionado com `Ctrl+Enter` ou `F5`).

> Quando terminar de experimentar e quiser voltar o banco `SimuladoLab` ao estado original dos desafios, basta clicar em **Resetar DB**.

---

## 1. Schemas, Tabelas e Regras de Integridade (Constraints)

No SQL Server, regras de negócio fundamentais devem viver no **banco de dados** (constraints), garantindo integridade mesmo se múltiplas APIs ou scripts gravarem nas tabelas.

```sql
/* 1. Criar um schema próprio para separar domínio financeiro */
CREATE SCHEMA financeiro;
GO

/* 2. Criar tabela com PK Clustered, IDENTITY, CHECK, UNIQUE, DEFAULT e Coluna Computada */
CREATE TABLE financeiro.Lancamentos (
    LancamentoId    INT            IDENTITY(1,1) NOT NULL
        CONSTRAINT PK_Financeiro_Lancamentos PRIMARY KEY CLUSTERED,
    ClienteId       INT            NOT NULL
        CONSTRAINT FK_Lancamentos_Clientes FOREIGN KEY REFERENCES dbo.Clientes(ClienteId),
    CodigoExterno   NVARCHAR(60)   NOT NULL
        CONSTRAINT UQ_Lancamentos_CodigoExterno UNIQUE,
    Tipo            CHAR(1)        NOT NULL
        CONSTRAINT CK_Lancamentos_Tipo CHECK (Tipo IN ('C', 'D')), -- Crédito / Débito
    ValorBruto      DECIMAL(12,2)  NOT NULL
        CONSTRAINT CK_Lancamentos_ValorBruto CHECK (ValorBruto > 0),
    TaxaPct         DECIMAL(5,2)   NOT NULL
        CONSTRAINT DF_Lancamentos_TaxaPct DEFAULT (0.00)
        CONSTRAINT CK_Lancamentos_TaxaPct CHECK (TaxaPct BETWEEN 0 AND 100),
    ValorLiquido    AS CAST(ValorBruto * (1 - TaxaPct / 100.0) AS DECIMAL(12,2)) PERSISTED,
    CriadoEm        DATETIME2(0)   NOT NULL
        CONSTRAINT DF_Lancamentos_CriadoEm DEFAULT (SYSUTCDATETIME())
);
GO

INSERT INTO financeiro.Lancamentos (ClienteId, CodigoExterno, Tipo, ValorBruto, TaxaPct)
VALUES (1, N'EXT-2026-001', 'C', 1000.00, 2.50),
       (2, N'EXT-2026-002', 'D', 450.00, 0.00);

SELECT * FROM financeiro.Lancamentos;
```

**Teste as regras bloqueando dados inválidos:**

```sql
/* Deve falhar na constraint CK_Lancamentos_ValorBruto */
INSERT INTO financeiro.Lancamentos (ClienteId, CodigoExterno, Tipo, ValorBruto)
VALUES (1, N'EXT-ERR-01', 'C', -50.00);
```

---

## 2. Índices Reais: Covering Index (`INCLUDE`) e Filtered Index (`WHERE`)

No SQL Server 2022, você pode inspecionar o **Plano de Execução XML real** e também medir leituras lógicas com `SET STATISTICS IO ON`.

```sql
/* Índice filtrado: indexa apenas pedidos PENDENTE (menor e mais rápido!) */
CREATE NONCLUSTERED INDEX IX_Pedidos_Pendentes
    ON dbo.Pedidos (DataPedido, ClienteId)
    INCLUDE (ValorTotal)
    WHERE Status = N'PENDENTE';
GO

/* Compare leituras e plano real */
SET STATISTICS IO ON;
SELECT PedidoId, ClienteId, DataPedido, ValorTotal
FROM dbo.Pedidos
WHERE Status = N'PENDENTE'
  AND DataPedido >= '2026-01-01';
SET STATISTICS IO OFF;
```

---

## 3. Views, Functions (Inline TVF) e Stored Procedures com `TRY...CATCH`

Em produção SQL Server:
- Prefira **Inline Table-Valued Functions (iTVF)** em vez de Scalar Functions (que costumam degradar performance linha a linha).
- Em **Stored Procedures** que alteram dados, use `SET NOCOUNT ON`, `SET XACT_ABORT ON` e `BEGIN TRY ... END TRY BEGIN CATCH ... END CATCH`.

```sql
/* View para leitura padronizada */
CREATE OR ALTER VIEW dbo.vw_PedidosPagos2026
AS
SELECT p.PedidoId,
       c.Nome AS Cliente,
       p.DataPedido,
       p.ValorTotal,
       ISNULL(p.Desconto, 0) AS Desconto,
       p.ValorTotal - ISNULL(p.Desconto, 0) AS ValorLiquido
FROM dbo.Pedidos p
INNER JOIN dbo.Clientes c ON c.ClienteId = p.ClienteId
WHERE p.Status = N'PAGO'
  AND p.DataPedido >= '2026-01-01'
  AND p.DataPedido < '2027-01-01';
GO

SELECT TOP (5) * FROM dbo.vw_PedidosPagos2026 ORDER BY ValorLiquido DESC;
GO

/* Inline Table-Valued Function (otimizável pelo Query Optimizer!) */
CREATE OR ALTER FUNCTION dbo.fn_ResumoCliente(@ClienteId INT)
RETURNS TABLE
AS
RETURN (
    SELECT c.ClienteId,
           c.Nome,
           COUNT(p.PedidoId) AS QtdPedidos,
           ISNULL(SUM(p.ValorTotal - ISNULL(p.Desconto, 0)), 0) AS TotalLiquido
    FROM dbo.Clientes c
    LEFT JOIN dbo.Pedidos p ON p.ClienteId = c.ClienteId AND p.Status = N'PAGO'
    WHERE c.ClienteId = @ClienteId
    GROUP BY c.ClienteId, c.Nome
);
GO

/* Testando com CROSS APPLY */
SELECT c.Estado, r.Nome, r.QtdPedidos, r.TotalLiquido
FROM dbo.Clientes c
CROSS APPLY dbo.fn_ResumoCliente(c.ClienteId) r
ORDER BY r.TotalLiquido DESC;
GO

/* Stored Procedure transacional segura */
CREATE OR ALTER PROCEDURE dbo.usp_AplicarDescontoPedido
    @PedidoId INT,
    @NovoDesconto DECIMAL(12,2)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    IF @NovoDesconto < 0
    BEGIN
        THROW 50001, N'Desconto não pode ser negativo.', 1;
    END;

    BEGIN TRY
        BEGIN TRANSACTION;

        UPDATE dbo.Pedidos
        SET Desconto = @NovoDesconto
        WHERE PedidoId = @PedidoId
          AND Status <> N'CANCELADO';

        IF @@ROWCOUNT = 0
            THROW 50002, N'Pedido não encontrado ou já cancelado.', 1;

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

EXEC dbo.usp_AplicarDescontoPedido @PedidoId = 108, @NovoDesconto = 150.00;
```

---

## 4. Triggers de Auditoria (`inserted` e `deleted`)

Triggers no SQL Server executam **por comando (set-based)**, e não linha a linha — por isso sempre faça `JOIN` com as pseudo-tabelas `inserted` e `deleted`!

```sql
CREATE TABLE dbo.AuditoriaStatusPedido (
    AuditId       INT IDENTITY(1,1) PRIMARY KEY CLUSTERED,
    PedidoId      INT NOT NULL,
    StatusAntigo  NVARCHAR(20) NOT NULL,
    StatusNovo    NVARCHAR(20) NOT NULL,
    AlteradoEm    DATETIME2(0) NOT NULL DEFAULT (SYSUTCDATETIME()),
    UsuarioBanco  SYSNAME NOT NULL DEFAULT (SUSER_SNAME())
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

UPDATE dbo.Pedidos SET Status = N'PAGO' WHERE PedidoId = 108;
SELECT * FROM dbo.AuditoriaStatusPedido;
```

---

## 5. Segurança: Roles, Users, `GRANT`, `DENY` e Princípio do Menor Privilégio

No SQL Server, `DENY` sempre tem precedência sobre `GRANT`. Você pode testar permissões reais com `EXECUTE AS USER`:

```sql
CREATE ROLE rl_leitura_relatorios;
GRANT SELECT ON dbo.vw_PedidosPagos2026 TO rl_leitura_relatorios;
DENY SELECT ON dbo.Pagamentos TO rl_leitura_relatorios;

CREATE USER usr_bi WITHOUT LOGIN;
ALTER ROLE rl_leitura_relatorios ADD MEMBER usr_bi;
GO

/* Simular sessão como usr_bi */
EXECUTE AS USER = 'usr_bi';
SELECT TOP (3) * FROM dbo.vw_PedidosPagos2026;
REVERT;
```

---

## 6. Transações, Isolamento e DMVs de Diagnóstico

```sql
/* Testar transação sem persistir (ROLLBACK) */
BEGIN TRANSACTION;
    UPDATE dbo.Clientes SET Segmento = N'VIP' WHERE ClienteId = 1;
    SELECT ClienteId, Nome, Segmento FROM dbo.Clientes WHERE ClienteId = 1;
ROLLBACK TRANSACTION;

/* Conferir que voltou ao original */
SELECT ClienteId, Nome, Segmento FROM dbo.Clientes WHERE ClienteId = 1;
```

```sql
/* Inspecionar catálogo e uso real de índices no SQL Server 2022 */
SELECT OBJECT_NAME(s.object_id) AS Tabela,
       i.name AS Indice,
       i.type_desc AS Tipo,
       s.user_seeks,
       s.user_scans,
       s.user_lookups,
       s.user_updates
FROM sys.dm_db_index_usage_stats s
INNER JOIN sys.indexes i
    ON i.object_id = s.object_id AND i.index_id = s.index_id
WHERE s.database_id = DB_ID()
ORDER BY s.user_seeks DESC;
```
