"""A log of every planted data quality problem, written to truth/planted_issues.csv."""

from __future__ import annotations

import pandas as pd


class IssueLog:
    def __init__(self) -> None:
        self.rows: list[dict] = []

    def add(self, issue: str, source: str, where: str, rows_affected: int, detail: str = "") -> None:
        self.rows.append({"issue": issue, "source": source, "where": where,
                          "rows_affected": int(rows_affected), "detail": detail})

    def frame(self) -> pd.DataFrame:
        return pd.DataFrame(self.rows, columns=["issue", "source", "where", "rows_affected", "detail"])
