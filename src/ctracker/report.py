"""Text reports: alert timeline, scorecard, and a rebaselining evidence summary."""

from __future__ import annotations

import pandas as pd

from .detect import Alert, alerts_until
from .generate import OWNER_SIDE
from .scorecard import scorecard
from .store import Store


def alert_timeline(alerts: list[Alert]) -> str:
    if not alerts:
        return "No alerts."
    lines = []
    for a in alerts:
        lines.append(
            f"Week {a.week:>2}  [{a.level.upper():<8}] {a.contractor}  {a.code}: {a.message}"
        )
    return "\n".join(lines)


def scorecard_text(card: pd.DataFrame, as_of: int) -> str:
    lines = [f"Contractor scorecard, week {as_of}", "=" * 28,
             f"{'Contractor':<14}{'Overall':>8}{'RAG':>7}{'PF(4w)':>8}{'SPI(4w)':>9}{'Exposure':>10}{'Alerts':>8}"]  # fmt: skip
    for r in card.itertuples():
        lines.append(f"{r.contractor:<14}{r.overall:>8.0f}{r.rag.upper():>7}{r.pf4:>8.2f}{r.spi4:>9.2f}"
                     f"{r.exposure_musd:>9.2f}M{r.alerts:>8}")  # fmt: skip
    return "\n".join(lines)


def evidence_summary(store: Store, contractor: str, as_of: int, alerts: list[Alert]) -> str:
    card = scorecard(store, as_of, alerts).set_index("contractor").loc[contractor]
    cats = store.co_days_by_category(contractor, as_of)
    owner_days = int(cats[cats["category"].isin(OWNER_SIDE)]["days_impact"].sum())
    contractor_days = int(cats[~cats["category"].isin(OWNER_SIDE)]["days_impact"].sum())
    cl = store.claims[
        (store.claims["contractor"] == contractor) & (store.claims["week_raised"] <= as_of)
    ]
    mine = [a for a in alerts_until(alerts, as_of) if a.contractor == contractor]
    lines = [
        f"# Rebaselining evidence pack: {contractor} (week {as_of})", "",
        f"- Overall score **{card['overall']:.0f}/100 ({card['rag'].upper()})**; 4-week productivity factor "
        f"{card['pf4']:.2f}; 4-week progress rate {card['spi4']:.2f} of plan.",
        f"- Commercial exposure: **{card['exposure_musd']:.2f} MUSD** (pending change orders plus open claims).",
        f"- Change-order schedule impact raised: **{owner_days} days owner-side** categories versus "
        f"**{contractor_days} days contractor-initiated**.",
        f"- Claims raised: {len(cl)} worth {cl['value_musd'].sum():.2f} MUSD.", "",
        "## Change orders by category", "", "| Category | Count | Value (MUSD) | Days impact |", "|---|---:|---:|---:|",
    ]  # fmt: skip
    for r in cats.itertuples():
        lines.append(f"| {r.category} | {r.count} | {r.value_musd:.2f} | {int(r.days_impact)} |")
    lines += ["", "## Alerts to date", ""] + (
        [f"- Week {a.week}: {a.code}. {a.message}" for a in mine] or ["- None."]
    )
    lines += [
        "",
        "_This summary supports a commercial discussion. It is not a legal or entitlement assessment._",
    ]
    return "\n".join(lines)
