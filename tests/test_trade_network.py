"""Tests for src/trade_network.py on small hand-checkable trade networks."""

import zipfile

import numpy as np
import pandas as pd
import pytest

from src import trade_network as tn

PARAMETERS = {
    "prebalance_precision": {"value": 0.001},
    "reexport_min_flow": {"value": 0.001},
}


def matrix(flows, countries):
    """
    Builds an exporter x importer matrix from a flow dictionary.

    Arguments:
        flows (dict[tuple[str, str], float]): (exporter, importer) to tonnes
        countries (list[str]): all countries, in order

    Returns:
        pandas.DataFrame: the square matrix, zeros where no flow is given.
    """
    frame = pd.DataFrame(0.0, index=countries, columns=countries)
    for (exporter, importer), value in flows.items():
        frame.loc[exporter, importer] = value
    return frame


def chain():
    """
    A produces 100 and sells 40 to B, which passes 30 on to C.

    Returns:
        tuple[pandas.Series, pandas.DataFrame]: production and trade.
    """
    production = pd.Series({"A": 100.0, "B": 0.0, "C": 0.0})
    return production, matrix({("A", "B"): 40, ("B", "C"): 30}, ["A", "B", "C"])


def test_correct_reexports_traces_chain_to_producer():
    """
    Tests that C's imports are attributed to A, the producer, not B.
    """
    production, trade = chain()
    corrected = tn.correct_reexports(production, trade, 0.001)
    assert corrected.loc["A", "C"] == pytest.approx(30)
    assert corrected.loc["B", "C"] == pytest.approx(0)
    assert corrected.loc["A", "B"] == pytest.approx(10)
    assert corrected.loc["A", "A"] == pytest.approx(60)


def test_correct_reexports_conserves_production_on_random_network():
    """
    Tests that, after prebalancing, each producer's output is fully consumed
    somewhere: row sums of the corrected matrix equal production.
    """
    rng = np.random.default_rng(1)
    countries = [f"C{i}" for i in range(12)]
    production = pd.Series(rng.uniform(0, 100, 12), index=countries)
    flows = rng.uniform(0, 30, (12, 12))
    np.fill_diagonal(flows, 0)
    trade = pd.DataFrame(flows, index=countries, columns=countries)
    balanced = tn.prebalance(production, trade, 1e-9)
    corrected = tn.correct_reexports(production, balanced, 0.0)
    assert np.allclose(corrected.sum(axis=1), production)


def test_prebalance_caps_exports_at_supply():
    """
    Tests that a country exporting more than it has is scaled down.
    """
    production = pd.Series({"A": 10.0, "B": 0.0})
    trade = matrix({("A", "B"): 50}, ["A", "B"])
    balanced = tn.prebalance(production, trade, 1e-9)
    assert balanced.loc["A", "B"] == pytest.approx(10)


def test_prebalance_leaves_balanced_matrix_unchanged():
    """
    Tests that a feasible matrix passes through untouched.
    """
    production, trade = chain()
    pd.testing.assert_frame_equal(tn.prebalance(production, trade, 1e-9), trade)


def test_remove_net_zero_countries_drops_inactive_only():
    """
    Tests that only countries without production, exports and imports go.
    """
    production = pd.Series({"A": 5.0, "B": 0.0, "Z": 0.0})
    trade = matrix({("A", "B"): 1}, ["A", "B", "Z"])
    kept_production, kept_trade = tn.remove_net_zero_countries(production, trade)
    assert list(kept_production.index) == ["A", "B"]
    assert list(kept_trade.index) == list(kept_trade.columns) == ["A", "B"]


def test_unify_indices_adds_producers_without_trade():
    """
    Tests that production-only countries get zero rows and columns.
    """
    production = pd.Series({"B": 3.0, "D": 7.0})
    trade = pd.DataFrame({"B": [2.0]}, index=["A"])
    aligned_production, aligned_trade = tn.unify_indices(production, trade)
    assert list(aligned_trade.index) == ["A", "B", "D"]
    assert aligned_production.tolist() == [0.0, 3.0, 7.0]
    assert aligned_trade.to_numpy().sum() == 2.0


