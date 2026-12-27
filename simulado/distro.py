"""Linux distro detection and adaptive SQL Server 2022 container orchestration.

Automatically detects Fedora / RHEL, Linux Mint / Ubuntu / Debian, and other Linux
distributions via `/etc/os-release`, adapts container runtime selection (Podman vs Docker),
SELinux vs AppArmor flags, permission handling, and installs/diagnostics hints.
"""

from __future__ import annotations

import dataclasses
import os
import shutil
import socket
import subprocess
import time
from pathlib import Path
from typing import Any


DEFAULT_MSSQL_HOST = "127.0.0.1"
DEFAULT_MSSQL_PORT = 1433
DEFAULT_MSSQL_USER = "sa"
DEFAULT_MSSQL_PASSWORD = "SqlLab@2026Strong!"
DEFAULT_LAB_DB = "SimuladoLab"
DEFAULT_PROGRESS_DB = "SimuladoProgress"
DEFAULT_CONTAINER_NAME = "simulado-sqlserver2022"
DEFAULT_MSSQL_IMAGE = "mcr.microsoft.com/mssql/server:2022-latest"
DEFAULT_VOLUME_NAME = "simulado_mssql2022_data"


def load_dotenv(env_path: Path | None = None) -> dict[str, str]:
    """Load simple KEY=VALUE entries from `.env` without overriding existing environment variables."""
    target = env_path or (Path(__file__).resolve().parent.parent / ".env")
    loaded: dict[str, str] = {}
    if not target.is_file():
        return loaded
    for raw_line in target.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key:
            loaded[key] = val
            os.environ.setdefault(key, val)
    return loaded


@dataclasses.dataclass
class SqlServerConfig:
    host: str = DEFAULT_MSSQL_HOST
    port: int = DEFAULT_MSSQL_PORT
    user: str = DEFAULT_MSSQL_USER
    password: str = DEFAULT_MSSQL_PASSWORD
    lab_db: str = DEFAULT_LAB_DB
    progress_db: str = DEFAULT_PROGRESS_DB
    container_name: str = DEFAULT_CONTAINER_NAME
    image: str = DEFAULT_MSSQL_IMAGE
    volume_name: str = DEFAULT_VOLUME_NAME
    container_engine: str = "auto"

    @classmethod
    def from_env(cls, env_path: Path | None = None) -> "SqlServerConfig":
        load_dotenv(env_path)
        return cls(
            host=os.environ.get("MSSQL_HOST", DEFAULT_MSSQL_HOST),
            port=int(os.environ.get("MSSQL_PORT", str(DEFAULT_MSSQL_PORT))),
            user=os.environ.get("MSSQL_USER", DEFAULT_MSSQL_USER),
            password=os.environ.get("MSSQL_PASSWORD", DEFAULT_MSSQL_PASSWORD),
            lab_db=os.environ.get("MSSQL_LAB_DB", DEFAULT_LAB_DB),
            progress_db=os.environ.get("MSSQL_PROGRESS_DB", DEFAULT_PROGRESS_DB),
            container_name=os.environ.get("MSSQL_CONTAINER_NAME", DEFAULT_CONTAINER_NAME),
            image=os.environ.get("MSSQL_IMAGE", DEFAULT_MSSQL_IMAGE),
            volume_name=os.environ.get("MSSQL_VOLUME_NAME", DEFAULT_VOLUME_NAME),
            container_engine=os.environ.get("CONTAINER_ENGINE", "auto").lower(),
        )


@dataclasses.dataclass
class DistroProfile:
    distro_id: str
    pretty_name: str
    version_id: str
    id_like: list[str]
    ubuntu_codename: str
    family: str  # fedora | mint | debian | arch | other
    pkg_manager: str  # dnf | apt-get | pacman | unknown
    selinux_mode: str  # Enforcing | Permissive | Disabled | None
    uses_selinux: bool
    bind_mount_suffix: str
    container_engine: str | None
    compose_cmd: list[str] | None
    needs_sudo_for_container: bool
    adaptations: list[str]
    install_hints: list[str]

    def to_dict(self) -> dict[str, Any]:
        return dataclasses.asdict(self)


