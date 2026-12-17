"""Tests for src/production.py on small hand-checkable inputs."""

import pandas as pd
import pytest

from src import production as pr

PERSONS = 1e6 / 365


def test_domestic_share():
    """
    Tests the production share of supply, zero where there is no supply.
    """
    result = pr.domestic_share(
        pd.Series({1: 75.0, 2: 0.0, 3: 0.0}), pd.Series({1: 25.0, 2: 10.0})
    )
    assert result.to_dict() == pytest.approx({1: 0.75, 2: 0.0, 3: 0.0})


def test_base_mean_counts_missing_years_as_zero():
    """
    Tests the base-year mean with one year missing.
    """
    assert pr.base_mean(pd.Series({2021: 3.0, 2022: 6.0}), [2021, 2022, 2023]) == 3


def base_items():
    """
    Two land-animal items and one pulse.

    Returns:
        pandas.DataFrame: in the format of diet.item_table.
    """
    return pd.DataFrame(
        {
            "item": ["Beef", "Pork", "Beans"],
            "group": ["bovine_meat", "pig_meat", "pulses"],
            "category": ["land_animal", "land_animal", "plant_protein"],
            "food": [100.0, 100.0, 50.0],
            "protein_per_capita_day": [20.0, 10.0, 5.0],
            "kcal_per_capita_day": [1.0, 1.0, 1.0],
        },
        index=pd.Index([1, 2, 3], name="item_code"),
    )


def test_animal_changes_split_by_supply_shares():
    """
    Tests D4: beef food -50 t with 80 % home-produced -> production -40,
    imports -10; pork unchanged.
    """
    scenario = base_items()
    scenario.loc[1, "food"] = 50.0
    result = pr.animal_changes(base_items(), scenario, balance(), False)
    assert result.loc[1].to_dict() == pytest.approx({"production": -40, "imports": -10})
    assert result.loc[2].to_dict() == pytest.approx({"production": 0, "imports": 0})


def balance():
    """
    Beef 80 t produced, 20 imported, 5 exported; pork 120, 0, 30.

    Returns:
        pandas.DataFrame: production, imports, exports by item_code.
    """
    return pd.DataFrame(
        {
            "production": [80.0, 120.0],
            "imports": [20.0, 0.0],
            "exports": [5.0, 30.0],
            "non_food": [0.0, 0.0],
        },
        index=[1, 2],
    )


def test_stopped_exports_cut_domestic_production_only():
    """
    Tests P10: with exports stopped, production falls by the exports on top of
    the diet change; imports only follow the diet.
    """
    scenario = base_items()
    scenario.loc[1, "food"] = 50.0
    result = pr.animal_changes(base_items(), scenario, balance(), True)
    assert result.loc[1].to_dict() == pytest.approx({"production": -45, "imports": -10})
    assert result.loc[2].to_dict() == pytest.approx({"production": -30, "imports": 0})


def test_non_food_uses_fall_with_food():
    """
    Tests P7: beef food halves, so its 20 t of other uses halve too: uses fall
    by 60 t, 80 % home-produced -> production -48, imports -12.
    """
    scenario = base_items()
    scenario.loc[1, "food"] = 50.0
    table = balance().assign(non_food=[20.0, 0.0])
    result = pr.animal_changes(base_items(), scenario, table, False)
    assert result.loc[1].to_dict() == pytest.approx({"production": -48, "imports": -12})


def test_production_never_falls_below_zero():
    """
    Tests the floor: pork exports 30 t plus a full fall in use would exceed
    its 120 t production; the fall stops at -120.
    """
    scenario = base_items()
    scenario.loc[2, "food"] = 0.0
    table = balance().assign(exports=[5.0, 300.0])
    result = pr.animal_changes(base_items(), scenario, table, True)
    assert result.loc[2, "production"] == pytest.approx(-120)


def test_production_id():
    """
    Tests the scenario names with and without stopped exports.
    """
    assert pr.production_id("share_050_current", False) == "share_050_current"
    assert pr.production_id("share_050_current", True) == "share_050_current_no_exports"


