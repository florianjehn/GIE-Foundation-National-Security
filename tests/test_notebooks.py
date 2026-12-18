from types import SimpleNamespace

import pandas as pd

from src import notebooks


def test_notebook_name_is_camel_case_with_spaces():
    """
    Tests that names become title-cased file names without odd characters.
    """
    assert notebooks.notebook_name("USA", "half replaced") == "USA Half Replaced.ipynb"
    assert notebooks.notebook_name("DEU", "EAT-Lancet / 2025") == (
        "DEU EAT-Lancet 2025.ipynb"
    )


def test_run_ids_follow_the_module_ids():
    """
    Tests the diet and production ids of a run.
    """
    assert notebooks.run_ids(50, "current", True, False) == (
        "share_050_current",
        "share_050_current",
    )
    assert notebooks.run_ids(5, "eat_lancet", False, True) == (
        "share_005_eat_lancet_land_only",
        "share_005_eat_lancet_land_only_no_exports",
    )


def test_scenario_parameters_show_today_and_the_scenario():
    """
    Tests that a named scenario compares its share with today.
    """
    row = SimpleNamespace(
        share=0.3,
        name="Thirty",
        description="Test",
        mix="current",
        stop_livestock_exports=True,
        include_aquatic=False,
    )
    parameters = notebooks.scenario_parameters("USA", row)
    assert parameters["shares"] == [0, 30]
    assert parameters["highlight"] == 30
    assert parameters["exports"] == [True]


def test_group_order_puts_animal_first_then_substitutes_then_rest():
    """
    Tests the food group order of the diet table.
    """
    rows = [
        ("rest", "rest", 30.0),
        ("pulses", "plant_protein", 2.0),
        ("soybeans", "plant_protein", 3.0),
        ("dairy", "land_animal", 20.0),
        ("aquatic", "aquatic", 5.0),
        ("poultry_meat", "land_animal", 25.0),
    ]
    diets = pd.DataFrame(
        [
            {
                "scenario": "share_000_current",
                "group": g,
                "category": c,
                "variable": "protein_per_capita_day",
                "value": v,
            }
            for g, c, v in rows
        ]
    )
    assert notebooks.group_order(diets) == [
        "Poultry",
        "Dairy",
        "Fish and seafood",
        "Soybeans",
        "Pulses",
        "Other plant foods",
    ]


def test_frame_labels_columns_by_mix_exports_and_share():
    """
    Tests the two-level column names of a comparison table.
    """
    keys = [("current", True, 0), ("current", True, 50)]
    data = {k: pd.Series({"a": 1.0}) for k in keys}
    table = notebooks.frame(data, keys)
    assert list(table.columns) == [
        ("Current mix, exports stopped", "0 %"),
        ("Current mix, exports stopped", "50 %"),
    ]
    assert notebooks.frame(data, keys, show_exports=False).columns[0][0] == (
        "Current mix"
    )


def test_item_table_filters_category_and_small_items():
    """
    Tests that item tables keep one category, drop tiny changes and sort by
    size, in thousands.
    """
    production = pd.DataFrame(
        [
            ("share_050_current", "Beans", 1, "production_change", 5000.0),
            ("share_050_current", "Peas", 2, "production_change", 9000.0),
            ("share_050_current", "Lentils", 3, "production_change", 100.0),
            ("share_050_current", "Milk", 4, "production_change", -9e6),
            ("share_050_current", "total", None, "production_change", 1.0),
        ],
        columns=["scenario", "item", "item_code", "variable", "value"],
    )
    diets = pd.DataFrame(
        {
            "item_code": [1, 2, 3, 4],
            "category": ["plant_protein"] * 3 + ["land_animal"],
        }
    )
    results = {"production": production, "diets": diets}
    table = notebooks.item_table(
        results, "production_change", [50], ["current"], [False], True, "plant_protein"
    )
    assert list(table.index) == ["Peas", "Beans"]
    assert table.iloc[:, 0].tolist() == [9.0, 5.0]


def test_significant_keeps_small_values_and_drops_negative_zero():
    """
    Tests three significant digits for small and large values.
    """
    table = pd.DataFrame({"a": [0.0012345, 123456.0, -0.0]})
    assert notebooks.significant(table)["a"].tolist() == [0.00123, 123000.0, 0.0]


def test_area_range_switches_to_hectares_for_small_areas():
    """
    Tests Mha for large ranges and hectares below 0.1 Mha.
    """
    assert notebooks.area_range([19.61, 25.6]) == "19.6–25.6 Mha"
    assert notebooks.area_range([0.00322]) == "3,220 ha"


def test_additive_table_scales_each_supplier():
    """
    Tests that a 25 % fall leaves 30 of 40 t from China and that suppliers
    sort by size within an additive.
    """
    inputs = pd.DataFrame(
        {
            "scenario": ["baseline"] * 3,
            "item": ["Lysine and its esters"] * 2 + ["Methionine"],
            "partner": ["KOR", "CHN", "MYS"],
            "unit": ["t"] * 3,
            "value": [4.0, 40.0, 8.0],
        }
    )
    _, scenario = notebooks.run_ids(5, "current", True, False)
    totals = pd.DataFrame({"monogastric_fall_fraction": [0.25]}, index=[scenario])
    results = {"inputs": inputs, "totals": totals}
    table = notebooks.additive_table(results, [5], ["current"], [False], True)
    values = table.iloc[:, 0]
    assert values.index.tolist() == [
        ("Lysine", "China"),
        ("Lysine", "South Korea"),
        ("Methionine", "Malaysia"),
    ]
    assert values.tolist() == [30.0, 3.0, 6.0]