def parse_os_release(content: str) -> dict[str, str]:
    data: dict[str, str] = {}
    for line in content.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, _, v = line.partition("=")
        v = v.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in ('"', "'"):
            v = v[1:-1]
        data[k.strip()] = v
    return data


def _run_quiet(cmd: list[str], timeout: int = 8) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
    except (OSError, subprocess.SubprocessError) as exc:
        return 127, "", str(exc)


def _detect_selinux_mode() -> str:
    if not shutil.which("getenforce"):
        return "None"
    rc, out, _ = _run_quiet(["getenforce"], timeout=3)
    if rc == 0 and out:
        return out
    return "None"


def _probe_engine(engine: str) -> tuple[bool, bool]:
    """Return (usable_without_sudo, installed_but_needs_sudo)."""
    if not shutil.which(engine):
        return False, False
    rc, _, err = _run_quiet([engine, "info"], timeout=6)
    if rc == 0:
        return True, False
    low = err.lower()
    if "permission denied" in low or "got permission denied" in low:
        return False, True
    return False, False


def _engine_has_container(engine: str, container_name: str) -> bool:
    rc, out, _ = _run_quiet([engine, "ps", "-a", "--format", "{{.Names}}"], timeout=6)
    if rc != 0:
        return False
    return container_name in {ln.strip() for ln in out.splitlines() if ln.strip()}


def _engine_has_image(engine: str, image: str) -> bool:
    rc, out, _ = _run_quiet([engine, "images", "--format", "{{.Repository}}:{{.Tag}}"], timeout=6)
    if rc != 0:
        return False
    return image in {ln.strip() for ln in out.splitlines() if ln.strip()}


def _detect_compose(engine: str | None) -> list[str] | None:
    if engine == "docker":
        rc, _, _ = _run_quiet(["docker", "compose", "version"], timeout=4)
        if rc == 0:
            return ["docker", "compose"]
        if shutil.which("docker-compose"):
            return ["docker-compose"]
    elif engine == "podman":
        rc, _, _ = _run_quiet(["podman", "compose", "version"], timeout=4)
        if rc == 0:
            return ["podman", "compose"]
        if shutil.which("podman-compose"):
            return ["podman-compose"]
    return None


