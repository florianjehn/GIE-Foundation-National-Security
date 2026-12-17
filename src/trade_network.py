"""
Builds bilateral food trade matrices from FAOSTAT and corrects them for
re-exports, so each flow points from the country that produced the food to the
country that consumed it. Processed products are then traced one step further,
to the countries where their crops were grown (farm origin), through the
commodity tree in config/commodity_tree.csv.

Portions adapted from pytradeshifts (https://github.com/allfed/pytradeshifts,
ALLFED), licensed under the Apache License 2.0
(http://www.apache.org/licenses/LICENSE-2.0). Each adapted function names its
origin. Changes: rewritten as pure functions without the PyTradeShifts class,
ISO3 codes instead of country names, streaming reads for the FAOSTAT bulk files,
and current numpy/pandas.

The re-export correction follows Croft, S. A., West, C. D., & Green, J. M. H.
(2018). Capturing the heterogeneity of sub-national production in global trade
flows. Journal of Cleaner Production, 203, 1106-1118.
https://doi.org/10.1016/j.jclepro.2018.08.267

Usage:
    uv run python src/trade_network.py
"""

import sys
import zipfile
from functools import reduce

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.csv as pacsv
import pycountry
from matplotlib import pyplot as plt

from src.commodity_tree import load_tree, parents_of, with_ancestors
from src.config import (
    CONFIG_DIR,
    DATA_PROCESSED,
    DATA_RAW,
    FIGURES,
    RESULTS,
    get_value,
    load_config,
    load_parameters,
    print_assumptions,
)
from src.plot_style import CONTEXT_GREY, TEAL, save_figure, use_style

CACHE = RESULTS / "cache"
BLOCK_BYTES = 64 * 1024 * 1024
MAX_PREBALANCE_ROUNDS = 1000
PARAMETERS_USED = ["prebalance_precision", "reexport_min_flow"]
UNTRACED = "untraced"
TRADE_COLUMNS = {
    "Reporter Country Code (M49)": "exporter_m49",
    "Partner Country Code (M49)": "importer_m49",
    "Item Code": "item_code",
    "Item": "item",
    "Year": "year",
    "Value": "value",
}
PRODUCTION_COLUMNS = {
    "Area Code (M49)": "m49",
    "Item Code": "item_code",
    "Item": "item",
    "Year": "year",
    "Value": "value",
}


def read_faostat_bulk(zip_path, columns, element, unit="t"):
    """
    Streams one FAOSTAT long-format bulk file and keeps one element in one unit.
    Adapted from pytradeshifts preprocessing.read_faostat_bulk.

    Arguments:
        zip_path (pathlib.Path): the FAOSTAT "(Normalized)" zip file
        columns (dict[str, str]): source column to new column name
        element (str): the element to keep, e.g. "Export quantity"
        unit (str): the unit to keep

    Returns:
        pandas.DataFrame: the kept rows with renamed columns.
    """
    member = zip_path.name.replace(".zip", ".csv")
    text_columns = [c for c in columns if "M49" in c or c == "Item"]
    convert = pacsv.ConvertOptions(
        include_columns=[*columns, "Element", "Unit"],
        column_types={
            **{c: pa.string() for c in [*text_columns, "Element", "Unit"]},
            "Item Code": pa.int64(),
            "Year": pa.int64(),
            "Value": pa.float64(),
        },
    )
    batches = []
    with zipfile.ZipFile(zip_path) as archive, archive.open(member) as f:
        reader = pacsv.open_csv(
            f,
            read_options=pacsv.ReadOptions(block_size=BLOCK_BYTES),
            convert_options=convert,
        )
        for batch in reader:
            keep = pc.and_(
                pc.equal(batch["Element"], element), pc.equal(batch["Unit"], unit)
            )
            batches.append(batch.filter(keep).select(list(columns)))
    table = pa.Table.from_batches(batches).rename_columns(list(columns.values()))
    return table.to_pandas()


