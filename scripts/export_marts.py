"""Export every table in the marts schema to Parquet.

The dashboard reads these files, and they are published next to it so anyone
can query them in the browser with DuckDB (https://shell.duckdb.org).
"""

from __future__ import annotations

import argparse
from pathlib import Path

import duckdb


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=Path("warehouse/spend_to_shelf.duckdb"))
    parser.add_argument("--schema", default="marts")
    parser.add_argument("--out", type=Path, default=Path("warehouse/exports"))
    args = parser.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(args.db), read_only=True) as con:
        tables = [
            row[0]
            for row in con.execute(
                "select table_name from information_schema.tables "
                "where table_schema = ? order by table_name",
                [args.schema],
            ).fetchall()
        ]
        for table in tables:
            target = args.out / f"{table}.parquet"
            con.execute(f"copy {args.schema}.{table} to '{target}' (format parquet)")
            print(f"  {args.schema}.{table} -> {target}")
    print(f"Exported {len(tables)} tables to {args.out}/")


if __name__ == "__main__":
    main()
