SELECT
    SERVERPROPERTY('Edition')        AS Edicao,
    SERVERPROPERTY('ProductVersion') AS Versao,
    SERVERPROPERTY('ProductLevel')   AS Nivel;