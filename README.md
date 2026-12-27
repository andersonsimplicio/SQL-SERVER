# Simulado Técnico — SQL Server 2022 Real & Integração via API

Aplicação web local de estudo e entrevista técnica rodando **100% em Microsoft SQL Server 2022 real** (via container Docker/Podman + driver puro Python `python-tds`, sem SQLite e sem conflitos de driver ODBC), com **detecção e adaptação automática para Fedora e Linux Mint** (além de Ubuntu/Debian/RHEL).

## Adaptação Automática por Distribuição Linux

O script `./start.sh` e o módulo `simulado/distro.py` leem `/etc/os-release` e adaptam automaticamente o ambiente:

| Distribuição | O que é adaptado automaticamente |
| :--- | :--- |
| **Fedora / RHEL / CentOS** | Detecta `dnf`, verifica SELinux (`getenforce`), usa **Podman** ou **Docker** (reaproveitando automaticamente o runtime que já tiver o container/imagem), monta volume nomeado compatível com SELinux e sobe o container `mcr.microsoft.com/mssql/server:2022-latest`. |
| **Linux Mint / Ubuntu / Debian** | Detecta `linuxmint` (incluindo base Ubuntu/LMDE), usa `apt-get` + AppArmor (sem rótulo `:Z`), instala `python3-venv` automaticamente se estiver ausente no Mint, seleciona **Docker** (com detecção de grupo `docker` / serviço systemd) ou **Podman**, e usa `python-tds` puro Python para evitar conflitos do repositório `msodbcsql18` com codenames do Mint. |

## O que está incluído

0. **Material de Estudo Progressivo (`estudo/` + aba na interface web)**:
   - `estudo/00-aquecimento-sql-do-zero.md`: Aquecimento SQL do Zero.
   - `estudo/01-sql-server-consultas.md`: Consultas Intermediário → Avançado (JOINs, NULL, CTEs, Window Functions).
   - `estudo/02-sql-server-performance.md`: Performance, Índices, Planos de Execução e Locks.
   - `estudo/03-integracao-api.md`: Integração via API & Troubleshooting HTTP.
   - `estudo/04-roteiro-entrevista.md`: Roteiro de entrevista e Top 10 perguntas clássicas.
   - `estudo/05-sql-server-completo-ddl-regras-seguranca.md`: **Guia prático completo no SQL Server 2022** — `CREATE SCHEMA/TABLE`, constraints (`CHECK`, `UNIQUE`, `FK`, `DEFAULT`, colunas computadas `PERSISTED`), Covering/Filtered Indexes, `SET STATISTICS IO`, Views, Inline TVFs, Stored Procedures com `TRY...CATCH`, Triggers (`inserted`/`deleted`), `ROLE`/`USER`/`GRANT`/`DENY`, Transações e DMVs.
1. **Simulado Quiz (38 questões)** em *Modo Estudo* e *Modo Entrevista*.
2. **Laboratório SQL Server 2022 Real (`SimuladoLab`)**:
   - Banco real no **Microsoft SQL Server 2022 Developer** com 6 tabelas (`dbo.Clientes`, `dbo.Produtos`, `dbo.Pedidos`, `dbo.ItensPedido`, `dbo.Pagamentos`, `dbo.LogsIntegracao`), constraints reais e índices Nonclustered com `INCLUDE`.
   - **Editor estilo SSMS**: suporta múltiplos lotes com `GO`, múltiplos comandos com `;`, comentários `--` e de bloco `/* ... */` (incluindo aninhados), execução de **trecho selecionado** (`Ctrl+Enter` ou `F5`), DDL/DML/TCL completo, Procedures, Triggers, Views, Functions, `#TempTable`, `PRINT` e `SET STATISTICS IO/TIME ON`.
   - **Plano de Execução XML Real (`SET SHOWPLAN_XML ON`)** com detecção de `Index Seek`, `Scan`, `Key Lookup`, `CONVERT_IMPLICIT` e sugestões de `Missing Index` vindas direto do Query Optimizer do SQL Server 2022.
   - **18 Desafios Guiados** (6 Aquecimento + 12 Entrevista) com validação automática.
3. **Lab SQL (Sem Dicas) — 15 Desafios do Zero** com aba retrátil de conceitos.
4. **Laboratório API & Troubleshooting (Mock API Real)** com 8 missões HTTP.
5. **Flashcards, Tabela HTTP e Painel de Progresso** persistido no banco `SimuladoProgress` dentro do próprio SQL Server 2022.

## Como Executar (Fedora, Linux Mint, Ubuntu, Debian)

### Modo recomendado (1 comando — adapta tudo automaticamente)

```bash
./start.sh
```

O script detecta sua distro, cria `.venv`, instala `python-tds`, sobe o container `simulado-sqlserver2022`, popula `SimuladoLab` e `SimuladoProgress` e abre a aplicação em `http://127.0.0.1:8000`.

Comandos úteis:

```bash
./start.sh --doctor   # Mostra a distro detectada e as adaptações aplicadas
./start.sh --reset    # Recria e repopula o banco SimuladoLab no SQL Server 2022
./start.sh --stop     # Para o container do SQL Server 2022
```

### Também conecte com VS Code (`mssql`), DBeaver ou `sqlcmd`

Enquanto o container estiver ativo, você também pode conectar sua IDE favorita diretamente no mesmo SQL Server 2022:

- **Host:** `127.0.0.1` | **Porta:** `1433`
- **Usuário:** `sa` | **Senha padrão:** `SqlLab@2026Strong!` (personalizável via `.env`, veja `.env.example`)
- **Banco do Lab:** `SimuladoLab`

## Como Rodar os Testes Automatizados

```bash
.venv/bin/python -m unittest discover -s tests -v
```
