"""Tests for src/diet.py on a small hand-checkable food balance."""

import pandas as pd
import pytest

from src import diet

# 1 g per person and day equals 1 t per year for this population.
PERSONS = 1e6 / 365


def items():
    """
    A tiny food balance: meat, fish, two pulses and nuts.

    Returns:
        pandas.DataFrame: in the format of diet.item_table.
    """
    return pd.DataFrame(
        {
            "item": ["Meat", "Fish", "Beans", "Peas", "Nuts"],
            "group": ["meat", "fish", "pulses", "pulses", "tree_nuts"],
            "category": ["land_animal", "aquatic"] + ["plant_protein"] * 3,
            "food": [1000.0, 200.0, 100.0, 50.0, 400.0],
            "protein_per_capita_day": [10.0, 2.0, 1.0, 1.0, 2.0],
            "kcal_per_capita_day": [100.0, 10.0, 30.0, 20.0, 80.0],
        },
        index=pd.Index([1, 2, 3, 4, 5], name="item_code"),
    )


SHARES = pd.Series({"pulses": 0.5, "tree_nuts": 0.5})


def density():
    """
    Protein per tonne of the substitute items, all from their own ratio.

    Returns:
        pandas.Series: t protein per t food.
    """
    return diet.protein_density(items(), PERSONS, 0.5, {})


def test_protein_tonnes_unit_conversion():
    """
    Tests g/cap/d to t/yr: 1 g for 1e6/365 people is 1 t per year.
    """
    assert diet.protein_tonnes(1.0, PERSONS) == pytest.approx(1.0)


def test_protein_density_falls_back_below_threshold():
    """
    Tests that items below the threshold use the group's protein content, and
    items of groups without one keep their own ratio.
    """
    result = diet.protein_density(items(), PERSONS, 1.5, {"pulses": 25.0})
    assert result.to_dict() == pytest.approx({3: 0.25, 4: 0.25, 5: 0.005})


def test_half_replaced_hand_check():
    """
    Tests share 0.5 without fish: 5 g removed from meat; pulses get 2.5 g split
    1:1 over beans and peas, nuts get 2.5 g; food follows each item's ratio.
    """
    result = diet.scenario_items(items(), 0.5, False, SHARES, density(), PERSONS)
    assert result.loc[1, "food"] == pytest.approx(500)
    assert result.loc[2, "food"] == pytest.approx(200)
    assert result["food"].loc[[3, 4, 5]].tolist() == pytest.approx(
        [100 + 125, 50 + 62.5, 400 + 500]
    )
    assert result.loc[5, "kcal_per_capita_day"] == pytest.approx(80 * 900 / 400)
    assert result["protein_per_capita_day"].sum() == pytest.approx(16)


def test_fish_is_replaced_when_included():
    """
    Tests that with include_aquatic all 12 g of animal protein move to plants.
    """
    result = diet.scenario_items(items(), 1.0, True, SHARES, density(), PERSONS)
    animal = result["category"].isin(["land_animal", "aquatic"])
    assert result.loc[animal, "protein_per_capita_day"].sum() == pytest.approx(0)
    assert result.loc[5, "protein_per_capita_day"] == pytest.approx(2 + 6)


def test_zero_share_is_baseline():
    """
    Tests that share 0 changes nothing.
    """
    result = diet.scenario_items(items(), 0.0, True, SHARES, density(), PERSONS)
    pd.testing.assert_frame_equal(result, items())


def test_guideline_shares_from_grams():
    """
    Tests grams to protein shares: 100 g at 20 % and 50 g at 40 % are equal.
    """
    mixes = pd.DataFrame(
        {"mix": ["x", "x"], "group": ["pulses", "soybeans"], "g_per_day": [100, 50]}
    )
    shares = diet.guideline_shares(mixes, "x", {"pulses": 20, "soybeans": 40})
    assert shares.to_dict() == pytest.approx({"pulses": 0.5, "soybeans": 0.5})


def test_group_without_current_supply_is_an_error():
    """
    Tests that a mix group nobody eats yet stops the run instead of silently
    dropping its protein.
    """
    table = items()
    table.loc[[3, 4], "protein_per_capita_day"] = 0.0
    with pytest.raises(ValueError, match="pulses"):
        diet.within_group_weights(table)


def test_scenario_id():
    """
    Tests the sweep scenario names.
    """
    assert diet.scenario_id(0.05, "current", True) == "share_005_current"
    assert (
        diet.scenario_id(1.0, "eat_lancet", False) == "share_100_eat_lancet_land_only"
    )
