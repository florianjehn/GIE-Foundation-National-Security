"""Tests for src/inputs.py on hand-checkable numbers."""

import pandas as pd
import pyarrow as pa
import pytest

from src import inputs


def test_hs6_matches_takes_headings_and_full_codes():
    """
    Tests that 4-digit codes match their whole heading and 6-digit codes
    only themselves.
    """
    hs6 = pa.array([310210, 310599, 292241, 292242], pa.int64())
    keep = inputs.hs6_matches(hs6, ["3102", "292241"]).to_pylist()
    assert keep == [True, False, True, False]


def test_tidy_baci_maps_groups_countries_and_units():
    """
    Tests the 6-digit group before the heading group, ISO3 mapping and
    thousand USD to USD.
    """
    frame = pd.DataFrame(
        {
            "t": [2021, 2021],
            "i": [156, 842],
            "j": [842, 156],
            "k": [292241, 310210],
            "v": [2.0, 1.5],
            "q": [1.0, 3.0],
        }
    )
    iso3_of = pd.Series({156: "CHN", 842: "USA"})
    groups = {"292241": "feed_additives", "3102": "nitrogen"}
    out = inputs.tidy_baci(frame, iso3_of, groups)
    assert out["group"].tolist() == ["feed_additives", "nitrogen"]
    assert out["exporter"].tolist() == ["CHN", "USA"]
    assert out["value"].tolist() == [2000.0, 1500.0]


def test_partner_imports_average_over_base_years():
    """
    Tests that a partner missing in one of two years still averages over
    both years, and other importers and years are ignored.
    """
    baci = pd.DataFrame(
        {
            "year": [2021, 2022, 2022, 2022, 2020],
            "exporter": ["CHN", "CHN", "KOR", "CHN", "CHN"],
            "importer": ["USA", "USA", "USA", "DEU", "USA"],
            "hs6": [292241] * 5,
            "group": ["feed_additives"] * 5,
            "tonnes": [10.0, 30.0, 4.0, 99.0, 99.0],
            "value": [1.0, 3.0, 2.0, 9.0, 9.0],
        }
    )
    out = inputs.partner_imports(baci, "USA", [2021, 2022], "feed_additives")
    tonnes = out.set_index("partner")["tonnes"]
    assert tonnes["CHN"] == 20.0
    assert tonnes["KOR"] == 2.0


def test_scenario_changes_scale_product_totals():
    """
    Tests that a 25 % fall cuts 40 t of imports from two partners by 10 t.
    """
    imports = pd.DataFrame(
        {
            "hs6": [292241, 292241],
            "partner": ["CHN", "KOR"],
            "tonnes": [30.0, 10.0],
            "value": [3.0, 1.0],
        }
    )
    out = inputs.scenario_changes(imports, pd.Series({"s": 0.25}))
    assert out["tonnes"].tolist() == [pytest.approx(-10.0)]
    assert out["value"].tolist() == [pytest.approx(-1.0)]
    assert out["partner"].tolist() == [inputs.ALL_PARTNERS]
