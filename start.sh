#!/usr/bin/env bash
# Inicializador adaptativo do Simulado Técnico — SQL Server 2022 Real + API
# Detecta automaticamente Fedora/RHEL, Linux Mint/Ubuntu/Debian e adapta container + Python venv.

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

# Carrega .env se existir
if [[ -f "$ROOT_DIR/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "$ROOT_DIR/.env"
  set +a
fi

MSSQL_HOST="${MSSQL_HOST:-127.0.0.1}"
MSSQL_PORT="${MSSQL_PORT:-1433}"
MSSQL_PASSWORD="${MSSQL_PASSWORD:-SqlLab@2026Strong!}"
MSSQL_CONTAINER_NAME="${MSSQL_CONTAINER_NAME:-simulado-sqlserver2022}"
MSSQL_IMAGE="${MSSQL_IMAGE:-mcr.microsoft.com/mssql/server:2022-latest}"
MSSQL_VOLUME_NAME="${MSSQL_VOLUME_NAME:-simulado_mssql2022_data}"
APP_PORT="${APP_PORT:-8000}"
CONTAINER_ENGINE_PREF="${CONTAINER_ENGINE:-auto}"

# 1. Detecção da distribuição Linux via /etc/os-release
DISTRO_ID="unknown"
DISTRO_LIKE=""
DISTRO_PRETTY="Linux"
UBUNTU_CODENAME=""

if [[ -r /etc/os-release ]]; then
  # shellcheck disable=SC1091
  source /etc/os-release
  DISTRO_ID="${ID:-unknown}"
  DISTRO_LIKE="${ID_LIKE:-}"
  DISTRO_PRETTY="${PRETTY_NAME:-${NAME:-Linux}}"
  UBUNTU_CODENAME="${UBUNTU_CODENAME:-}"
fi

DISTRO_FAMILY="other"
if [[ "$DISTRO_ID" == "linuxmint" ]]; then
  DISTRO_FAMILY="mint"
elif [[ "$DISTRO_ID" == "fedora" || "$DISTRO_ID" == "rhel" || "$DISTRO_ID" == "centos" || "$DISTRO_LIKE" == *fedora* || "$DISTRO_LIKE" == *rhel* ]]; then
  DISTRO_FAMILY="fedora"
elif [[ "$DISTRO_ID" == "ubuntu" || "$DISTRO_ID" == "debian" || "$DISTRO_LIKE" == *ubuntu* || "$DISTRO_LIKE" == *debian* ]]; then
  DISTRO_FAMILY="debian"
fi

SELINUX_MODE="None"
if command -v getenforce >/dev/null 2>&1; then
  SELINUX_MODE="$(getenforce 2>/dev/null || echo None)"
fi

echo "=================================================================="
echo " Simulado Técnico — SQL Server 2022 Real"
echo " Distro detectada : $DISTRO_PRETTY (família: $DISTRO_FAMILY)"
if [[ "$SELINUX_MODE" != "None" ]]; then
  echo " SELinux          : $SELINUX_MODE"
fi
echo "=================================================================="

# 2. Seleção adaptativa do runtime de container (Podman no Fedora / Docker no Linux Mint)
ENGINE=""
USE_SUDO=""

try_engine() {
  local cand="$1"
  if ! command -v "$cand" >/dev/null 2>&1; then
    return 1
  fi
  if "$cand" info >/dev/null 2>&1; then
    ENGINE="$cand"
    USE_SUDO=""
    return 0
  fi
  if [[ "$cand" == "docker" ]] && sudo -n docker info >/dev/null 2>&1; then
    ENGINE="docker"
    USE_SUDO="sudo"
    return 0
  fi
  return 1
}

if [[ "$CONTAINER_ENGINE_PREF" == "docker" || "$CONTAINER_ENGINE_PREF" == "podman" ]]; then
  try_engine "$CONTAINER_ENGINE_PREF" || true
else
  # Prioriza o engine que já possui o container do SQL Server
  for c in docker podman; do
    if command -v "$c" >/dev/null 2>&1 && "$c" ps -a --format '{{.Names}}' 2>/dev/null | grep -qx "$MSSQL_CONTAINER_NAME"; then
      ENGINE="$c"
      break
    fi
  done

  if [[ -z "$ENGINE" ]]; then
    if [[ "$DISTRO_FAMILY" == "mint" || "$DISTRO_FAMILY" == "debian" ]]; then
      try_engine docker || try_engine podman || true
    else
      # Fedora/RHEL: usa Docker se o daemon já estiver ativo, senão Podman (nativo do Fedora)
      try_engine docker || try_engine podman || true
    fi
  fi
fi

# Tratamento amigável no Linux Mint/Ubuntu caso o Docker esteja instalado mas o usuário ainda não esteja no grupo docker
if [[ -z "$ENGINE" && ( "$DISTRO_FAMILY" == "mint" || "$DISTRO_FAMILY" == "debian" ) ]] && command -v docker >/dev/null 2>&1; then
  echo "[Adaptação Linux Mint/Debian] Docker encontrado, mas requer permissão elevada ou iniciar o serviço."
  if ! systemctl is-active --quiet docker 2>/dev/null; then
    echo "  -> Iniciando serviço docker (sudo systemctl start docker)..."
    sudo systemctl enable --now docker
  fi
  if docker info >/dev/null 2>&1; then
    ENGINE="docker"
  else
    echo "  -> Usando 'sudo docker' nesta sessão. Para evitar sudo no futuro, execute:"
    echo "     sudo usermod -aG docker \$USER && newgrp docker"
    ENGINE="docker"
    USE_SUDO="sudo"
  fi
fi

if [[ -z "$ENGINE" ]]; then
  echo "ERRO: Nenhum runtime de container (Docker ou Podman) está ativo."
  if [[ "$DISTRO_FAMILY" == "mint" || "$DISTRO_FAMILY" == "debian" ]]; then
    echo "No Linux Mint / Ubuntu / Debian, instale com:"
    echo "  sudo apt-get update && sudo apt-get install -y docker.io python3-venv"
    echo "  sudo systemctl enable --now docker && sudo usermod -aG docker \$USER"
    echo "Depois faça logout/login (ou rode 'newgrp docker') e execute ./start.sh novamente."
  elif [[ "$DISTRO_FAMILY" == "fedora" ]]; then
    echo "No Fedora, instale com:"
    echo "  sudo dnf install -y podman podman-compose"
    echo "Depois execute ./start.sh novamente."
  fi
  exit 1
fi

run_container_cmd() {
  if [[ -n "$USE_SUDO" ]]; then
    sudo "$ENGINE" "$@"
  else
    "$ENGINE" "$@"
  fi
}

echo " Runtime escolhido: ${USE_SUDO:+$USE_SUDO }$ENGINE"

# Suporte a subcomandos utilitários
case "${1:-}" in
  --stop)
    echo "Parando container $MSSQL_CONTAINER_NAME..."
    run_container_cmd stop "$MSSQL_CONTAINER_NAME" || true
    exit 0
    ;;
  --doctor)
    if [[ -x "$ROOT_DIR/.venv/bin/python" ]]; then
      "$ROOT_DIR/.venv/bin/python" -c "import json; from simulado.distro import detect_distro; print(json.dumps(detect_distro().to_dict(), indent=2, ensure_ascii=False))"
    else
      python3 -c "import json; from simulado.distro import detect_distro; print(json.dumps(detect_distro().to_dict(), indent=2, ensure_ascii=False))"
    fi
    exit 0
    ;;
