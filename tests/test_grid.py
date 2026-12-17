import pandas as pd

from src.grid import group_totals, rounded


def test_rounded_keeps_four_significant_digits():
    """
    Tests that values are rounded to four significant digits.
    """
    assert rounded(123456.0) == 123500.0
    assert rounded(0.00123456) == 0.001235
    assert rounded(0.0) == 0.0


def test_group_totals_sum_items_by_group():
    """
    Tests that diet items are summed per group for one scenario only.
    """
    rows = []
    for scenario, factor in [("a", 1), ("b", 10)]:
        for item, group, protein in [("x", "pulses", 1.0), ("y", "pulses", 2.0)]:
            for variable, value in [
                ("protein_per_capita_day", protein),
                ("kcal_per_capita_day", 10 * protein),
                ("food", 100 * protein),
            ]:
                rows.append(
                    {
                        "scenario": scenario,
                        "item": item,
                        "group": group,
                        "category": "plant_protein",
                        "variable": variable,
                        "value": factor * value,
                    }
                )
    result = group_totals(pd.DataFrame(rows), "a")
    assert result == [
        {
            "group": "pulses",
            "category": "plant_protein",
            "protein": 3.0,
            "kcal": 30.0,
            "food_t": 300.0,
        }
    ]
