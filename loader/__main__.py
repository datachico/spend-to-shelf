"""Load the files in raw/ into the `raw` schema of the DuckDB warehouse.

Milestone 2 fills this in: CSV and Parquet are read directly by DuckDB, the
messy Excel files through a small parser. For now it creates the warehouse
file and the `raw` schema so dbt has somewhere to build.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import duckdb


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=Path("raw"))
    parser.add_argument("--db", type=Path, default=Path("warehouse/spend_to_shelf.duckdb"))
    args = parser.parse_args()

    args.db.parent.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(args.db)) as con:
        con.execute("create schema if not exists raw")

    files = [p for p in args.raw.rglob("*") if p.is_file()] if args.raw.exists() else []
    print(f"Warehouse ready at {args.db}. Found {len(files)} raw files; loading arrives in Milestone 2.")


if __name__ == "__main__":
    main()
