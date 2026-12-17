"""Tests for src/baseline.py on small hand-checkable food balances."""

import pandas as pd
import pytest

from src import baseline as bl


def fbs_rows(rows):
    """
    Builds FBS-style rows from (item_code, element, year, value) tuples.

    Arguments:
        rows (list[tuple]): item code, FAOSTAT element, year, value

    Returns:
        pandas.DataFrame: columns item_code, element, year, value.
    """
    return pd.DataFrame(rows, columns=["item_code", "element", "year", "value"])


def groups():
    """
    A small grouping: one meat, one pulse, one aggregate.

    Returns:
        pandas.DataFrame: item_code, item, group, category, note.
    """
    return pd.DataFrame(
        {
            "item_code": [2731, 2546, 2901],
            "item": ["Bovine Meat", "Beans", "Grand Total"],
            "group": ["bovine_meat", "pulses", "aggregate"],
            "category": ["land_animal", "plant_protein", "aggregate"],
            "note": ["", "", ""],
        }
    )


def test_average_years_converts_units_and_counts_missing_years_as_zero():
    """
    Tests that 1000 t become t, per-capita values stay, and a year without a
    row counts as zero in the average.
    """
    rows = fbs_rows(
        [
            (2731, "Production", 2021, 10.0),
            (2731, "Production", 2022, 20.0),
            (2731, "Protein supply quantity (g/capita/day)", 2021, 3.0),
            (2731, "Protein supply quantity (g/capita/day)", 2022, 5.0),
            (2731, "Production", 2019, 999.0),
        ]
    )
    result = bl.average_years(rows, [2021, 2022, 2023])
    values = result.set_index("variable")["value"]
    assert values["production"] == pytest.approx(10_000)
    assert values["protein_per_capita_day"] == pytest.approx(8 / 3)
    assert set(result["unit"]) == {"t", "g/cap/d"}


def test_group_balance_drops_aggregates_and_names_items():
    """
    Tests that FAO totals are dropped and items get their group.
    """
    rows = fbs_rows([(c, "Food", 2021, 1.0) for c in [2731, 2546, 2901]])
    grouped = bl.group_balance(bl.average_years(rows, [2021]), groups())
    assert sorted(grouped["item_code"]) == [2546, 2731]
    assert grouped.set_index("item_code").loc[2546, "category"] == "plant_protein"


def test_unlisted_items_are_reported():
    """
    Tests that an FBS item missing from the grouping is found.
    """
    rows = fbs_rows([(2731, "Food", 2021, 1.0), (9999, "Food", 2021, 1.0)])
    assert bl.unlisted_items(bl.average_years(rows, [2021]), groups()) == [9999]


def test_per_capita_by_sums_one_variable():
    """
    Tests the sum of protein per category, ignoring other variables.
    """
    table = pd.DataFrame(
        {
            "category": ["a", "a", "b", "a"],
            "variable": ["protein_per_capita_day"] * 3 + ["kcal_per_capita_day"],
            "value": [1.0, 2.0, 0.5, 100.0],
        }
    )
    assert bl.per_capita_by(table, "category").to_dict() == {"a": 3.0, "b": 0.5}


def test_market_year_mean_filters_and_averages():
    """
    Tests that one PSD series is averaged over the given market years.
    """
    psd = pd.DataFrame(
        {
            "Country_Name": ["United States"] * 3 + ["Brazil"],
            "Commodity_Description": ["Corn"] * 4,
            "Attribute_Description": ["Production"] * 4,
            "Market_Year": [2021, 2022, 2020, 2021],
            "Value": [100.0, 200.0, 999.0, 5.0],
        }
    )
    mean = bl.market_year_mean(psd, "United States", "Corn", "Production", [2021, 2022])
    assert mean == pytest.approx(150)


def test_load_groups_rejects_unknown_category(tmp_path):
    """
    Tests that a typo in a category stops the run.
    """
    path = tmp_path / "fbs_groups.csv"
    path.write_text("item_code,item,group,category,note\n2731,Bovine,beef,animal,\n")
    with pytest.raises(ValueError, match="unknown categories"):
        bl.load_groups(path)


def test_repo_groups_follow_decisions():
    """
    Tests the real grouping: codes are unique, groundnuts and the seeds are in
    the substitute mix (B2, B3), coconuts and olives are not.
    """
    table = bl.load_groups()
    assert table["item_code"].is_unique
    mix = set(table.loc[table["category"] == "plant_protein", "item_code"])
    assert {2552, 2557, 2558, 2561, 2570} <= mix
    assert not {2560, 2563} & mix


def test_current_mix_adds_soy_outside_fao_and_sums_to_one():
    """
    Tests the mix shares: pulses 3 g, soybeans 0.5 g + 0.5 g extra -> 3:1.
    """
    table = pd.DataFrame(
        {
            "country": "XXX",
            "scenario": "baseline",
            "item": ["Beans", "Soya beans", "Bovine Meat"],
            "item_code": [2546, 2555, 2731],
            "group": ["pulses", "soybeans", "bovine_meat"],
            "category": ["plant_protein", "plant_protein", "land_animal"],
            "variable": "protein_per_capita_day",
            "unit": "g/cap/d",
            "value": [3.0, 0.5, 20.0],
        }
    )
    mix = bl.current_mix(table, 0.5).set_index("group")["value"]
    assert mix.to_dict() == pytest.approx({"pulses": 0.75, "soybeans": 0.25})


def test_fao_totals_are_aggregates():
    """
    Tests that every FAOSTAT food balance code 2900-2999 (FAO's totals, CPC
    codes starting with S) is marked as an aggregate, so nothing is counted
    twice.
    """
    table = bl.load_groups()
    totals = table[table["item_code"].between(2900, 2999)]
    assert set(totals["category"]) == {"aggregate"}