def m49_to_iso3(codes):
    """
    Maps FAOSTAT M49 codes (e.g. "'840") to ISO3 codes. Regions, aggregates
    such as FAO's "China" (159) and dissolved states get no ISO3 code.

    Arguments:
        codes (pandas.Series): M49 codes as strings, with or without the
            leading apostrophe FAOSTAT adds

    Returns:
        pandas.Series: ISO3 codes, NaN where the code is not a current country.
    """
    lookup = {}
    for code in codes.unique():
        country = pycountry.countries.get(numeric=code.lstrip("'"))
        lookup[code] = country.alpha_3 if country else np.nan
    return codes.map(lookup)


def to_iso3(frame, m49_columns):
    """
    Replaces M49 columns with ISO3 columns and drops rows that are not between
    current countries.

    Arguments:
        frame (pandas.DataFrame): data with M49 code columns
        m49_columns (dict[str, str]): M49 column to new ISO3 column name

    Returns:
        pandas.DataFrame: the data with ISO3 columns, non-country rows dropped.
    """
    frame = frame.copy()
    for m49, iso3 in m49_columns.items():
        frame[iso3] = m49_to_iso3(frame[m49])
    frame = frame.dropna(subset=list(m49_columns.values()))
    return frame.drop(columns=list(m49_columns))


def merge_countries(frame, columns, merges):
    """
    Merges areas into the country they belong to (e.g. Hong Kong into China),
    summing their values. Flows between merged areas become domestic and are
    dropped.

    Arguments:
        frame (pandas.DataFrame): data with ISO3 columns and a value column
        columns (list[str]): the ISO3 columns, e.g. ["exporter", "importer"]
        merges (dict[str, str]): ISO3 code to the ISO3 code it merges into

    Returns:
        pandas.DataFrame: the merged data.
    """
    frame = frame.assign(**{c: frame[c].replace(merges) for c in columns})
    if len(columns) == 2:
        frame = frame[frame[columns[0]] != frame[columns[1]]]
    keys = [c for c in frame.columns if c != "value"]
    return frame.groupby(keys, as_index=False, sort=False)["value"].sum()


def load_cached(name, build):
    """
    Returns a cached table, building and saving it on first use.

    Arguments:
        name (str): cache file name without extension
        build (callable): function without arguments that builds the table

    Returns:
        pandas.DataFrame: the table.
    """
    path = CACHE / f"{name}.parquet"
    if path.exists():
        return pd.read_parquet(path)
    print(f"Building cache {path.name} (first run only)")
    table = build()
    CACHE.mkdir(parents=True, exist_ok=True)
    table.to_parquet(path, index=False)
    return table


def load_exports():
    """
    Loads FAOSTAT bilateral export quantities (t) between current countries.

    Returns:
        pandas.DataFrame: columns exporter, importer, item_code, item, year,
            value.
    """
    path = DATA_RAW / load_config("sources")["fao_tm"]["file"]

    def build():
        frame = read_faostat_bulk(path, TRADE_COLUMNS, "Export quantity")
        columns = {"exporter_m49": "exporter", "importer_m49": "importer"}
        return to_iso3(frame, columns)

    return load_cached("faostat_tm_exports", build)


def load_production():
    """
    Loads FAOSTAT production quantities (t) of current countries.

    Returns:
        pandas.DataFrame: columns country, item_code, item, year, value.
    """
    path = DATA_RAW / load_config("sources")["fao_qcl"]["file"]

    def build():
        frame = read_faostat_bulk(path, PRODUCTION_COLUMNS, "Production")
        return to_iso3(frame, {"m49": "country"})

    return load_cached("faostat_qcl_production", build)


def load_scl_production():
    """
    Loads production (t) from FAOSTAT's supply utilization accounts, which
    also cover processed products such as flour, cake and juice.

    Returns:
        pandas.DataFrame: columns country, item_code, item, year, value.
    """
    path = DATA_RAW / load_config("sources")["fao_scl"]["file"]

    def build():
        frame = read_faostat_bulk(path, PRODUCTION_COLUMNS, "Production")
        return to_iso3(frame, {"m49": "country"})

    return load_cached("faostat_scl_production", build)


