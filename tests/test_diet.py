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
NO_CAPS = pd.Series(dtype=float)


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
    result = diet.scenario_items(
        items(), 0.5, False, SHARES, density(), PERSONS, NO_CAPS
    )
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
    result = diet.scenario_items(
        items(), 1.0, True, SHARES, density(), PERSONS, NO_CAPS
    )
    animal = result["category"].isin(["land_animal", "aquatic"])
    assert result.loc[animal, "protein_per_capita_day"].sum() == pytest.approx(0)
    assert result.loc[5, "protein_per_capita_day"] == pytest.approx(2 + 6)


def test_zero_share_is_baseline():
    """
    Tests that share 0 changes nothing.
    """
    result = diet.scenario_items(
        items(), 0.0, True, SHARES, density(), PERSONS, NO_CAPS
    )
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


def test_share_key_keeps_lever_shares_below_one_percent():
    """
    Tests whole percents as three digits and small shares with four decimals,
    and that key_percent reads both back.
    """
    assert diet.share_key(0.07) == "007"
    assert diet.share_key(0.29) == "029"
    assert diet.share_key(0.000246) == "0p0246"
    assert diet.scenario_id(0.000246, "current", True) == "share_0p0246_current"
    assert diet.key_percent("007") == 7.0
    assert diet.key_percent("0p0246") == 0.0246


def test_animal_protein_per_year_counts_fish_only_when_replaced():
    """
    Tests 10 g meat and 5 g fish per person and day for 1000 people.
    """
    baseline = pd.DataFrame(
        {
            "variable": ["protein_per_capita_day"] * 3 + ["population"],
            "category": ["land_animal", "aquatic", "plant_protein", None],
            "value": [10.0, 5.0, 7.0, 1000.0],
        }
    )
    assert diet.animal_protein_per_year(baseline, True) == 15 * 1000 * 365
    assert diet.animal_protein_per_year(baseline, False) == 10 * 1000 * 365


def test_allocate_moves_protein_above_cap_to_other_groups():
    """
    Tests 10 g split 0.5/0.3/0.2 with nuts capped at 2 g: nuts would get 3 g,
    the 1 g above the cap goes to pulses and soy 5:2.
    """
    shares = pd.Series({"tree_nuts": 0.3, "pulses": 0.5, "soybeans": 0.2})
    result = diet.allocate(10.0, shares, pd.Series({"tree_nuts": 2.0}))
    assert result.to_dict() == pytest.approx(
        {"tree_nuts": 2.0, "pulses": 5 + 5 / 7, "soybeans": 2 + 2 / 7}
    )


def test_allocate_cascades_when_a_second_group_hits_its_cap():
    """
    Tests that protein moved to a second capped group spills on again.
    """
    shares = pd.Series({"a": 0.5, "b": 0.25, "c": 0.25})
    result = diet.allocate(8.0, shares, pd.Series({"a": 1.0, "b": 2.5}))
    assert result.to_dict() == pytest.approx({"a": 1.0, "b": 2.5, "c": 4.5})


def test_allocate_fails_when_every_group_is_capped():
    """
    Tests that the run stops instead of losing protein.
    """
    with pytest.raises(ValueError, match="cap"):
        diet.allocate(5.0, pd.Series({"a": 1.0}), pd.Series({"a": 1.0}))


def test_capped_scenario_keeps_nuts_at_cap_and_protein_constant():
    """
    Tests the hand case with nut food allowed to grow by 100 t (0.5 g protein
    at 0.005 t/t): nuts get 0.5 g, pulses the other 4.5 g.
    """
    caps = diet.protein_caps(
        items(), density(), PERSONS, pd.Series({"tree_nuts": 100.0})
    )
    result = diet.scenario_items(items(), 0.5, False, SHARES, density(), PERSONS, caps)
    assert result.loc[5, "food"] == pytest.approx(500)
    assert result.loc[[3, 4], "protein_per_capita_day"].sum() == pytest.approx(2 + 4.5)
    assert result["protein_per_capita_day"].sum() == pytest.approx(16)


def test_extra_food_cap_is_room_to_peak_at_base_yield():
    """
    Tests (peak 150 ha - base 100 ha) x 3 t/ha = 150 t, and no room at peak.
    """
    area = pd.Series({2020: 150.0, 2021: 100.0, 2022: 100.0})
    production = pd.Series({2021: 300.0, 2022: 300.0})
    assert diet.extra_food_cap(area, production, 150.0, [2021, 2022]) == 150
    assert diet.extra_food_cap(area, production, 90.0, [2021, 2022]) == 0


def test_peak_area_uses_earlier_record_when_larger():
    """
    Tests that a sourced pre-1961 record beats FAOSTAT's series only if larger.
    """
    series = pd.Series({1990: 5.0, 2000: 7.0})
    parameters = {"historic_peak_area_groundnuts_XXX": {"value": 9.0}}
    assert diet.peak_area(series, "XXX", "groundnuts", parameters) == 9.0
    assert diet.peak_area(series, "YYY", "groundnuts", parameters) == 7.0
