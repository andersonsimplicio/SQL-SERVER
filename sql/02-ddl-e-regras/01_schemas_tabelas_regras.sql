/* ============================================================================
   02 — DDL & Regras de Integridade no SQL Server 2022
   Pratique: CREATE SCHEMA, IDENTITY, PK/FK, CHECK, UNIQUE, DEFAULT e PERSISTED
   Use `./start.sh --reset` ou "Resetar DB" quando quiser limpar o banco.
   ============================================================================ */
USE SimuladoLab;
GO

IF SCHEMA_ID(N'financeiro') IS NULL
    EXEC(N'CREATE SCHEMA financeiro');
GO

DROP TABLE IF EXISTS financeiro.Lancamentos;
GO

CREATE TABLE financeiro.Lancamentos (
    LancamentoId  INT           IDENTITY(1,1) NOT NULL
        CONSTRAINT PK_Financeiro_Lancamentos PRIMARY KEY CLUSTERED,
    ClienteId     INT           NOT NULL
        CONSTRAINT FK_Lancamentos_Clientes FOREIGN KEY REFERENCES dbo.Clientes(ClienteId),
    CodigoExterno NVARCHAR(60)  NOT NULL
        CONSTRAINT UQ_Lancamentos_CodigoExterno UNIQUE,
    Tipo          CHAR(1)       NOT NULL
        CONSTRAINT CK_Lancamentos_Tipo CHECK (Tipo IN ('C', 'D')),
    ValorBruto    DECIMAL(12,2) NOT NULL
        CONSTRAINT CK_Lancamentos_ValorBruto CHECK (ValorBruto > 0),
    TaxaPct       DECIMAL(5,2)  NOT NULL
        CONSTRAINT DF_Lancamentos_TaxaPct DEFAULT (0.00)
        CONSTRAINT CK_Lancamentos_TaxaPct CHECK (TaxaPct BETWEEN 0 AND 100),
    ValorLiquido  AS CAST(ValorBruto * (1 - TaxaPct / 100.0) AS DECIMAL(12,2)) PERSISTED,
    CriadoEm      DATETIME2(0)  NOT NULL
        CONSTRAINT DF_Lancamentos_CriadoEm DEFAULT (SYSUTCDATETIME())
);
GO

INSERT INTO financeiro.Lancamentos (ClienteId, CodigoExterno, Tipo, ValorBruto, TaxaPct)
VALUES
    (1, N'EXT-2026-001', 'C', 1000.00, 2.50),
    (2, N'EXT-2026-002', 'D',  450.00, 0.00);

SELECT * FROM financeiro.Lancamentos;
GO

/* Teste de regra (selecione e rode só este bloco — deve falhar na CHECK):
INSERT INTO financeiro.Lancamentos (ClienteId, CodigoExterno, Tipo, ValorBruto)
VALUES (1, N'EXT-ERR-01', 'C', -10.00);
*/