def combine_production(qcl, scl):
    """
    Takes production from QCL for the items it covers and from the supply
    utilization accounts for all other items.

    Arguments:
        qcl (pandas.DataFrame): output of load_production
        scl (pandas.DataFrame): output of load_scl_production

    Returns:
        pandas.DataFrame: production of every item with data.
    """
    extra = scl[~scl["item_code"].isin(set(qcl["item_code"]))]
    return pd.concat([qcl, extra], ignore_index=True)


def trade_matrix(exports, item_code, year):
    """
    Pivots exports of one item and year into an exporter x importer matrix.
    Adapted from pytradeshifts preprocessing._prep_trade_matrix.

    Arguments:
        exports (pandas.DataFrame): output of load_exports
        item_code (int): FAOSTAT item code
        year (int): the year

    Returns:
        pandas.DataFrame: tonnes, exporters as rows, importers as columns.
    """
    rows = exports[(exports["item_code"] == item_code) & (exports["year"] == year)]
    return rows.pivot_table(
        index="exporter", columns="importer", values="value", aggfunc="sum"
    )


def production_vector(production, item_code, year):
    """
    Selects production of one item and year by country.
    Adapted from pytradeshifts preprocessing._prep_production_vector.

    Arguments:
        production (pandas.DataFrame): output of load_production
        item_code (int): FAOSTAT item code
        year (int): the year

    Returns:
        pandas.Series: tonnes by ISO3 code.
    """
    rows = production[
        (production["item_code"] == item_code) & (production["year"] == year)
    ]
    return rows.groupby("country")["value"].sum()


def unify_indices(production, matrix):
    """
    Gives production and trade the same sorted countries, filling gaps with 0.
    Adapted from pytradeshifts preprocessing._unify_indices.

    Arguments:
        production (pandas.Series): tonnes by country
        matrix (pandas.DataFrame): exporter x importer tonnes

    Returns:
        tuple[pandas.Series, pandas.DataFrame]: aligned production and matrix.
    """
    index = matrix.index.union(matrix.columns).union(production.index).sort_values()
    matrix = matrix.reindex(index=index, columns=index).fillna(0.0)
    return production.reindex(index).fillna(0.0), matrix


def remove_net_zero_countries(production, matrix):
    """
    Drops countries without production, exports or imports.
    Adapted from pytradeshifts model.PyTradeShifts.remove_net_zero_countries.

    Arguments:
        production (pandas.Series): tonnes by country
        matrix (pandas.DataFrame): exporter x importer tonnes, same countries

    Returns:
        tuple[pandas.Series, pandas.DataFrame]: the remaining countries.
    """
    active = ~(matrix.sum(axis=1).eq(0) & matrix.sum(axis=0).eq(0) & production.eq(0))
    return production[active], matrix.loc[active, active]


def prebalance(production, matrix, precision):
    """
    Scales down the exports of countries that export more than they produce
    and import, until no country does.
    Adapted from pytradeshifts model.PyTradeShifts.prebalance (Croft et al. 2018).

    Arguments:
        production (pandas.Series): tonnes by country
        matrix (pandas.DataFrame): exporter x importer tonnes, same countries
        precision (float): tolerated excess of exports (t)

    Returns:
        pandas.DataFrame: the balanced matrix.
    """
    values = matrix.to_numpy(dtype=float)
    supply = production.to_numpy(dtype=float)
    for _ in range(MAX_PREBALANCE_ROUNDS):
        exports = values.sum(axis=1)
        excess = supply + values.sum(axis=0) - exports
        if not (excess <= -precision).any():
            return pd.DataFrame(values, index=matrix.index, columns=matrix.columns)
        with np.errstate(divide="ignore", invalid="ignore"):
            factor = (supply + values.sum(axis=0)) / exports
        values = np.where(excess < 0, factor, 1.0)[:, None] * values
    raise RuntimeError("prebalance did not converge")