def detect_distro(
    os_release_text: str | None = None,
    preferred_engine: str = "auto",
    container_name: str = DEFAULT_CONTAINER_NAME,
    image: str = DEFAULT_MSSQL_IMAGE,
    probe_host: bool = True,
) -> DistroProfile:
    """Detect current Linux distribution and determine optimal SQL Server 2022 container adaptations."""
    if os_release_text is None:
        os_rel_path = Path("/etc/os-release")
        os_release_text = os_rel_path.read_text(encoding="utf-8") if os_rel_path.is_file() else ""

    parsed = parse_os_release(os_release_text)
    distro_id = parsed.get("ID", "unknown").lower()
    pretty_name = parsed.get("PRETTY_NAME") or parsed.get("NAME") or "Linux"
    version_id = parsed.get("VERSION_ID", "")
    id_like = [tok.lower() for tok in parsed.get("ID_LIKE", "").split() if tok.strip()]
    ubuntu_codename = parsed.get("UBUNTU_CODENAME", "")

    all_ids = {distro_id, *id_like}
    if distro_id == "linuxmint":
        family = "mint"
        pkg_manager = "apt-get"
    elif "fedora" in all_ids or "rhel" in all_ids or "centos" in all_ids:
        family = "fedora"
        pkg_manager = "dnf"
    elif "ubuntu" in all_ids or "debian" in all_ids:
        family = "debian"
        pkg_manager = "apt-get"
    elif "arch" in all_ids:
        family = "arch"
        pkg_manager = "pacman"
    else:
        family = "other"
        pkg_manager = "unknown"

    selinux_mode = _detect_selinux_mode() if probe_host else ("Enforcing" if family == "fedora" else "None")
    uses_selinux = selinux_mode.lower() in ("enforcing", "permissive")
    bind_mount_suffix = ":Z" if uses_selinux else ""

    adaptations: list[str] = []
    install_hints: list[str] = []

    if family == "fedora":
        adaptations.append(f"Distro RPM detectada ({pretty_name}): gerenciamento via `dnf` e suporte a Podman/Docker.")
        if uses_selinux:
            adaptations.append(f"SELinux ativo ({selinux_mode}): uso de volume nomeado compatível e rótulo `:Z` em montagens.")
        install_hints.extend([
            "sudo dnf install -y podman podman-compose  # (ou docker-cli/moby-engine)",
            "./start.sh",
        ])
    elif family == "mint":
        base_info = f" (base Ubuntu `{ubuntu_codename}`)" if ubuntu_codename else " (LMDE / Debian)"
        adaptations.append(f"Linux Mint detectado ({pretty_name}){base_info}: gerenciamento via `apt-get` e AppArmor (sem rótulo `:Z`).")
        adaptations.append("Driver puro Python (`python-tds`): dispensa repositório `msodbcsql18` da Microsoft (evita conflitos de codename do Mint).")
        install_hints.extend([
            "sudo apt-get update && sudo apt-get install -y docker.io docker-compose-v2 python3-venv",
            "sudo systemctl enable --now docker && sudo usermod -aG docker $USER",
            "# Faça logout/login (ou execute `newgrp docker`) e rode: ./start.sh",
        ])
    elif family == "debian":
        adaptations.append(f"Distro Debian/Ubuntu detectada ({pretty_name}): gerenciamento via `apt-get` e Docker/Podman sem SELinux `:Z`.")
        install_hints.extend([
            "sudo apt-get update && sudo apt-get install -y docker.io python3-venv",
            "sudo systemctl enable --now docker && sudo usermod -aG docker $USER",
            "./start.sh",
        ])
    else:
        adaptations.append(f"Distro Linux detectada ({pretty_name}): detecção automática de runtime de container.")
        install_hints.append("Instale Docker ou Podman + Python 3 com venv e execute: ./start.sh")

    container_engine: str | None = None
    needs_sudo = False
    compose_cmd: list[str] | None = None

    if probe_host:
        candidates = (
            [preferred_engine]
            if preferred_engine in ("docker", "podman")
            else (["docker", "podman"] if family in ("mint", "debian") else ["podman", "docker"])
        )
        usable: list[str] = []
        sudo_only: list[str] = []
        for eng in candidates:
            ok, need_sudo = _probe_engine(eng)
            if ok:
                usable.append(eng)
            elif need_sudo:
                sudo_only.append(eng)

        # Prefer whichever usable engine already owns the SQL Server container or image
        for eng in usable:
            if _engine_has_container(eng, container_name):
                container_engine = eng
                break
        if container_engine is None:
            for eng in usable:
                if _engine_has_image(eng, image):
                    container_engine = eng
                    break
        if container_engine is None and usable:
            container_engine = usable[0]
        elif container_engine is None and sudo_only:
            container_engine = sudo_only[0]
            needs_sudo = True

        compose_cmd = _detect_compose(container_engine)

        if container_engine:
            sudo_note = " (usuário ainda fora do grupo `docker` — precisa de `sudo` ou `newgrp docker`)" if needs_sudo else ""
            adaptations.append(f"Runtime de container selecionado automaticamente: `{container_engine}`{sudo_note}.")
        else:
            adaptations.append("Nenhum runtime de container ativo (`docker` ou `podman`) foi detectado ainda.")

    return DistroProfile(
        distro_id=distro_id,
        pretty_name=pretty_name,
        version_id=version_id,
        id_like=id_like,
        ubuntu_codename=ubuntu_codename,
        family=family,
        pkg_manager=pkg_manager,
        selinux_mode=selinux_mode,
        uses_selinux=uses_selinux,
        bind_mount_suffix=bind_mount_suffix,
        container_engine=container_engine,
        compose_cmd=compose_cmd,
        needs_sudo_for_container=needs_sudo,
        adaptations=adaptations,
        install_hints=install_hints,
    )


