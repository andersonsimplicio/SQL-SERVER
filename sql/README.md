# Scripts T-SQL de Estudo (`sql/`)

Pasta dedicada aos seus scripts práticos no **SQL Server 2022 (`SimuladoLab`)**, pensada para abrir e executar direto no **VS Code (extensão `mssql`)** ou copiar para o **Lab SQL Server** na interface web.

## Estrutura

| Pasta | Foco |
| :--- | :--- |
| `01-consultas/` | `SELECT`, `WHERE`, `NULL`, `GROUP BY`, `HAVING`, `JOIN`s, CTEs (`WITH`) e Window Functions (`OVER`) |
| `02-ddl-e-regras/` | `CREATE SCHEMA`, `CREATE TABLE`, `IDENTITY`, `PK`/`FK`, `CHECK`, `UNIQUE`, `DEFAULT` e colunas computadas |
| `03-programacao/` | `VIEW`, Inline TVF + `CROSS APPLY`, `PROCEDURE` (`TRY...CATCH`) e `TRIGGER` (`inserted`/`deleted`) |
| `04-performance/` | Índices `NONCLUSTERED` com `INCLUDE`, índices filtrados, `SET STATISTICS IO, TIME ON`, SARGability e DMVs |
| `05-seguranca-e-locks/` | `ROLE`, `USER`, `GRANT`, `DENY`, `EXECUTE AS USER`, transações (`BEGIN TRAN`/`ROLLBACK`) e inspeção de locks |
| `scratch/` | Rascunhos descartáveis (**ignorados pelo Git** — ótimo para testes rápidos) |

## Dicas Rápidas

- **Banco padrão:** comece seus scripts com `USE SimuladoLab;` quando executar pelo VS Code.
- **Executar só um trecho:** selecione as linhas desejadas e pressione `Ctrl+Shift+E` no VS Code (ou `Ctrl+Enter` / `F5` no Lab Web).
- **Resetar o banco após experimentos:** clique em **Resetar DB** na interface web ou rode `./start.sh --reset`.