esac

# 3. Ambiente virtual Python (.venv) com adaptação para Linux Mint (python3-venv)
if [[ ! -d "$ROOT_DIR/.venv" ]]; then
  echo "Criando ambiente virtual Python (.venv)..."
  if ! python3 -m venv "$ROOT_DIR/.venv" 2>/dev/null; then
    if [[ "$DISTRO_FAMILY" == "mint" || "$DISTRO_FAMILY" == "debian" ]]; then
      echo "[Adaptação Linux Mint/Debian] Pacote python3-venv ausente. Instalando via apt-get..."
      sudo apt-get update && sudo apt-get install -y python3-venv python3-pip
      python3 -m venv "$ROOT_DIR/.venv"
    elif [[ "$DISTRO_FAMILY" == "fedora" ]]; then
      echo "[Adaptação Fedora] Instalando python3-pip/venv via dnf..."
      sudo dnf install -y python3 python3-pip
      python3 -m venv "$ROOT_DIR/.venv"
    else
      echo "ERRO: Não foi possível criar .venv. Instale python3-venv para sua distribuição."
      exit 1
    fi
  fi
fi

VENV_PY="$ROOT_DIR/.venv/bin/python"
VENV_PIP="$ROOT_DIR/.venv/bin/pip"

if ! "$VENV_PY" -c "import pytds" >/dev/null 2>&1; then
  echo "Instalando driver puro Python para SQL Server (python-tds)..."
  "$VENV_PIP" install --quiet -r "$ROOT_DIR/requirements.txt"
fi

# 4. Garantir container SQL Server 2022 ativo
if run_container_cmd ps --format '{{.Names}}' | grep -qx "$MSSQL_CONTAINER_NAME"; then
  echo "Container SQL Server 2022 já está em execução ($MSSQL_CONTAINER_NAME)."
elif run_container_cmd ps -a --format '{{.Names}}' | grep -qx "$MSSQL_CONTAINER_NAME"; then
  echo "Iniciando container SQL Server 2022 existente ($MSSQL_CONTAINER_NAME)..."
  run_container_cmd start "$MSSQL_CONTAINER_NAME" >/dev/null
else
  echo "Criando e iniciando container SQL Server 2022 ($MSSQL_IMAGE)..."
  run_container_cmd run -d \
    --name "$MSSQL_CONTAINER_NAME" \
    -e "ACCEPT_EULA=Y" \
    -e "MSSQL_PID=Developer" \
    -e "MSSQL_SA_PASSWORD=$MSSQL_PASSWORD" \
    -p "${MSSQL_PORT}:1433" \
    -v "${MSSQL_VOLUME_NAME}:/var/opt/mssql" \
    --restart unless-stopped \
    "$MSSQL_IMAGE" >/dev/null
fi

# 5. Aguardar SQL Server aceitar conexões e popular bancos se necessário
if [[ "${1:-}" == "--reset" ]]; then
  echo "Recriando e populando banco SimuladoLab no SQL Server 2022..."
  "$VENV_PY" "$ROOT_DIR/seed_db.py"
  exit 0
fi

echo "Verificando bancos SimuladoLab e SimuladoProgress no SQL Server 2022..."
"$VENV_PY" "$ROOT_DIR/seed_db.py" --if-missing

echo ""
echo "Iniciando aplicação web em http://127.0.0.1:${APP_PORT} ..."
exec "$VENV_PY" "$ROOT_DIR/app.py" --port "$APP_PORT" "$@"
