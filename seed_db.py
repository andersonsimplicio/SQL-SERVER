#!/usr/bin/env python3
"""Script portátil para criar e popular as bases no Microsoft SQL Server 2022.

Adapta-se automaticamente à distribuição Linux (Fedora/RHEL com Podman/Docker + SELinux,
Linux Mint/Ubuntu/Debian com Docker/Podman + apt) e garante o container SQL Server 2022 ativo.

Uso:
    python3 seed_db.py                  # Recria e popula SimuladoLab + inicializa SimuladoProgress
    python3 seed_db.py --if-missing     # Só cria/popula se SimuladoLab ainda não existir
    python3 seed_db.py --reset-progress # Também zera o histórico de progresso em SimuladoProgress
"""

from __future__ import annotations

import argparse
from typing import Any

from simulado.db_lab import SqlLabEngine
from simulado.db_progress import ProgressStore
from simulado.distro import SqlServerConfig, detect_distro, ensure_sqlserver_container


def populate_databases(
    config: SqlServerConfig | None = None,
    lab_db: str | None = None,
    progress_db: str | None = None,
    reset_progress: bool = False,
    if_missing: bool = False,
    auto_start_container: bool = True,
) -> dict[str, Any]:
    """Cria/popula o banco `SimuladoLab` e inicializa `SimuladoProgress` no SQL Server 2022."""
    cfg = config or SqlServerConfig.from_env()
    distro = detect_distro(
        preferred_engine=cfg.container_engine,
        container_name=cfg.container_name,
        image=cfg.image,
    )
    if auto_start_container:
        ensure_sqlserver_container(cfg, distro=distro)

    engine = SqlLabEngine(cfg, database=lab_db or cfg.lab_db, ensure_exists=False)
    if if_missing:
        recreated = engine.ensure_initialized()
    else:
        engine.reset()
        recreated = True

    schema = engine.get_schema_info()

    progress = ProgressStore(cfg, database=progress_db or cfg.progress_db)
    if reset_progress:
        progress.reset_progress()

    tables_summary = {
        tbl["name"]: {
            "rows": tbl["row_count"],
            "indexes": len(tbl["indexes"]),
        }
        for tbl in schema["tables"]
    }
    total_rows = sum(info["rows"] for info in tables_summary.values())
    total_indexes = sum(info["indexes"] for info in tables_summary.values())

    return {
        "host": cfg.host,
        "port": cfg.port,
        "lab_db": engine.database,
        "progress_db": progress.database,
        "engine": schema["engine"],
        "distro": distro.to_dict(),
        "recreated": recreated,
        "tables": tables_summary,
        "total_tables": len(tables_summary),
        "total_rows": total_rows,
        "total_indexes": total_indexes,
        "progress_reset": reset_progress,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Popula e inicializa os bancos SimuladoLab e SimuladoProgress no Microsoft SQL Server 2022."
    )
    parser.add_argument(
        "--if-missing",
        action="store_true",
        help="Só cria e popula SimuladoLab caso ainda não exista no SQL Server 2022",
    )
    parser.add_argument(
        "--reset-progress",
        action="store_true",
        help="Também zera o histórico de progresso em SimuladoProgress",
    )
    parser.add_argument(
        "--no-auto-start",
        action="store_true",
        help="Não tentar subir automaticamente o container SQL Server 2022",
    )
    args = parser.parse_args()

    result = populate_databases(
        reset_progress=args.reset_progress,
        if_missing=args.if_missing,
        auto_start_container=not args.no_auto_start,
    )

    action_label = "populada com sucesso!" if result["recreated"] else "já estava inicializada (mantida)."
    print(f"Base SQL Server 2022 {action_label}")
    print(f"  Distro    : {result['distro']['pretty_name']} (família: {result['distro']['family']})")
    print(f"  Conexão   : {result['host']}:{result['port']}")
    print(f"  Lab SQL   : {result['lab_db']}")
    print(f"  Progresso : {result['progress_db']} ({'zerado' if result['progress_reset'] else 'preservado/inicializado'})")
    print(f"  Motor     : {result['engine']}")
    print("  Tabelas   :")
    for name, info in result["tables"].items():
        print(f"    - {name:<16} {info['rows']:>3} linha(s) | {info['indexes']} índice(s)")
    print(f"  Total     : {result['total_tables']} tabelas, {result['total_rows']} registros, {result['total_indexes']} índices.")
    print("\nPronto! Execute: ./start.sh  (ou .venv/bin/python app.py --port 8000)")


if __name__ == "__main__":
    main()
