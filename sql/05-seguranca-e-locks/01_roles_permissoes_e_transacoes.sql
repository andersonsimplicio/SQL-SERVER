/* ============================================================================
   05 — Segurança (Roles/Users/GRANT/DENY) & Transações / Locks
   ============================================================================ */
USE SimuladoLab;
GO

/* 1. Criar Role com menor privilégio + usuário sem login para simulação */
IF DATABASE_PRINCIPAL_ID(N'rl_leitura_clientes') IS NULL
    CREATE ROLE rl_leitura_clientes;

GRANT SELECT ON dbo.Clientes TO rl_leitura_clientes;
DENY  SELECT ON dbo.Pagamentos TO rl_leitura_clientes;

IF DATABASE_PRINCIPAL_ID(N'usr_analista_bi') IS NULL
    CREATE USER usr_analista_bi WITHOUT LOGIN;

ALTER ROLE rl_leitura_clientes ADD MEMBER usr_analista_bi;
GO

/* 2. Testar permissões simulando a sessão do usuário (EXECUTE AS USER) */
EXECUTE AS USER = 'usr_analista_bi';
    SELECT TOP (3) ClienteId, Nome, Estado FROM dbo.Clientes ORDER BY ClienteId;
    /* Descomente abaixo para ver o DENY bloquear leitura em Pagamentos:
       SELECT TOP (3) * FROM dbo.Pagamentos;
    */
REVERT;
GO

/* 3. Testar transação segura com ROLLBACK (não altera o banco permanentemente) */
BEGIN TRANSACTION;
    UPDATE dbo.Clientes
    SET Segmento = N'VIP-TESTE'
    WHERE ClienteId = 1;

    SELECT ClienteId, Nome, Segmento FROM dbo.Clientes WHERE ClienteId = 1;
ROLLBACK TRANSACTION;

/* Conferir que voltou ao valor original */
SELECT ClienteId, Nome, Segmento FROM dbo.Clientes WHERE ClienteId = 1;
GO

/* 4. Inspecionar locks ativos na instância */
SELECT
    request_session_id AS Spid,
    resource_type      AS Recurso,
    request_mode       AS ModoLock,
    request_status     AS StatusLock
FROM sys.dm_tran_locks
WHERE resource_database_id = DB_ID();
GO