def reachable_from_producers(production, matrix):
    """
    Finds the countries that can receive any produced food: producers and
    every country linked to one through a chain of trade flows.

    Arguments:
        production (pandas.Series): tonnes by country
        matrix (pandas.DataFrame): exporter x importer tonnes, same countries

    Returns:
        pandas.Series: True for reachable countries.
    """
    links = matrix.to_numpy() > 0
    reached = production.to_numpy() > 0
    while True:
        grown = reached | links[reached].any(axis=0)
        if (grown == reached).all():
            return pd.Series(reached, index=production.index)
        reached = grown


def drop_unsupplied_flows(production, matrix):
    """
    Zeroes trade among countries that no producer can reach. Such flows have
    no origin to trace, and loops of them make the re-export correction
    singular. After prebalancing they are tiny (below the balancing precision).

    Arguments:
        production (pandas.Series): tonnes by country
        matrix (pandas.DataFrame): exporter x importer tonnes, same countries

    Returns:
        pandas.DataFrame: the matrix without unsupplied flows.
    """
    reached = reachable_from_producers(production, matrix)
    return matrix.mul(reached, axis=0)


def correct_reexports(production, matrix, min_flow):
    """
    Reattributes trade from transit countries to the producing countries.
    Adapted from pytradeshifts model.PyTradeShifts.correct_reexports, a port
    of the R code of Croft et al. (2018). Expects a prebalanced matrix without
    net-zero countries.

    Arguments:
        production (pandas.Series): tonnes by country
        matrix (pandas.DataFrame): exporter x importer tonnes, same countries
        min_flow (float): flows below this (t) are set to 0, as in Croft et al.

    Returns:
        pandas.DataFrame: producer x consumer tonnes. The diagonal holds each
            country's consumption of its own production.
    """
    inflows = matrix.to_numpy(dtype=float).T
    supply = production.to_numpy(dtype=float)
    available = supply + inflows.sum(axis=1)
    inverse_available = np.diag(1.0 / available)
    shares = inflows @ inverse_available
    origin = np.linalg.inv(np.identity(len(shares)) - shares) @ np.diag(supply)
    consumed_share = np.diag(inverse_available @ (available - inflows.sum(axis=0)))
    corrected = (consumed_share @ origin).T
    corrected[~np.isfinite(corrected)] = 0.0
    corrected[corrected < min_flow] = 0.0
    return pd.DataFrame(corrected, index=matrix.index, columns=matrix.columns)


def processor_mix(supplies, processors):
    """
    Gives, for each processing country, the farm origins of the parent crop
    available there, as shares. Several parents (e.g. cane and beet for sugar)
    are pooled by tonnes. Countries without any parent supply get the share 1
    for UNTRACED.

    Arguments:
        supplies (list[pandas.DataFrame]): farm origin x consumer tonnes of
            each parent item
        processors (pandas.Index): the processing countries

    Returns:
        pandas.DataFrame: farm origin x processor shares; columns sum to 1.
    """
    empty = pd.DataFrame(0.0, index=[UNTRACED], columns=processors)
    supply = reduce(lambda a, b: a.add(b, fill_value=0.0), supplies, empty)
    supply = supply.reindex(columns=processors, fill_value=0.0).fillna(0.0)
    totals = supply.sum(axis=0)
    mix = supply.div(totals.where(totals > 0), axis=1).fillna(0.0)
    mix.loc[UNTRACED, totals <= 0] = 1.0
    return mix


def farm_origin(item, corrected, parents, memo):
    """
    Traces where one item's supply was grown, for every consuming country.
    Primary items keep their producers; processed items take the farm origins
    of their parents in each processing country (recursively, e.g. beer from
    malt from barley).

    Arguments:
        item (int): FAOSTAT item code
        corrected (dict[int, pandas.DataFrame]): item to re-export-corrected
            producer x consumer tonnes
        parents (dict[int, list[int]]): item code to parent codes
        memo (dict[int, pandas.DataFrame]): results already computed

    Returns:
        pandas.DataFrame: farm origin x consumer tonnes.
    """
    if item not in memo:
        matrix = corrected.get(item, pd.DataFrame(dtype=float))
        if item in parents:
            supplies = [farm_origin(p, corrected, parents, memo) for p in parents[item]]
            matrix = processor_mix(supplies, matrix.index) @ matrix
        memo[item] = matrix
    return memo[item]


