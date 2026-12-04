"""Causal early-warning rules.

Every rule uses only data available up to the week it fires, so scanning the full history and
filtering by week gives exactly what a live monitor would have seen.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

BASELINE_WEEKS = 8
CUSUM_K = 0.5  # slack, in baseline standard deviations
CUSUM_H = 4.0  # decision threshold, in baseline standard deviations
PF_CRITICAL = 0.85
SLIP_WARN, SLIP_CRIT, SLIP_WEEKS = 0.90, 0.80, 3
SURGE_MULTIPLE, SURGE_MIN_COUNT, SURGE_MIN_MUSD, SURGE_BASELINE_WEEKS = 2.5, 6, 0.6, 10
CLAIMS_WARN_MUSD, CLAIMS_CRIT_MUSD = 2.0, 5.0
AGED_WEEKS, AGED_MIN_MUSD = 8, 1.0
_LEVELS = {"critical": 0, "warning": 1}


@dataclass(frozen=True)
class Alert:
    week: int
    contractor: str
    level: str  # critical | warning
    code: str
    message: str


def _pf_series(progress: pd.DataFrame, contractor: str) -> pd.Series:
    d = progress[progress["contractor"] == contractor].sort_values("week")
    return pd.Series((d["earned_hours"] / d["actual_hours"]).to_numpy(), index=d["week"].to_numpy())


def cusum_lower(values: np.ndarray, mu0: float, sigma: float) -> np.ndarray:
    """One-sided lower CUSUM statistic in units of sigma (high means drifting below mu0)."""
    s, out = 0.0, []
    for x in values:
        s = max(0.0, s + (mu0 - x) / sigma - CUSUM_K)
        out.append(s)
    return np.asarray(out)


def productivity_alerts(progress: pd.DataFrame) -> list[Alert]:
    alerts = []
    for name in progress["contractor"].unique():
        pf = _pf_series(progress, name)
        base = pf.iloc[:BASELINE_WEEKS]
        mu0, sigma = float(base.mean()), max(float(base.std(ddof=1)), 0.02)
        rest = pf.iloc[BASELINE_WEEKS:]
        stat = cusum_lower(rest.to_numpy(), mu0, sigma)
        hit = np.flatnonzero(stat > CUSUM_H)
        if hit.size:
            week = int(rest.index[hit[0]])
            pf4 = float(pf.loc[:week].tail(4).mean())
            alerts.append(Alert(week, name, "warning", "PRODUCTIVITY_DRIFT",
                                f"Productivity has drifted below its baseline (PF {pf4:.2f} over the last 4 weeks vs {mu0:.2f})."))  # fmt: skip
        roll = pf.rolling(4).mean()
        low = roll[roll < PF_CRITICAL]
        if not low.empty:
            alerts.append(Alert(int(low.index[0]), name, "critical", "PRODUCTIVITY_LOW",
                                f"4-week productivity factor is {low.iloc[0]:.2f}, below {PF_CRITICAL}."))  # fmt: skip
    return alerts


def spi4_series(progress: pd.DataFrame, contractor: str) -> pd.Series:
    d = progress[progress["contractor"] == contractor].sort_values("week").set_index("week")
    return d["actual_pct"].diff(4) / d["planned_pct"].diff(4)


def slip_alerts(progress: pd.DataFrame) -> list[Alert]:
    alerts = []
    for name in progress["contractor"].unique():
        spi = spi4_series(progress, name).dropna()
        for level, limit in (("warning", SLIP_WARN), ("critical", SLIP_CRIT)):
            below = (spi < limit).astype(int).rolling(SLIP_WEEKS).sum() == SLIP_WEEKS
            if below.any():
                week = int(below[below].index[0])
                alerts.append(Alert(week, name, level, "SCHEDULE_SLIP",
                                    f"4-week progress rate has been below {limit:.0%} of plan for {SLIP_WEEKS} weeks (SPI {spi.loc[week]:.2f})."))  # fmt: skip
    return alerts


def surge_alerts(change_orders: pd.DataFrame, weeks: int) -> list[Alert]:
    """Fire when 4-week change-order volume is far above the contractor's own early baseline."""
    alerts = []
    idx = range(1, weeks + 1)
    for name, d in change_orders.groupby("contractor"):
        count = d.groupby("week_raised").size().reindex(idx, fill_value=0)
        value = d.groupby("week_raised")["value_musd"].sum().reindex(idx, fill_value=0.0)
        base4 = max(4 * float(count.iloc[:SURGE_BASELINE_WEEKS].mean()), 1.0)
        limit = max(SURGE_MULTIPLE * base4, SURGE_MIN_COUNT)
        c4, v4 = count.rolling(4).sum(), value.rolling(4).sum()
        hit = (c4 >= limit) & (v4 >= SURGE_MIN_MUSD)
        hit.iloc[:SURGE_BASELINE_WEEKS] = False
        if hit.any():
            week = int(hit[hit].index[0])
            alerts.append(Alert(week, name, "warning", "CHANGE_ORDER_SURGE",
                                f"{int(c4.loc[week])} change orders worth {v4.loc[week]:.2f} MUSD raised in the last 4 weeks (baseline about {base4:.1f} per 4 weeks)."))  # fmt: skip
    return alerts


def _open_at(df: pd.DataFrame, week: int) -> pd.DataFrame:
    closed = df["week_closed"].fillna(10**6)
    return df[(df["week_raised"] <= week) & (closed > week)]


def claims_alerts(claims: pd.DataFrame, weeks: int) -> list[Alert]:
    alerts = []
    for name, d in claims.groupby("contractor"):
        for level, limit in (("warning", CLAIMS_WARN_MUSD), ("critical", CLAIMS_CRIT_MUSD)):
            for w in range(1, weeks + 1):
                total = float(_open_at(d, w)["value_musd"].sum())
                if total >= limit:
                    alerts.append(Alert(w, name, level, "CLAIMS_BUILDUP",
                                        f"Open claims total {total:.2f} MUSD (threshold {limit:.1f})."))  # fmt: skip
                    break
    return alerts


def aged_alerts(change_orders: pd.DataFrame, weeks: int) -> list[Alert]:
    alerts = []
    for name, d in change_orders.groupby("contractor"):
        for w in range(1, weeks + 1):
            open_ = _open_at(d, w)
            old = open_[w - open_["week_raised"] >= AGED_WEEKS]
            if float(old["value_musd"].sum()) >= AGED_MIN_MUSD:
                alerts.append(Alert(w, name, "warning", "AGED_CHANGE_ORDERS",
                                    f"{len(old)} change orders open {AGED_WEEKS}+ weeks, worth {old['value_musd'].sum():.2f} MUSD."))  # fmt: skip
                break
    return alerts


def scan(progress: pd.DataFrame, change_orders: pd.DataFrame, claims: pd.DataFrame) -> list[Alert]:
    weeks = int(progress["week"].max())
    alerts = (
        productivity_alerts(progress) + slip_alerts(progress) + surge_alerts(change_orders, weeks)
        + claims_alerts(claims, weeks) + aged_alerts(change_orders, weeks)
    )  # fmt: skip
    return sorted(alerts, key=lambda a: (a.week, _LEVELS[a.level], a.contractor, a.code))


def alerts_until(alerts: list[Alert], week: int) -> list[Alert]:
    return [a for a in alerts if a.week <= week]
