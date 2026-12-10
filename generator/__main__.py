"""Write every source file into raw/, shaped the way it would really arrive.

Milestone 1 fills this in: stores, campaigns, Where to Buy events, orders and
broker files, with the planted spend-to-reorder effect and data quality issues.
For now it only prepares the folder layout so the rest of the pipeline runs.
"""

from __future__ import annotations

import argparse
from pathlib import Path

SOURCE_FOLDERS = [
    "google_ads",
    "meta_ads",
    "tiktok_ads",
    "where_to_buy",
    "shopify",
    "summit",
    "valuemart",
    "freshfields",
    "mapping",
]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("raw"), help="output folder")
    parser.add_argument("--seed", type=int, default=42, help="random seed")
    args = parser.parse_args()

    for folder in SOURCE_FOLDERS:
        (args.out / folder).mkdir(parents=True, exist_ok=True)

    print(f"Prepared {args.out}/ with {len(SOURCE_FOLDERS)} source folders.")
    print("Synthetic data generation arrives in Milestone 1; no files written yet.")


if __name__ == "__main__":
    main()