def farm_origin_imports(item, corrected, parents, memo, iso3):
    """
    Traces one country's imports of an item to where the crop was grown. Only
    imported product is traced: the country's own processing of imported crops
    is already counted as imports of those crops.

    Arguments:
        item (int): FAOSTAT item code
        corrected (dict[int, pandas.DataFrame]): item to re-export-corrected
            producer x consumer tonnes
        parents (dict[int, list[int]]): item code to parent codes
        memo (dict[int, pandas.DataFrame]): farm_origin results already computed
        iso3 (str): the importing country

    Returns:
        pandas.Series: tonnes by farm origin; may include iso3 (own crops
            processed abroad) and UNTRACED.
    """
    matrix = corrected.get(item)
    if matrix is None or iso3 not in matrix.columns:
        return pd.Series(dtype=float)
    inflow = matrix[iso3].drop(iso3, errors="ignore")
    if item not in parents:
        return inflow
    supplies = [farm_origin(p, corrected, parents, memo) for p in parents[item]]
    return processor_mix(supplies, inflow.index) @ inflow


def scale_exports(matrix, factors):
    """
    Multiplies the exports of some countries by a factor, e.g. 0 when a
    country stops exporting. Adapted from the core of pytradeshifts
    model.PyTradeShifts.apply_scenario.

    Arguments:
        matrix (pandas.DataFrame): exporter x importer tonnes
        factors (dict[str, float]): ISO3 code to factor; others stay at 1

    Returns:
        pandas.DataFrame: the scaled matrix.
    """
    scale = pd.Series(1.0, index=matrix.index)
    scale.update(pd.Series(factors, dtype=float).reindex(matrix.index).dropna())
    return matrix.mul(scale, axis=0)


def corrected_trade(production, matrix, parameters):
    """
    Runs the full correction for one item and year: align, drop inactive
    countries, prebalance, drop flows no producer can reach, drop inactive
    countries again, correct re-exports.

    Arguments:
        production (pandas.Series): tonnes by country
        matrix (pandas.DataFrame): exporter x importer tonnes
        parameters (dict): model parameters from load_parameters

    Returns:
        pandas.DataFrame: producer x consumer tonnes, diagonal = domestic use.
    """
    production, matrix = unify_indices(production, matrix)
    production, matrix = remove_net_zero_countries(production, matrix)
    precision = get_value(parameters, "prebalance_precision")
    matrix = prebalance(production, matrix, precision)
    matrix = drop_unsupplied_flows(production, matrix)
    production, matrix = remove_net_zero_countries(production, matrix)
    return correct_reexports(
        production, matrix, get_value(parameters, "reexport_min_flow")
    )


def tradable_items(exports, production, years):
    """
    Lists items that are both traded and produced in every given year; only
    these can be corrected, because the method needs production.

    Arguments:
        exports (pandas.DataFrame): output of load_exports
        production (pandas.DataFrame): output of load_production
        years (list[int]): the years to cover

    Returns:
        pandas.DataFrame: item_code and item, sorted by item.
    """
    traded = exports[exports["year"].isin(years)].groupby("item_code")["year"]
    produced = production[production["year"].isin(years)].groupby("item_code")["year"]
    complete = set(traded.nunique()[lambda n: n == len(years)].index)
    complete &= set(produced.nunique()[lambda n: n == len(years)].index)
    names = production[["item_code", "item"]].drop_duplicates("item_code")
    return names[names["item_code"].isin(complete)].sort_values("item")


