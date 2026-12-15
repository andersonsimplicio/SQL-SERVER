#!/usr/bin/env python3
"""Entrypoint to launch the SQL Server & API Integration Interview Simulator web app."""

from __future__ import annotations

import argparse
from pathlib import Path

from simulado.server import create_server


def main() -> None:
    parser = argparse.ArgumentParser(description="Simulado Entrevista Técnica: SQL Server & Integração via API")
    parser.add_argument("--host", default="127.0.0.1", help="Host de escuta (padrão: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="Porta HTTP (padrão: 8000)")
    parser.add_argument("--data-dir", default=str(Path(__file__).resolve().parent / "data"), help="Diretório dos bancos SQLite")
    args = parser.parse_args()

    srv = create_server(host=args.host, port=args.port, data_dir=args.data_dir, verbose=True)
    host, port = srv.server_address
    print(f"Simulado Entrevista Técnica rodando em http://{host}:{port}")
    print("Pressione Ctrl+C para encerrar.")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nEncerrando servidor...")
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