def test_corrected_trade_handles_exporter_without_supply():
    """
    Tests that a pure re-exporter with no supply is zeroed and dropped instead
    of breaking the matrix inversion.
    """
    production = pd.Series({"A": 50.0})
    trade = matrix({("A", "B"): 20, ("X", "B"): 5}, ["A", "B", "X"])
    corrected = tn.corrected_trade(production, trade, PARAMETERS)
    assert "X" not in corrected.index
    assert corrected.loc["A", "B"] == pytest.approx(20)


def test_scale_exports_stops_one_exporter():
    """
    Tests that a factor of 0 removes one country's exports only.
    """
    production, trade = chain()
    scaled = tn.scale_exports(trade, {"B": 0.0, "NOT_THERE": 0.5})
    assert scaled.loc["B", "C"] == 0
    assert scaled.loc["A", "B"] == 40


def test_m49_to_iso3_maps_countries_and_drops_aggregates():
    """
    Tests M49 codes with FAOSTAT's apostrophe, an aggregate and a region.
    """
    codes = pd.Series(["'840", "'156", "'159", "'002", "076"])
    result = tn.m49_to_iso3(codes)
    assert result.iloc[[0, 1, 4]].tolist() == ["USA", "CHN", "BRA"]
    assert result.iloc[[2, 3]].isna().all()


def test_read_faostat_bulk_filters_element_and_unit(tmp_path):
    """
    Tests streaming a small FAOSTAT-style zip and keeping one element in tonnes.
    """
    csv = (
        "Area Code (M49),Item Code,Item,Element,Year,Unit,Value\n"
        "'840,236,Soya beans,Production,2022,t,100\n"
        "'840,236,Soya beans,Area harvested,2022,ha,50\n"
        "'076,236,Soya beans,Production,2022,t,120.5\n"
        "'076,236,Soya beans,Production,2022,1000 t,1\n"
    )
    path = tmp_path / "Demo_E_All_Data_(Normalized).zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("Demo_E_All_Data_(Normalized).csv", csv)
    frame = tn.read_faostat_bulk(path, tn.PRODUCTION_COLUMNS, "Production")
    assert frame["m49"].tolist() == ["'840", "'076"]
    assert frame["value"].tolist() == [100.0, 120.5]
    assert list(frame.columns) == ["m49", "item_code", "item", "year", "value"]


def test_tradable_items_needs_trade_and_production_every_year():
    """
    Tests that items missing trade or production in any year are left out.
    """
    exports = pd.DataFrame(
        {"item_code": [1, 1, 2, 3, 3], "year": [2021, 2022, 2021, 2021, 2022]}
    )
    production = pd.DataFrame(
        {
            "item_code": [1, 1, 2, 2, 3],
            "item": ["One", "One", "Two", "Two", "Three"],
            "year": [2021, 2022, 2021, 2022, 2021],
        }
    )
    items = tn.tradable_items(exports, production, [2021, 2022])
    assert items["item_code"].tolist() == [1]


def test_imports_by_partner_excludes_own_and_zero():
    """
    Tests that the importer's own production and zero flows are left out.
    """
    corrected = matrix({("A", "C"): 30, ("C", "C"): 5, ("B", "C"): 0}, ["A", "B", "C"])
    imports = tn.imports_by_partner(corrected, "C", "imports_by_producer")
    assert imports["partner"].tolist() == ["A"]
    assert imports["value"].tolist() == [30]
    assert tn.imports_by_partner(corrected, "USA", "x").empty


def test_corrected_trade_survives_rounding_residue_in_transit_loop():
    """
    Tests the case found in FAOSTAT data (Bambara beans 2022): countries
    without production pass ~1e-9 t around in a loop after prebalancing, which
    made the matrix singular.
    """
    production = pd.Series({"A": 100.0})
    flows = {("A", "C"): 50, ("FRA", "BEL"): 1e-9, ("BEL", "FRA"): 1e-9}
    trade = matrix(flows, ["A", "BEL", "C", "FRA"])
    corrected = tn.corrected_trade(production, trade, PARAMETERS)
    assert list(corrected.index) == ["A", "C"]
    assert corrected.loc["A", "C"] == pytest.approx(50)
    assert corrected.to_numpy().sum() == pytest.approx(100)