def partner_rows(values, variable):
    """
    Turns tonnes by partner into tidy rows, keeping non-zero values.

    Arguments:
        values (pandas.Series): tonnes by partner
        variable (str): label for the variable column

    Returns:
        pandas.DataFrame: columns partner, variable, value.
    """
    values = values[values > 0]
    return pd.DataFrame(
        {"partner": values.index, "variable": variable, "value": values.values}
    )


def imports_by_partner(matrix, iso3, variable):
    """
    Extracts one country's imports by partner from a trade matrix, excluding
    its own production.

    Arguments:
        matrix (pandas.DataFrame): exporter/producer x importer/consumer tonnes
        iso3 (str): the importing country
        variable (str): label for the variable column

    Returns:
        pandas.DataFrame: columns partner, variable, value (non-zero only).
    """
    if iso3 not in matrix.columns:
        return pd.DataFrame(columns=["partner", "variable", "value"])
    return partner_rows(matrix[iso3].drop(iso3, errors="ignore"), variable)


def corrected_matrices(exports, production, items, year, parameters):
    """
    Runs the re-export correction for several items in one year.

    Arguments:
        exports (dict[tuple[int, int], pandas.DataFrame]): (item, year) to
            export rows
        production (dict[tuple[int, int], pandas.DataFrame]): (item, year) to
            production rows
        items (iterable[int]): item codes with production in this year
        year (int): the year
        parameters (dict): model parameters from load_parameters

    Returns:
        dict[int, pandas.DataFrame]: item to producer x consumer tonnes.
    """
    empty = pd.DataFrame(columns=["exporter", "importer", "item_code", "year", "value"])
    corrected = {}
    for item in items:
        matrix = trade_matrix(exports.get((item, year), empty), item, year)
        supply = production_vector(production[(item, year)], item, year)
        corrected[item] = corrected_trade(supply, matrix, parameters)
    return corrected


def year_imports(exports, production, items, parents, year, iso3, parameters):
    """
    Computes reported, re-export-corrected and farm-origin imports by partner
    for every item in one year.

    Arguments:
        exports (dict[tuple[int, int], pandas.DataFrame]): (item, year) to
            export rows
        production (dict[tuple[int, int], pandas.DataFrame]): (item, year) to
            production rows
        items (list[int]): the imported items to report
        parents (dict[int, list[int]]): item code to parent codes
        year (int): the year
        iso3 (str): the importing country
        parameters (dict): model parameters from load_parameters

    Returns:
        pandas.DataFrame: item_code, partner, variable, value for this year.
    """
    needed = [i for i in with_ancestors(items, parents) if (i, year) in production]
    corrected = corrected_matrices(exports, production, needed, year, parameters)
    memo, frames = {}, []
    for item in items:
        reported = exports[(item, year)]
        reported = reported[reported["importer"] == iso3]
        origin = farm_origin_imports(item, corrected, parents, memo, iso3)
        rows = pd.concat(
            [
                partner_rows(
                    reported.groupby("exporter")["value"].sum(), "imports_reported"
                ),
                imports_by_partner(corrected[item], iso3, "imports_by_producer"),
                partner_rows(origin, "imports_by_farm_origin"),
            ]
        )
        frames.append(rows.assign(item_code=item))
    return pd.concat(frames, ignore_index=True)


def production_items():
    """
    Lists every item with FAOSTAT production data in any year (QCL or SCL),
    the items the commodity tree may refer to.

    Returns:
        set[int]: item codes.
    """
    return set(load_production()["item_code"]) | set(load_scl_production()["item_code"])


def dropped_items(config_dir=CONFIG_DIR):
    """
    Lists the trade items left out: totals of other items and items that are
    not eaten (config/trade_items.yaml).

    Arguments:
        config_dir (pathlib.Path): the config folder

    Returns:
        set[int]: FAOSTAT item codes.
    """
    items = load_config("trade_items", config_dir)
    return set(items["aggregates"]) | set(items["non_food"])


