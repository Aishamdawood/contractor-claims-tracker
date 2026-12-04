"""DuckDB-backed store: SQL for the aggregations, pandas for the detectors."""

from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd


def _clean(tables: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    out = {k: v.copy() for k, v in tables.items()}
    for key in ("change_orders", "claims"):
        out[key]["week_closed"] = out[key]["week_closed"].astype("Int64")
    return out


class Store:
    def __init__(self, tables: dict[str, pd.DataFrame]) -> None:
        self.tables = _clean(tables)
        self.con = duckdb.connect()
        for name, df in self.tables.items():
            self.con.register(name, df)

    @classmethod
    def from_dir(cls, path: str | Path) -> Store:
        path = Path(path)
        return cls(
            {n: pd.read_csv(path / f"{n}.csv") for n in ("progress", "change_orders", "claims")}
        )

    @property
    def progress(self) -> pd.DataFrame:
        return self.tables["progress"]

    @property
    def change_orders(self) -> pd.DataFrame:
        return self.tables["change_orders"]

    @property
    def claims(self) -> pd.DataFrame:
        return self.tables["claims"]

    def exposure(self, as_of: int) -> pd.DataFrame:
        """Commercial exposure per contractor: pending change orders plus open claims."""
        sql = """
        WITH co AS (
          SELECT contractor, SUM(value_musd) AS pending_co_musd FROM change_orders
          WHERE week_raised <= ? AND (week_closed IS NULL OR week_closed > ?) GROUP BY contractor),
        cl AS (
          SELECT contractor, SUM(value_musd) AS open_claims_musd FROM claims
          WHERE week_raised <= ? AND (week_closed IS NULL OR week_closed > ?) GROUP BY contractor),
        names AS (SELECT DISTINCT contractor FROM progress)
        SELECT n.contractor,
               ROUND(COALESCE(co.pending_co_musd, 0), 3) AS pending_co_musd,
               ROUND(COALESCE(cl.open_claims_musd, 0), 3) AS open_claims_musd,
               ROUND(COALESCE(co.pending_co_musd, 0) + COALESCE(cl.open_claims_musd, 0), 3) AS exposure_musd
        FROM names n LEFT JOIN co USING (contractor) LEFT JOIN cl USING (contractor)
        ORDER BY n.contractor"""
        return self.con.execute(sql, [as_of] * 4).df()

    def co_days_by_category(self, contractor: str, as_of: int) -> pd.DataFrame:
        sql = """
        SELECT category, COUNT(*) AS count, ROUND(SUM(value_musd), 2) AS value_musd,
               SUM(days_impact) AS days_impact
        FROM change_orders WHERE contractor = ? AND week_raised <= ?
        GROUP BY category ORDER BY days_impact DESC"""
        return self.con.execute(sql, [contractor, as_of]).df()