def test_corrected_trade_survives_loop_within_tolerance():
    """
    Tests the second FAOSTAT case (Bambara beans 2022): two non-producers
    trade back and forth with an imbalance below the balancing precision.
    """
    production = pd.Series({"A": 100.0})
    flows = {("A", "C"): 50, ("CZE", "SVK"): 0.0161, ("SVK", "CZE"): 0.0153}
    trade = matrix(flows, ["A", "C", "CZE", "SVK"])
    corrected = tn.corrected_trade(production, trade, PARAMETERS)
    assert list(corrected.index) == ["A", "C"]
    assert corrected.to_numpy().sum() == pytest.approx(100)


def test_reachable_from_producers_follows_chains_only_downstream():
    """
    Tests that reach spreads along export links from producers, not upstream.
    """
    production = pd.Series({"A": 1.0, "B": 0.0, "C": 0.0, "D": 0.0})
    trade = matrix({("A", "B"): 1, ("B", "C"): 1, ("D", "A"): 1}, list("ABCD"))
    reached = tn.reachable_from_producers(production, trade)
    assert reached.to_dict() == {"A": True, "B": True, "C": True, "D": False}


def test_drop_unsupplied_flows_keeps_supplied_ones():
    """
    Tests that only exports of unreachable countries are zeroed.
    """
    production = pd.Series({"A": 10.0, "X": 0.0, "Y": 0.0})
    trade = matrix({("A", "X"): 5, ("X", "Y"): 1, ("Y", "X"): 1}, ["A", "X", "Y"])
    cleaned = tn.drop_unsupplied_flows(production, trade)
    pd.testing.assert_frame_equal(cleaned, trade)
    trade.loc["A", "X"] = 0
    cleaned = tn.drop_unsupplied_flows(production, trade)
    assert cleaned.to_numpy().sum() == 0


def crushing_world():
    """
    Turkey-style crushing: Brazil grows 100 t soybeans and ships 95 t to
    Turkey, which grows 5 t itself. Turkey makes 80 t soy cake and ships 40 t
    to Germany.

    Returns:
        tuple[dict, dict]: corrected matrices by item (1 = beans, 2 = cake)
            and parents (cake made from beans).
    """
    countries = ["BRA", "DEU", "TUR"]
    beans = tn.corrected_trade(
        pd.Series({"BRA": 100.0, "DEU": 0.0, "TUR": 5.0}),
        matrix({("BRA", "TUR"): 95}, countries),
        PARAMETERS,
    )
    cake = tn.corrected_trade(
        pd.Series({"BRA": 0.0, "DEU": 0.0, "TUR": 80.0}),
        matrix({("TUR", "DEU"): 40}, countries),
        PARAMETERS,
    )
    return {1: beans, 2: cake}, {2: [1]}


def test_farm_origin_traces_processed_imports_to_crop_growers():
    """
    Tests that German imports of Turkish soy cake are credited 95 % to Brazil
    and 5 % to Turkey, the origins of Turkey's soybeans.
    """
    corrected, parents = crushing_world()
    origin = tn.farm_origin_imports(2, corrected, parents, {}, "DEU")
    assert origin["BRA"] == pytest.approx(38)
    assert origin["TUR"] == pytest.approx(2)
    assert origin.sum() == pytest.approx(corrected[2].loc["TUR", "DEU"])


def test_farm_origin_follows_chain_beer_malt_barley():
    """
    Tests a two-step chain: A grows barley and ships half to B, which also
    grows as much itself; B malts and ships malt to C; C brews and ships beer
    to D. D's beer is credited half to A and half to B.
    """
    countries = list("ABCD")
    barley = tn.corrected_trade(
        pd.Series({"A": 100.0, "B": 50.0, "C": 0.0, "D": 0.0}),
        matrix({("A", "B"): 50}, countries),
        PARAMETERS,
    )
    malt = tn.corrected_trade(
        pd.Series({"A": 0.0, "B": 80.0, "C": 0.0, "D": 0.0}),
        matrix({("B", "C"): 80}, countries),
        PARAMETERS,
    )
    beer = tn.corrected_trade(
        pd.Series({"A": 0.0, "B": 0.0, "C": 500.0, "D": 0.0}),
        matrix({("C", "D"): 200}, countries),
        PARAMETERS,
    )
    corrected = {44: barley, 49: malt, 51: beer}
    parents = {49: [44], 51: [49]}
    origin = tn.farm_origin_imports(51, corrected, parents, {}, "D")
    assert origin[["A", "B"]].tolist() == pytest.approx([100, 100])
    assert origin.drop(["A", "B"]).sum() == pytest.approx(0)


