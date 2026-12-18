#!/usr/bin/env python3
"""Script portátil para criar e popular as bases SQLite do Simulado SQL Server & API.

Uso:
    python3 seed_db.py
    python3 seed_db.py --reset-progress
    python3 seed_db.py --data-dir ./data
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from simulado.db_lab import SqlLabEngine
from simulado.db_progress import ProgressStore


def populate_databases(
    data_dir: str | Path | None = None,
    reset_progress: bool = False,
) -> dict[str, Any]:
    """Cria/recria `lab_sql.db` com schema, índices e dados iniciais e inicializa `study_progress.db`."""
    base_dir = Path(data_dir) if data_dir is not None else (Path(__file__).resolve().parent / "data")
    base_dir.mkdir(parents=True, exist_ok=True)

    lab_db_path = base_dir / "lab_sql.db"
    progress_db_path = base_dir / "study_progress.db"

    engine = SqlLabEngine(lab_db_path)
    engine.reset()
    schema = engine.get_schema_info()

    progress = ProgressStore(progress_db_path)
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
        "data_dir": str(base_dir.resolve()),
        "lab_db": str(lab_db_path.resolve()),
        "progress_db": str(progress_db_path.resolve()),
        "engine": schema["engine"],
        "tables": tables_summary,
        "total_tables": len(tables_summary),
        "total_rows": total_rows,
        "total_indexes": total_indexes,
        "progress_reset": reset_progress,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Popula e inicializa as bases SQLite (lab_sql.db e study_progress.db) para rodar em qualquer computador."
    )
    parser.add_argument(
        "--data-dir",
        default=str(Path(__file__).resolve().parent / "data"),
        help="Diretório onde os arquivos SQLite serão criados (padrão: ./data)",
    )
    parser.add_argument(
        "--reset-progress",
        action="store_true",
        help="Também zera o histórico de progresso em study_progress.db",
    )
    args = parser.parse_args()

    result = populate_databases(data_dir=args.data_dir, reset_progress=args.reset_progress)

    print("Base de dados populada com sucesso!")
    print(f"  Diretório : {result['data_dir']}")
    print(f"  Lab SQL   : {result['lab_db']}")
    print(f"  Progresso : {result['progress_db']} ({'zerado' if result['progress_reset'] else 'preservado/inicializado'})")
    print(f"  Motor     : {result['engine']}")
    print("  Tabelas   :")
    for name, info in result["tables"].items():
        print(f"    - {name:<16} {info['rows']:>3} linha(s) | {info['indexes']} índice(s)")
    print(f"  Total     : {result['total_tables']} tabelas, {result['total_rows']} registros, {result['total_indexes']} índices.")
    print("\nPronto! Agora execute: python3 app.py --port 8000")


if __name__ == "__main__":
    main()
