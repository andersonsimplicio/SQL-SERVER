# Simulado Técnico & Laboratório Completo — SQL Server 2022 & API

Ambiente completo de estudo e prática para **Microsoft SQL Server 2022 real** (edição **Developer 64-bit**, gratuita para estudo e desenvolvimento) e **Integração via API**, com:

- Aplicação web local (`http://127.0.0.1:8000`) com apostilas, quiz, flashcards, desafios SQL com validação automática, **Plano de Execução XML real (`SET SHOWPLAN_XML ON`)** e Mock API HTTP.
- Pasta [sql/](sql/README.md) organizada por tema para praticar T-SQL diretamente pelo **VS Code** ou **DBeaver** no mesmo banco `SimuladoLab`.
- **Detecção e adaptação automática da distro Linux** ([simulado/distro.py](simulado/distro.py) + [start.sh](start.sh)) para **Linux Mint** e **Fedora**.

---

## 1. Requisitos e Dependências

### Hardware mínimo
- **RAM livre:** pelo menos **2 GB** disponíveis para o container do SQL Server 2022 (requisito oficial da Microsoft).
- **Disco:** ~2 GB livres para a imagem `mcr.microsoft.com/mssql/server:2022-latest` e dados.
- **CPU:** x86_64 (64 bits).

### Dependências de software
| Dependência | Para que serve | Onde é instalada |
| :--- | :--- | :--- |
| **Docker** ou **Podman** | Roda o container oficial do **SQL Server 2022 Developer** | Sistema operacional (`apt` no Mint / `dnf` no Fedora) |
| **Python 3.10+** e **`python3-venv`** | Roda a aplicação web, `seed_db.py` e os testes | Sistema operacional (no Mint pode exigir `python3-venv`) |
| **`python-tds`** (`requirements.txt`) | Driver puro Python que fala o protocolo nativo TDS do SQL Server | Instalado **automaticamente** em `.venv/` pelo `./start.sh` |

> **Por que não precisa instalar o driver ODBC da Microsoft (`msodbcsql18`)?**
> O projeto usa `python-tds` (100% Python puro), eliminando erros de compilação C, conflitos de `openssl` no Fedora e problemas de *codename* do Linux Mint nos repositórios da Microsoft.

---

## 2. Instalação e Uso no Linux Mint (21 / 22 / LMDE)

### Passo 1 — Instalar as dependências do sistema

```bash
sudo apt-get update
sudo apt-get install -y git python3 python3-venv python3-pip docker.io
```

### Passo 2 — Ativar o Docker e liberar seu usuário (sem precisar de `sudo`)

```bash
sudo systemctl enable --now docker
sudo usermod -aG docker "$USER"
```

Aplique o novo grupo na sessão atual (ou faça logout/login):

```bash
newgrp docker
```

*(Opcional: teste se o Docker respondeu sem `sudo` com `docker ps`.)*

### Passo 3 — Clonar/abrir o projeto e iniciar

```bash
cd /caminho/para/SQL-SERVER
./start.sh
```

**O que o `./start.sh` adapta automaticamente no Linux Mint:**
- Identifica `ID=linuxmint` em `/etc/os-release` (tanto base Ubuntu quanto LMDE).
- Usa `docker` (ou `podman`, se preferir) com AppArmor (sem rótulos `:Z` de SELinux).
- Se o serviço `docker` estiver parado ou o usuário ainda não estiver no grupo `docker`, avisa e adapta automaticamente.
- Se o pacote `python3-venv` estiver faltando, oferece/instala via `apt-get`.
- Cria `.venv`, instala `python-tds`, sobe o container `simulado-sqlserver2022`, popula os bancos `SimuladoLab` e `SimuladoProgress` e inicia a aplicação web.

---

## 3. Instalação e Uso no Fedora (40 / 41 / 42 / 43 / 44)

No Fedora você pode usar **Podman** (nativo) ou **Docker**. O `./start.sh` detecta automaticamente qual runtime está ativo.

### Passo 1 — Instalar as dependências do sistema

**Opção A — Usando Docker (Moby Engine):**

```bash
sudo dnf install -y git python3 python3-pip moby-engine docker-compose
sudo systemctl enable --now docker
sudo usermod -aG docker "$USER"
newgrp docker
```

**Opção B — Usando Podman (nativo no Fedora, sem daemon root):**

```bash
sudo dnf install -y git python3 python3-pip podman podman-compose
```

### Passo 2 — Iniciar o ambiente

```bash
cd /caminho/para/SQL-SERVER
./start.sh
```

**O que o `./start.sh` adapta automaticamente no Fedora:**
- Identifica `ID=fedora` em `/etc/os-release` e verifica o modo do SELinux (`getenforce`).
- Seleciona automaticamente `docker` ou `podman` (dando prioridade ao runtime que já possuir o container `simulado-sqlserver2022`).
- Usa volume nomeado (`simulado_mssql2022_data:/var/opt/mssql`) totalmente compatível com SELinux em modo `Enforcing`.
- Cria `.venv`, instala `python-tds`, garante o container SQL Server 2022 ativo, popula os bancos e sobe a aplicação web.