def is_tcp_port_open(host: str, port: int, timeout: float = 1.5) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def wait_for_sqlserver(config: SqlServerConfig, timeout: int = 90) -> bool:
    """Wait until SQL Server 2022 accepts authenticated TDS connections on master."""
    import pytds

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if is_tcp_port_open(config.host, config.port, timeout=1.5):
            try:
                conn = pytds.connect(
                    dsn=config.host,
                    port=config.port,
                    user=config.user,
                    password=config.password,
                    database="master",
                    timeout=3,
                    login_timeout=3,
                    autocommit=True,
                )
                try:
                    with conn.cursor() as cur:
                        cur.execute("SELECT 1")
                        cur.fetchone()
                    return True
                finally:
                    conn.close()
            except Exception:
                pass
        time.sleep(1.5)
    return False


def ensure_sqlserver_container(
    config: SqlServerConfig,
    distro: DistroProfile | None = None,
    wait_timeout: int = 90,
) -> dict[str, Any]:
    """Ensure SQL Server 2022 is running and accepting TDS connections, adapting to the host Linux distro."""
    profile = distro or detect_distro(
        preferred_engine=config.container_engine,
        container_name=config.container_name,
        image=config.image,
    )

    # Fast path: SQL Server is already listening and responding
    if wait_for_sqlserver(config, timeout=2):
        return {
            "ok": True,
            "action": "already_running",
            "engine": profile.container_engine or "external",
            "distro": profile.to_dict(),
        }

    engine = profile.container_engine
    if not engine:
        hints = "\n  ".join(profile.install_hints)
        raise RuntimeError(
            f"SQL Server 2022 não está acessível em {config.host}:{config.port} e nenhum runtime de container "
            f"(Docker/Podman) está ativo nesta máquina ({profile.pretty_name}).\n"
            f"Comandos recomendados para sua distro:\n  {hints}"
        )

    prefix = ["sudo", engine] if profile.needs_sudo_for_container else [engine]

    # Check whether container already exists
    rc_ps, out_ps, _ = _run_quiet([*prefix, "ps", "-a", "--format", "{{.Names}}"], timeout=10)
    existing = {ln.strip() for ln in out_ps.splitlines() if ln.strip()} if rc_ps == 0 else set()

    if config.container_name in existing:
        rc_start, _, err_start = _run_quiet([*prefix, "start", config.container_name], timeout=30)
        if rc_start != 0:
            raise RuntimeError(f"Falha ao iniciar o container `{config.container_name}` via `{engine}`: {err_start}")
        action = "started_existing"
    else:
        run_cmd = [
            *prefix,
            "run",
            "-d",
            "--name",
            config.container_name,
            "-e",
            "ACCEPT_EULA=Y",
            "-e",
            "MSSQL_PID=Developer",
            "-e",
            f"MSSQL_SA_PASSWORD={config.password}",
            "-p",
            f"{config.port}:1433",
            "-v",
            f"{config.volume_name}:/var/opt/mssql",
            "--restart",
            "unless-stopped",
            config.image,
        ]
        rc_run, _, err_run = _run_quiet(run_cmd, timeout=300)
        if rc_run != 0:
            raise RuntimeError(
                f"Falha ao criar o container SQL Server 2022 via `{engine}` ({profile.pretty_name}): {err_run}"
            )
        action = "created_and_started"

    if not wait_for_sqlserver(config, timeout=wait_timeout):
        _, logs, _ = _run_quiet([*prefix, "logs", "--tail", "30", config.container_name], timeout=10)
        raise RuntimeError(
            f"O container `{config.container_name}` iniciou, mas o SQL Server 2022 não respondeu em "
            f"{config.host}:{config.port} após {wait_timeout}s.\nÚltimos logs:\n{logs}"
        )

    return {
        "ok": True,
        "action": action,
        "engine": engine,
        "distro": profile.to_dict(),
    }