def load_inputs(years):
    """
    Loads exports and production for the given years, with areas merged into
    the countries they belong to (config/country_merges.yaml) and aggregate
    and non-food trade items dropped (config/trade_items.yaml).

    Arguments:
        years (list[int]): the years to keep

    Returns:
        tuple[pandas.DataFrame, pandas.DataFrame]: exports and production.
    """
    merges = load_config("country_merges")
    exports = load_exports().query("year in @years")
    exports = exports[~exports["item_code"].isin(dropped_items())]
    exports = merge_countries(exports, ["exporter", "importer"], merges)
    production = combine_production(load_production(), load_scl_production())
    production = production.query("year in @years")
    return exports, merge_countries(production, ["country"], merges)


def country_imports(iso3, exports, production, years, parameters):
    """
    Builds the tidy import table of one country for all items that are traded
    and produced. Traded items without any production data are left out
    (context/model_assumptions.md T13).

    Arguments:
        iso3 (str): the importing country
        exports (pandas.DataFrame): export rows, from load_inputs
        production (pandas.DataFrame): production rows, from load_inputs
        years (list[int]): the years to cover
        parameters (dict): model parameters from load_parameters

    Returns:
        pandas.DataFrame: tidy rows country, scenario, item, item_code, year,
            partner, variable, unit, value.
    """
    parents = parents_of(load_tree(production_items()))
    items = tradable_items(exports, production, years)
    print(f"{len(items)} items traded and produced in {years}")
    by_exports = dict(tuple(exports.groupby(["item_code", "year"])))
    by_production = dict(tuple(production.groupby(["item_code", "year"])))
    codes = list(items["item_code"])
    frames = [
        year_imports(
            by_exports, by_production, codes, parents, year, iso3, parameters
        ).assign(year=year)
        for year in years
    ]
    table = pd.concat(frames, ignore_index=True).merge(items, on="item_code")
    table["value"] = table["value"].astype(float)
    table = table.assign(country=iso3, scenario="baseline", unit="t")
    columns = ["country", "scenario", "item", "item_code", "year", "partner"]
    return table[[*columns, "variable", "unit", "value"]]


def per_year(table, years):
    """
    Averages tidy import rows over the years, by variable and partner.

    Arguments:
        table (pandas.DataFrame): output of country_imports
        years (list[int]): the years in the table

    Returns:
        pandas.DataFrame: partners as rows, variables as columns (t/yr).
    """
    sums = table.pivot_table(
        index="partner", columns="variable", values="value", aggfunc="sum"
    )
    return sums.fillna(0.0) / len(years)


def left_out_imports(exports, items, iso3):
    """
    Totals the reported imports of items that are left out because no
    country reports production for them.

    Arguments:
        exports (pandas.DataFrame): export rows for the base years
        items (pandas.DataFrame): the items kept, from tradable_items
        iso3 (str): the importing country

    Returns:
        pandas.Series: tonnes by item name over all years, largest first.
    """
    rows = exports[(exports["importer"] == iso3)]
    rows = rows[~rows["item_code"].isin(set(items["item_code"]))]
    return rows.groupby("item")["value"].sum().sort_values(ascending=False)


def print_summary(table, left_out, judgments, years):
    """
    Prints the sanity summary: totals, untraced and own-origin tonnage,
    partners before and after tracing to the farm, left-out items and the
    main-ingredient judgments to check.

    Arguments:
        table (pandas.DataFrame): output of country_imports
        left_out (pandas.Series): output of left_out_imports
        judgments (pandas.DataFrame): commodity tree rows with link
            main_ingredient
        years (list[int]): the base years

    Returns:
        None
    """
    iso3, mt = table["country"].iat[0], 1e6 * len(years)
    partners = per_year(table, years) / 1e6
    print("\nImports, Mt/yr:", partners.sum().round(2).to_dict())
    origin = partners["imports_by_farm_origin"]
    print(f"  farm origin untraced: {origin.get(UNTRACED, 0):.2f} Mt/yr")
    print(
        f"  farm origin {iso3} (own crops processed abroad): {origin.get(iso3, 0):.2f}"
    )
    top = partners.sort_values("imports_by_producer", ascending=False).head(10)
    print("\nTop partners, Mt/yr (by producer -> by farm origin):")
    print(top[["imports_by_producer", "imports_by_farm_origin"]].round(2).to_string())
    print(f"\nLeft out, no production data: {left_out.sum() / mt:.2f} Mt/yr; largest:")
    print((left_out.head(8) / mt).round(3).to_string())
    by_item = table[table["variable"] == "imports_by_producer"].groupby("item_code")
    tonnes = by_item["value"].sum() / mt
    judged = judgments.assign(
        mt_per_year=judgments["item_code"].map(tonnes).fillna(0.0),
        item=judgments["item"].str[:45],
        parent=judgments["parent"].str[:30],
    )
    print("\nMain-ingredient judgments (T10) to check, Mt/yr:")
    columns = ["item", "parent", "mt_per_year"]
    judged = judged.sort_values("mt_per_year", ascending=False)[columns]
    print(judged.round(3).to_string(index=False))


