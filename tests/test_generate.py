import pandas as pd

from ctracker.generate import CONTRACTORS, WEEKS, generate


def test_shapes_and_columns(tables):
    assert len(tables["progress"]) == len(CONTRACTORS) * WEEKS
    assert {
        "contractor",
        "week",
        "planned_pct",
        "actual_pct",
        "earned_hours",
        "actual_hours",
    } <= set(tables["progress"].columns)
    assert (tables["progress"]["actual_hours"] > 0).all()
    assert set(tables["claims"]["contractor"]) == {"Contractor B", "Contractor C"}


def test_deterministic_for_seed():
    pd.testing.assert_frame_equal(generate(3)["progress"], generate(3)["progress"])
    assert not generate(3)["progress"].equals(generate(4)["progress"])


def test_progress_is_cumulative(tables):
    for _, d in tables["progress"].groupby("contractor"):
        assert d["actual_pct"].is_monotonic_increasing
        assert d["planned_pct"].is_monotonic_increasing
