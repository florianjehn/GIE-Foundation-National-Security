"""Tests for src/animals.py on hand-checkable numbers."""

import pandas as pd
import pytest

from src import animals


def links():
    """
    Two animals behind poultry meat and one behind eggs.

    Returns:
        pandas.DataFrame: in the format of config/animal_counts.csv.
    """
    return pd.DataFrame(
        {
            "fbs_code": [2734, 2734, 2744],
            "qcl_code": [1058, 1080, 1062],
            "animal": ["Chickens", "Turkeys", "Laying hens"],
            "element": ["Producing Animals/Slaughtered"] * 2 + ["Laying"],
        }
    )


def test_base_heads_average_the_base_years():
    """
    Tests the mean over two base years; a missing animal counts as 0.
    """
    heads = pd.DataFrame(
        {
            "country": ["USA", "USA", "USA", "DEU"],
            "qcl_code": [1058, 1058, 1062, 1058],
            "element": ["Producing Animals/Slaughtered"] * 2 + ["Laying"] * 1 + ["x"],
            "year": [2021, 2022, 2021, 2021],
            "value": [100.0, 300.0, 50.0, 9.0],
        }
    )
    result = animals.base_heads(heads, links(), "USA", [2021, 2022])
    assert result.tolist() == [200.0, 0.0, 25.0]


def test_animals_per_tonne_divide_heads_by_production():
    """
    Tests 400 chickens and 10 turkeys per 1 t of poultry meat, and no
    rate where production is missing.
    """
    heads = pd.Series([400.0, 10.0, 50.0])
    production = pd.Series({2734: 1.0})
    rates = animals.animals_per_tonne(links(), heads, production)
    lookup = rates.set_index("animal")["per_tonne"]
    assert lookup["Chickens"] == 400.0
    assert lookup["Turkeys"] == 10.0
    assert lookup["Laying hens"] == 0.0


def test_animals_spared_counts_falls_in_production_and_imports():
    """
    Tests that a fall of 2 t in production and 0.5 t in imports at 400
    chickens per tonne spares 800 chickens at home and 200 abroad.
    """
    rates = pd.DataFrame(
        {"fbs_code": [2734], "animal": ["Chickens"], "per_tonne": [400.0]}
    )
    changes = pd.DataFrame(
        {
            "scenario": ["s", "s", "s"],
            "item_code": [2734.0, 2734.0, None],
            "variable": ["production_change", "imports_change", "production_change"],
            "value": [-2.0, -0.5, -99.0],
        }
    )
    spared = animals.animals_spared(changes, rates).set_index("where")["value"]
    assert spared["domestic"] == pytest.approx(800.0)
    assert spared["abroad"] == pytest.approx(200.0)


def test_repo_links_name_known_food_balance_items():
    """
    Tests that every linked food balance item exists in the food grouping
    and every element is one of the head-count elements.
    """
    table = pd.read_csv(animals.ANIMAL_COUNTS)
    groups = pd.read_csv(animals.CONFIG_DIR / "fbs_groups.csv")
    assert set(table["fbs_code"]) <= set(groups.iloc[:, 0])
    assert set(table["element"]) <= set(animals.HEAD_ELEMENTS)
