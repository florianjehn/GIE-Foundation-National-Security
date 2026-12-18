import json

import pandas as pd
from shapely.geometry import MultiPolygon, Polygon

from src.grid import (
    country_list,
    group_totals,
    map_frame,
    named_records,
    ring_path,
    rounded,
    shape_iso3,
    svg_path,
)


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


def test_map_frame_scales_width_and_keeps_aspect():
    """
    Tests that a 2:1 extent becomes a 1000 x 500 SVG frame.
    """
    frame = map_frame((-20.0, -10.0, 20.0, 10.0), width=1000)
    assert frame["scale"] == 25.0
    assert (frame["x0"], frame["y0"]) == (-20.0, 10.0)
    assert (frame["width"], frame["height"]) == (1000, 500.0)


def test_ring_path_flips_y_and_starts_at_left_top():
    """
    Tests that the top-left corner maps to 0,0 and y grows downward.
    """
    frame = map_frame((0.0, 0.0, 10.0, 10.0), width=100)
    assert ring_path([(0, 10), (10, 10), (10, 0)], frame) == "M0,0L100,0L100,100Z"


def test_svg_path_writes_every_ring_of_a_multipolygon():
    """
    Tests that both polygons and the hole are written, one M per ring.
    """
    frame = map_frame((0.0, 0.0, 10.0, 10.0), width=10)
    outer = [(0, 0), (4, 0), (4, 4), (0, 4)]
    hole = [(1, 1), (2, 1), (2, 2)]
    island = [(6, 6), (8, 6), (8, 8)]
    shape = MultiPolygon([Polygon(outer, [hole]), Polygon(island)])
    path = svg_path(shape, frame)
    assert path.count("M") == 3 and path.count("Z") == 3
    assert path.startswith("M0,10L4,10")


def test_shape_iso3_falls_back_to_admin_code():
    """
    Tests that Natural Earth's -99 ISO codes fall back to the admin code.
    """
    assert shape_iso3(pd.Series({"ISO_A3_EH": "FRA", "ADM0_A3": "FRA"})) == "FRA"
    assert shape_iso3(pd.Series({"ISO_A3_EH": "-99", "ADM0_A3": "KOS"})) == "KOS"


def test_named_records_keep_share_scenarios_with_run_ids():
    """
    Tests that share presets get percent and the production run id, and
    guideline diet rows wait for step 6.
    """
    named = pd.DataFrame(
        [
            ["half", "Half", "share", 0.5, False, "current", True, "D", "S"],
            ["eat", "EAT", "guideline_diet", None, True, "current", False, "D", "S"],
        ],
        columns=[
            "id",
            "name",
            "type",
            "share",
            "include_aquatic",
            "mix",
            "stop_livestock_exports",
            "description",
            "source",
        ],
    )
    records = named_records(named)
    assert [r["id"] for r in records] == ["half"]
    assert records[0]["share"] == 50
    assert records[0]["scenario"] == "share_050_current_land_only_no_exports"


def test_country_list_reads_every_index(tmp_path):
    """
    Tests that the country list counts named scenarios per country folder.
    """
    for iso3, named in [("DEU", [{"id": "a"}]), ("USA", [])]:
        (tmp_path / iso3).mkdir()
        index = {"country": iso3, "country_name": iso3.lower(), "named": named}
        (tmp_path / iso3 / "index.json").write_text(json.dumps(index))
    assert country_list(tmp_path) == [
        {"iso3": "DEU", "name": "deu", "named": 1},
        {"iso3": "USA", "name": "usa", "named": 0},
    ]