def test_farm_origin_marks_processors_without_parent_supply_untraced():
    """
    Tests that product from a processor with no parent crop counts as
    untraced, and that the untraced share passes on down the chain: P (no
    crop) and Q (own crop) each ship 10 t of product to R, which turns it
    into a second product and ships 8 t to S.
    """
    countries = ["P", "Q", "R", "S"]
    crop = pd.DataFrame(0.0, index=countries, columns=countries)
    crop.loc["Q", "Q"] = 30.0
    product = tn.corrected_trade(
        pd.Series({"P": 10.0, "Q": 10.0}),
        matrix({("P", "R"): 10, ("Q", "R"): 10}, countries),
        PARAMETERS,
    )
    second = tn.corrected_trade(
        pd.Series({"R": 8.0}), matrix({("R", "S"): 8}, countries), PARAMETERS
    )
    corrected, parents = {1: crop, 2: product, 3: second}, {2: [1], 3: [2]}
    direct = tn.farm_origin_imports(2, corrected, parents, {}, "R")
    assert direct[direct > 0].to_dict() == pytest.approx({"Q": 10, tn.UNTRACED: 10})
    chained = tn.farm_origin_imports(3, corrected, parents, {}, "S")
    assert chained[chained > 0].to_dict() == pytest.approx({"Q": 4, tn.UNTRACED: 4})


def test_processor_mix_pools_alternative_parents_by_tonnes():
    """
    Tests that cane (30 t, all domestic) and beet (10 t, all from F) available
    in X give X's sugar 75 % X and 25 % F.
    """
    cane = pd.DataFrame({"X": [30.0]}, index=["X"])
    beet = pd.DataFrame({"X": [10.0]}, index=["F"])
    mix = tn.processor_mix([cane, beet], pd.Index(["X", "Y"]))
    assert mix.loc["X", "X"] == pytest.approx(0.75)
    assert mix.loc["F", "X"] == pytest.approx(0.25)
    assert mix.loc[tn.UNTRACED, "Y"] == 1.0
    assert mix.sum().tolist() == pytest.approx([1.0, 1.0])


def test_farm_origin_imports_skips_own_processing():
    """
    Tests that cake crushed in Germany from Brazilian beans and eaten in
    Germany is not an import of cake (the beans are already counted).
    """
    corrected, parents = crushing_world()
    corrected[2].loc["DEU", "DEU"] = 25.0
    origin = tn.farm_origin_imports(2, corrected, parents, {}, "DEU")
    assert origin.sum() == pytest.approx(40)


def test_merge_countries_sums_areas_and_drops_internal_flows():
    """
    Tests that Hong Kong merges into China: its exports add to China's and
    trade between Hong Kong and China disappears.
    """
    exports = pd.DataFrame(
        {
            "exporter": ["CHN", "HKG", "HKG", "USA"],
            "importer": ["HKG", "USA", "JPN", "HKG"],
            "item_code": [1, 1, 1, 1],
            "value": [5.0, 2.0, 3.0, 4.0],
        }
    )
    merged = tn.merge_countries(exports, ["exporter", "importer"], {"HKG": "CHN"})
    flows = merged.set_index(["exporter", "importer"])["value"].to_dict()
    assert flows == {("CHN", "USA"): 2.0, ("CHN", "JPN"): 3.0, ("USA", "CHN"): 4.0}
    production = pd.DataFrame({"country": ["CHN", "HKG"], "value": [7.0, 1.0]})
    summed = tn.merge_countries(production, ["country"], {"HKG": "CHN"})
    assert summed["value"].tolist() == [8.0]


def test_combine_production_prefers_qcl():
    """
    Tests that SCL rows are used only for items QCL lacks.
    """
    qcl = pd.DataFrame({"item_code": [1], "value": [10.0]})
    scl = pd.DataFrame({"item_code": [1, 2], "value": [99.0, 5.0]})
    combined = tn.combine_production(qcl, scl)
    assert combined.set_index("item_code")["value"].to_dict() == {1: 10.0, 2: 5.0}


def test_dropped_items_cover_aggregates_and_non_food():
    """
    Tests that rice in milled equivalent, tobacco and rubber are dropped and
    food items are not.
    """
    dropped = tn.dropped_items()
    assert {30, 826, 836} <= dropped
    assert not {15, 236, 2546} & dropped