---

## 4. Como Utilizar no Dia a Dia

### Comandos do inicializador (`./start.sh`)

```bash
./start.sh           # Sobe o SQL Server 2022 (se parado), verifica os bancos e abre o servidor web
./start.sh --doctor  # Mostra a distro detectada, SELinux, runtime escolhido e adaptações aplicadas
./start.sh --reset   # Apaga e recria o banco SimuladoLab com os dados e índices originais
./start.sh --stop    # Para o container simulado-sqlserver2022 (sem perder seus dados)
```

Para forçar explicitamente Docker ou Podman:

```bash
CONTAINER_ENGINE=podman ./start.sh
# ou
CONTAINER_ENGINE=docker ./start.sh
```

### Interface Web (`http://127.0.0.1:8000`)

1. **Material de Estudo (`estudo/`):** 6 apostilas progressivas, do `SELECT` do zero até o módulo **05 — SQL Server 2022 Completo (DDL, Regras, Procedures, Triggers, Segurança e DMVs)**.
2. **Simulado Quiz:** 38 questões (8 de aquecimento + 30 de entrevista) nos modos Estudo e Entrevista cronometrada.
3. **Lab SQL Server:** 18 desafios guiados + **Modo Livre** rodando diretamente no **SQL Server 2022**:
   - Suporta múltiplos lotes com `GO`, vários comandos separados por `;`, comentários `--` e `/* ... */` (incluindo aninhados).
   - **Execução estilo SSMS:** selecione qualquer trecho no editor e pressione `Ctrl+Enter` ou `F5` para executar apenas a seleção.
   - Exibe o **Plano de Execução XML real** do otimizador do SQL Server 2022 e alertas de SARGability.
4. **Lab SQL (Sem Dicas):** 15 desafios do básico ao avançado sem gabarito, com aba retrátil de conceitos.
5. **Lab API & HTTP:** Mock API real com 8 missões (`401`/`403`, `400`/`422`, `Idempotency-Key`/`409`, `PATCH`/`PUT`, cursor pagination, XML, `503` + retry e `DELETE`).
6. **Flashcards & Progresso:** histórico salvo no banco `SimuladoProgress` dentro do próprio SQL Server 2022 (preservado mesmo quando você reseta `SimuladoLab`).

### Conectar pelo VS Code (`mssql`) ou DBeaver

Com o container rodando, você pode abrir os scripts em [sql/](sql/README.md) e conectar direto no SQL Server 2022:

| Campo | Valor padrão |
| :--- | :--- |
| **Server name / Host** | `127.0.0.1` |
| **Port** | `1433` |
| **Authentication type** | `SQL Login` |
| **User name** | `sa` |
| **Password** | `SqlLab@2026Strong!` |
| **Database name** | `SimuladoLab` |
| **Trust server certificate** | **Marcado (`true`)** |

> **Dica:** para personalizar senha, porta ou nomes dos bancos, copie `.env.example` para `.env` e ajuste os valores desejados.

### Estrutura da pasta de estudo prático (`sql/`)

```text
sql/
├── 01-consultas/          # SELECT, NULL, LEFT JOIN, CTEs, Window Functions
├── 02-ddl-e-regras/       # Schemas, CREATE TABLE, PK/FK, CHECK, UNIQUE, DEFAULT, PERSISTED
├── 03-programacao/        # Views, Inline TVF + CROSS APPLY, Stored Procedures, Triggers
├── 04-performance/        # Índices INCLUDE/Filtrados, STATISTICS IO/TIME, SARGability, DMVs
├── 05-seguranca-e-locks/  # Roles, Users, GRANT/DENY, EXECUTE AS USER, Transações e Locks
└── scratch/               # Rascunhos rápidos (ignorados pelo Git)
```

---

## 5. Como Rodar os Testes Automatizados

Com o container SQL Server 2022 ativo:

```bash
.venv/bin/python -m unittest discover -s tests -v
```

Os testes criam bancos temporários isolados no SQL Server 2022 e os removem ao finalizar, sem alterar `SimuladoLab` nem `SimuladoProgress`.

---

## 6. Solução Rápida de Problemas

- **`Login failed for user 'sa'` (Error 18456, State 8):** confira se não há espaços extras na senha ao colar (`SqlLab@2026Strong!`, 18 caracteres). Se você já havia criado o volume `simulado_mssql2022_data` antes com outra senha, remova o container e o volume (`docker rm -f simulado-sqlserver2022 && docker volume rm simulado_mssql2022_data`) e rode `./start.sh` novamente.
- **Permissão negada no Docker (Linux Mint):** execute `sudo usermod -aG docker "$USER"`, faça logout/login (ou rode `newgrp docker`) e execute `./start.sh`.
- **Container fecha logo após iniciar:** verifique se há pelo menos **2 GB de RAM livres** (`free -h`) e consulte `docker logs simulado-sqlserver2022` (ou `podman logs simulado-sqlserver2022`).
- **Porta `1433` já em uso:** defina outra porta no `.env` (ex.: `MSSQL_PORT=1434`) e rode `./start.sh`.
