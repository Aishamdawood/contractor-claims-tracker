import numpy as np

from ctracker import alerts_until, scan
from ctracker.detect import CUSUM_H, cusum_lower


def codes(alerts, contractor):
    return {a.code for a in alerts if a.contractor == contractor}


def test_cusum_quiet_on_stable_series():
    rng = np.random.default_rng(0)
    stat = cusum_lower(rng.normal(1.0, 0.04, 200), 1.0, 0.04)
    assert stat.max() < CUSUM_H


def test_cusum_detects_step_down_quickly():
    series = np.r_[np.ones(10), np.full(10, 0.9)]
    stat = cusum_lower(series, 1.0, 0.04)
    assert np.flatnonzero(stat > CUSUM_H)[0] <= 12  # within two weeks of the step


def test_healthy_contractor_has_no_alerts(alerts):
    assert not [a for a in alerts if a.contractor == "Contractor A"]


def test_scripted_patterns_are_found(alerts):
    assert {"PRODUCTIVITY_DRIFT", "PRODUCTIVITY_LOW"} <= codes(alerts, "Contractor B")
    assert {"CHANGE_ORDER_SURGE", "CLAIMS_BUILDUP"} <= codes(alerts, "Contractor C")
    assert {"SCHEDULE_SLIP", "AGED_CHANGE_ORDERS"} <= codes(alerts, "Contractor D")


def test_drift_is_flagged_soon_after_it_starts(alerts):
    week = next(
        a.week for a in alerts if a.contractor == "Contractor B" and a.code == "PRODUCTIVITY_DRIFT"
    )
    assert 14 <= week <= 20  # drift starts in week 14


def test_alerts_are_sorted_and_levels_valid(alerts):
    assert [a.week for a in alerts] == sorted(a.week for a in alerts)
    assert {a.level for a in alerts} <= {"warning", "critical"}


def test_rules_are_causal(store, alerts):
    """Scanning truncated data must reproduce the same alerts as filtering the full scan."""
    for w in (18, 22, 26):
        part = scan(
            store.progress[store.progress["week"] <= w],
            store.change_orders[store.change_orders["week_raised"] <= w],
            store.claims[store.claims["week_raised"] <= w],
        )
        assert part == alerts_until(alerts, w)
