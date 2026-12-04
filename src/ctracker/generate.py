"""Synthetic project data: four contractors with deliberately different behaviours.

All data is ILLUSTRATIVE. Each contractor is scripted to show one pattern the detectors should find:

- Contractor A: steady and healthy (the control case).
- Contractor B: productivity drifts down from week 14.
- Contractor C: change orders surge from week 16, and claims build from week 20.
- Contractor D: progress slips from week 10, and owner-delay change orders sit unresolved.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

CONTRACTORS = ("Contractor A", "Contractor B", "Contractor C", "Contractor D")
WEEKS = 30
CATEGORIES = (
    "owner_scope_change", "design_change", "site_condition", "owner_delay", "contractor_initiated",
)  # fmt: skip
OWNER_SIDE = {"owner_scope_change", "design_change", "site_condition", "owner_delay"}

_CO_RATE = {"A": 0.4, "B": 0.5, "C": 0.5, "D": 0.5}
_CO_MIX = {
    "A": [0.25, 0.35, 0.20, 0.10, 0.10],
    "B": [0.20, 0.30, 0.25, 0.10, 0.15],
    "C": [0.10, 0.20, 0.10, 0.05, 0.55],
    "D": [0.15, 0.15, 0.15, 0.50, 0.05],
}


def _planned_curve(weeks: int) -> np.ndarray:
    """Cumulative planned progress (%) as an S-curve ending at 75% in the last week."""
    t = np.arange(0, weeks + 1)
    s = 1 / (1 + np.exp(-(t - weeks / 2) / 5))
    s = (s - s[0]) / (s[-1] - s[0])
    return 75 * s[1:]


def generate(seed: int = 11, weeks: int = WEEKS) -> dict[str, pd.DataFrame]:
    planned_cum = _planned_curve(weeks)
    planned_inc = np.diff(np.r_[0.0, planned_cum])
    t = np.arange(1, weeks + 1)
    progress, change_orders, claims = [], [], []
    co_id = claim_id = 0

    for k, name in enumerate(CONTRACTORS):
        letter = name[-1]
        rng = np.random.default_rng(seed * 100 + k)

        pf = {"A": 1.0, "B": 1.0, "C": 0.97, "D": 1.0}[letter] + rng.normal(0, 0.04, weeks)
        if letter == "B":
            pf = pf - np.clip(t - 13, 0, None) * 0.015
        pf = np.clip(pf, 0.5, 1.3)

        if letter == "B":
            mult = pf**0.7
        elif letter == "D":
            mult = 1 - np.clip(t - 9, 0, None) * 0.012 + rng.normal(0, 0.015, weeks)
        else:
            mult = (1.0 if letter == "A" else 0.98) + rng.normal(0, 0.02, weeks)
        actual_inc = planned_inc * mult
        actual_cum = np.cumsum(actual_inc)
        earned = actual_inc * 1000
        for w in range(weeks):
            progress.append({
                "contractor": name, "week": w + 1,
                "planned_pct": round(float(planned_cum[w]), 2),
                "actual_pct": round(float(actual_cum[w]), 2),
                "earned_hours": round(float(earned[w]), 1),
                "actual_hours": round(float(earned[w] / pf[w]), 1),
            })  # fmt: skip

        rate = np.full(weeks, _CO_RATE[letter])
        if letter == "C":
            rate[15:] = 2.0
        for w, n in enumerate(rng.poisson(rate), start=1):
            for _ in range(n):
                cat = str(rng.choice(CATEGORIES, p=_CO_MIX[letter]))
                value = float(np.exp(rng.normal(np.log(0.12), 0.7)))
                if letter == "C" and w >= 16:
                    value *= 1.5
                if letter == "D" and cat == "owner_delay":
                    value *= 3.0
                days = int({"site_condition": rng.integers(2, 16), "owner_delay": rng.integers(3, 21),
                            "contractor_initiated": rng.integers(0, 7)}.get(cat, rng.integers(0, 9)))  # fmt: skip
                lag = int(rng.integers(3, 9))
                stuck = letter == "D" and cat == "owner_delay" and 6 <= w <= 16
                closed = None if stuck or w + lag > weeks else w + lag
                p_ok = 0.3 if cat == "contractor_initiated" else 0.75
                status = (
                    "pending"
                    if closed is None
                    else ("approved" if rng.random() < p_ok else "rejected")
                )
                co_id += 1
                change_orders.append({
                    "co_id": f"CO-{co_id:03d}", "contractor": name, "week_raised": w,
                    "value_musd": round(value, 3), "category": cat, "days_impact": days,
                    "final_status": status, "week_closed": closed,
                })  # fmt: skip

        claim_weeks = {"B": [22], "C": [20, 22, 25, 27, 29]}.get(letter, [])
        for w in claim_weeks:
            claim_id += 1
            claims.append({
                "claim_id": f"CL-{claim_id:03d}", "contractor": name, "week_raised": w,
                "value_musd": round(float(rng.uniform(0.9, 2.6)), 2),
                "basis": str(rng.choice(["disruption", "delay"])), "week_closed": None,
            })  # fmt: skip

    return {
        "progress": pd.DataFrame(progress),
        "change_orders": pd.DataFrame(change_orders),
        "claims": pd.DataFrame(
            claims,
            columns=["claim_id", "contractor", "week_raised", "value_musd", "basis", "week_closed"],
        ),
    }
