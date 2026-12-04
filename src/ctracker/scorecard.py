"""Contractor scorecard: productivity, progress and commercial health in one view."""

from __future__ import annotations

import pandas as pd

from .detect import Alert, alerts_until, spi4_series
from .store import Store

WEIGHTS = {"productivity": 0.35, "progress": 0.25, "commercial": 0.40}
EXPOSURE_SCALE_MUSD = 6.0  # exposure at which the commercial score reaches 0 (illustrative)


def _scale(value: float, low: float = 0.7, high: float = 1.0) -> float:
    return max(0.0, min(1.0, (value - low) / (high - low))) * 100


def rag(score: float) -> str:
    return "green" if score >= 80 else "amber" if score >= 60 else "red"


def scorecard(store: Store, as_of: int, alerts: list[Alert] | None = None) -> pd.DataFrame:
    exposure = store.exposure(as_of).set_index("contractor")
    open_alerts = alerts_until(alerts or [], as_of)
    rows = []
    for name in sorted(store.progress["contractor"].unique()):
        d = store.progress[
            (store.progress["contractor"] == name) & (store.progress["week"] <= as_of)
        ]
        pf4 = float((d["earned_hours"] / d["actual_hours"]).tail(4).mean())
        spi = spi4_series(store.progress, name).loc[:as_of].dropna()
        spi4 = float(spi.iloc[-1]) if not spi.empty else 1.0
        exp = float(exposure.loc[name, "exposure_musd"])
        scores = {
            "productivity": _scale(pf4),
            "progress": _scale(spi4),
            "commercial": 100 - min(exp / EXPOSURE_SCALE_MUSD, 1.0) * 100,
        }
        overall = sum(WEIGHTS[k] * v for k, v in scores.items())
        rows.append({
            "contractor": name, "pf4": round(pf4, 3), "spi4": round(spi4, 3), "exposure_musd": round(exp, 2),
            "productivity_score": round(scores["productivity"], 1), "progress_score": round(scores["progress"], 1),
            "commercial_score": round(scores["commercial"], 1), "overall": round(overall, 1),
            "rag": rag(overall), "alerts": sum(a.contractor == name for a in open_alerts),
        })  # fmt: skip
    return pd.DataFrame(rows)