def country_name(code):
    """
    Gives a short readable name for an ISO3 code, or the code itself if it is
    not a country (e.g. "untraced").

    Arguments:
        code (str): ISO3 code or label

    Returns:
        str: the name, e.g. "Mexico".
    """
    country = pycountry.countries.get(alpha_3=code)
    return getattr(country, "common_name", None) or getattr(country, "name", code)


def plot_farm_origin_shift(table, years):
    """
    Draws the check figure: imports by partner before and after tracing
    processed products to the farm, for the partners that change most.

    Arguments:
        table (pandas.DataFrame): output of country_imports
        years (list[int]): the base years

    Returns:
        list[pathlib.Path]: the PNG and SVG written to results/figures/checks/.
    """
    iso3 = table["country"].iat[0]
    partners = per_year(table, years) / 1e6
    shift = partners["imports_by_farm_origin"] - partners["imports_by_producer"]
    order = shift.abs().sort_values(ascending=False).head(12).index[::-1]
    use_style()
    fig, ax = plt.subplots(figsize=(7, 5))
    y = np.arange(len(order))
    ax.barh(
        y + 0.2,
        partners.loc[order, "imports_by_producer"],
        0.4,
        color=CONTEXT_GREY,
        label="by producing or processing country",
    )
    ax.barh(
        y - 0.2,
        partners.loc[order, "imports_by_farm_origin"],
        0.4,
        color=TEAL,
        label="by farm origin",
    )
    ax.set_yticks(y, [country_name(code) for code in order])
    ax.set_xlabel("Imports consumed in the country (Mt per year)")
    ax.legend(frameon=False, loc="lower right")
    ax.set_title(
        f"Traced to the farm, {country_name(shift.idxmin())} supplies "
        f"{-shift.min():.1f} Mt less of {country_name(iso3)} food imports",
        loc="left",
    )
    return save_figure(fig, f"trade_farm_origin_{iso3}", FIGURES / "checks")


def main(iso3="USA"):
    """
    Writes the re-export-corrected imports by partner for one country.

    Arguments:
        iso3 (str): the importing country

    Returns:
        pathlib.Path: the CSV written to data/processed/.
    """
    parameters = load_parameters()
    print_assumptions(parameters, PARAMETERS_USED)
    years = load_config("countries")[iso3]["base_years"]
    if not years:
        raise ValueError(f"Set base_years for {iso3} in config/countries.yaml")
    exports, production = load_inputs(years)
    table = country_imports(iso3, exports, production, years, parameters)
    path = DATA_PROCESSED / f"trade_imports_{iso3}.csv"
    table.to_csv(path, index=False)
    print(f"Wrote {len(table)} rows to {path}")
    items = tradable_items(exports, production, years)
    tree = load_tree(production_items())
    judgments = tree[tree["link"] == "main_ingredient"]
    print_summary(table, left_out_imports(exports, items, iso3), judgments, years)
    print("Figure:", plot_farm_origin_shift(table, years)[0])
    return path


if __name__ == "__main__":
    main(*sys.argv[1:])