def test_protein_fall_weights_by_protein_density():
    """
    Tests P3: beef 0.2 t protein per t, pork 0.1; beef production 100 -> 50,
    pork 100 unchanged: fall = 50*0.2 / (100*0.2 + 100*0.1) = 1/3.
    """
    production = pd.Series({1: 100.0, 2: 100.0})
    change = pd.Series({1: -50.0, 2: 0.0})
    groups = ["bovine_meat", "pig_meat"]
    fall = pr.protein_fall(base_items(), PERSONS, production, change, groups)
    assert fall == pytest.approx(1 / 3)
    ruminant = pr.protein_fall(
        base_items(), PERSONS, production, change, pr.RUMINANT_GROUPS
    )
    assert ruminant == pytest.approx(0.5)


def test_meal_land_value_share():
    """
    Tests P1/P2: 0.8 t meal at 400 USD and 0.2 t oil at 1200 USD per t crushed
    -> meal gets 320/560 of the value; 3 t/ha -> (4/7) / 0.8 / 3 ha per t meal.
    """
    extraction = pd.Series({"meal": 0.8, "oil": 0.2})
    prices = pd.Series({"meal": 400.0, "oil": 1200.0})
    land = pr.meal_land(
        "meal", "seed", "oil", extraction, prices, pd.Series({"seed": 3.0})
    )
    assert land == pytest.approx((4 / 7) / 0.8 / 3)


def test_meal_land_without_price_splits_by_mass():
    """
    Tests the fallback: no prices -> meal share 0.8 by mass.
    """
    extraction = pd.Series({"meal": 0.8, "oil": 0.2})
    land = pr.meal_land(
        "meal",
        "seed",
        "oil",
        extraction,
        pd.Series(dtype=float),
        pd.Series({"seed": 2.0}),
    )
    assert land == pytest.approx(0.8 / 0.8 / 2)


def test_classify_feed():
    """
    Tests P1: maize is a crop, soy cake a meal of soybeans, bran a leftover,
    and a cake whose parent has no yield (cottonseed) a leftover.
    """
    tree = pd.DataFrame(
        {
            "item_code": [238, 237, 17, 332, 331],
            "item": [
                "Cake of soya beans",
                "Soya bean oil",
                "Bran of wheat",
                "Cake of cottonseed",
                "Cottonseed oil",
            ],
            "parent_code": [236, 236, 15, 329, 329],
        }
    )
    cpc = pd.Series({236: "0141", 15: "0111", 329: "0143", 56: "0112"})
    crop_yields = pd.Series({56: 11.0, 236: 3.4, 15: 3.0})
    classes = pr.classify_feed(pd.Index([56, 238, 17, 332]), tree, cpc, crop_yields)
    assert classes["kind"].to_dict() == {
        56: "crop",
        238: "meal",
        17: "leftover",
        332: "leftover",
    }
    assert classes.loc[238, "parent"] == 236 and classes.loc[238, "oil"] == 237


def test_unit_values():
    """
    Tests world unit values: 2 (1000 USD) for 10 t -> 200 USD per t.
    """
    values = pd.DataFrame(
        {"item_code": [1, 1], "year": [2021, 2019], "value": [2.0, 9.0]}
    )
    tonnes = pd.DataFrame({"item_code": [1], "year": [2021], "value": [10.0]})
    assert pr.unit_values(values, tonnes, [2021]).to_dict() == {1: 200.0}


def test_item_yields_pool_crops():
    """
    Tests an item's yield as total production over total area of its crops.
    """
    crops = pd.DataFrame({"fbs_code": [9, 9], "crop_code": [1, 2]})
    result = pr.item_yields(
        pd.Series({1: 2.0, 2: 1.0}),
        crops,
        pd.Series({1: 20.0, 2: 10.0}),
        pd.Series({1: 10.0, 2: 10.0}),
    )
    assert result.to_dict() == {9: 1.5}


def test_scenario_land():
    """
    Tests the land arithmetic: feed 100 t, half home-grown, falls 50 % -> 25 t
    less domestic production, at 0.5 ha/t frees 12.5 ha; 10 t substitute at
    2 t/ha needs 5 ha; hay and grassland scale with the ruminant fall.
    """
    result = pr.scenario_land(
        {"feed_fall": 0.5, "substitutes": pd.Series({3: 10.0})},
        pd.Series({7: 100.0}),
        pd.Series({7: 0.5}),
        pd.Series({7: 0.5}),
        0.25,
        {"hay": 40.0, "pasture": 400.0, "yields": pd.Series({3: 2.0})},
    )
    assert result["feed_change"][7] == pytest.approx(-25)
    assert result["freed"][7] == pytest.approx(12.5)
    assert result["needed"][3] == pytest.approx(5)
    assert (result["hay"], result["grassland"]) == (10.0, 100.0)
