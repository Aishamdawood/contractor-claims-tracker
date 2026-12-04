import pytest

from ctracker import scorecard
from ctracker.scorecard import WEIGHTS, rag


def pandas_exposure(store, contractor, week):
    def open_value(df):
        closed = df["week_closed"].fillna(10**6)
        d = df[(df["contractor"] == contractor) & (df["week_raised"] <= week) & (closed > week)]
        return float(d["value_musd"].sum())

    return open_value(store.change_orders) + open_value(store.claims)


def test_sql_exposure_matches_pandas(store):
    for week in (10, 20, 30):
        sql = store.exposure(week).set_index("contractor")["exposure_musd"]
        for name in sql.index:
            assert sql[name] == pytest.approx(pandas_exposure(store, name, week), abs=0.01)


def test_category_summary_totals(store):
    cats = store.co_days_by_category("Contractor C", 30)
    mine = store.change_orders[store.change_orders["contractor"] == "Contractor C"]
    assert cats["count"].sum() == len(mine)
    assert cats["days_impact"].sum() == mine["days_impact"].sum()


def test_scorecard_ranks_the_scripted_contractors(store, alerts):
    card = scorecard(store, 30, alerts).set_index("contractor")
    assert card.loc["Contractor A", "rag"] == "green"
    assert card.loc["Contractor B", "rag"] == "red"
    assert card.loc["Contractor C", "rag"] == "red"
    assert card["overall"].between(0, 100).all()


def test_overall_is_weighted_sum(store, alerts):
    row = scorecard(store, 30, alerts).iloc[0]
    expected = sum(WEIGHTS[k] * row[f"{k}_score"] for k in WEIGHTS)
    assert row["overall"] == pytest.approx(expected, abs=0.2)


def test_commercial_score_falls_as_exposure_builds(store):
    early = scorecard(store, 10).set_index("contractor").loc["Contractor C", "commercial_score"]
    late = scorecard(store, 30).set_index("contractor").loc["Contractor C", "commercial_score"]
    assert late < early


def test_rag_bands():
    assert (rag(90), rag(70), rag(30)) == ("green", "amber", "red")
