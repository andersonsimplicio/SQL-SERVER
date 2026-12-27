#!/usr/bin/env python3
"""Entrypoint to launch the SQL Server 2022 & API Integration Interview Simulator web app."""

from __future__ import annotations

import argparse
import sys

from simulado.distro import SqlServerConfig, detect_distro, ensure_sqlserver_container
from simulado.server import create_server


def main() -> None:
    parser = argparse.ArgumentParser(description="Simulado Entrevista Técnica: SQL Server 2022 Real & Integração via API")
    parser.add_argument("--host", default="127.0.0.1", help="Host HTTP de escuta (padrão: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="Porta HTTP (padrão: 8000)")
    parser.add_argument("--no-auto-start", action="store_true", help="Não tentar iniciar o container SQL Server 2022 automaticamente")
    args = parser.parse_args()

    cfg = SqlServerConfig.from_env()
    distro = detect_distro(
        preferred_engine=cfg.container_engine,
        container_name=cfg.container_name,
        image=cfg.image,
    )
    print(f"Distro Linux detectada : {distro.pretty_name} (família: {distro.family})")
    for note in distro.adaptations:
        print(f"  • {note}")

    if not args.no_auto_start:
        try:
            boot = ensure_sqlserver_container(cfg, distro=distro)
            print(f"SQL Server 2022        : pronto em {cfg.host}:{cfg.port} ({boot['action']} via {boot['engine']})")
        except RuntimeError as exc:
            print(f"\nERRO ao inicializar o SQL Server 2022:\n{exc}", file=sys.stderr)
            sys.exit(1)

    srv = create_server(host=args.host, port=args.port, config=cfg, auto_start_container=False, verbose=True)
    host, port = srv.server_address
    print(f"Motor conectado        : {srv.ctx.sql_engine.get_server_version()}")
    print(f"Bancos ativos          : {srv.ctx.sql_engine.database} (Lab) | {srv.ctx.progress.database} (Progresso)")
    print(f"Simulado Técnico       : http://{host}:{port}")
    print("Pressione Ctrl+C para encerrar.")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nEncerrando servidor...")
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
