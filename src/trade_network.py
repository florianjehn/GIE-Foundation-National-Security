"""
Builds bilateral food trade matrices from FAOSTAT and corrects them for
re-exports, so each flow points from the country that produced the food to the
country that consumed it.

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

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.csv as pacsv
import pycountry

from src.config import (
    DATA_PROCESSED,
    DATA_RAW,
    RESULTS,
    get_value,
    load_config,
    load_parameters,
    print_assumptions,
)

CACHE = RESULTS / "cache"
BLOCK_BYTES = 64 * 1024 * 1024
MAX_PREBALANCE_ROUNDS = 1000
PARAMETERS_USED = ["prebalance_precision", "reexport_min_flow"]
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
    column = matrix[iso3].drop(iso3, errors="ignore")
    column = column[column > 0]
    return pd.DataFrame(
        {"partner": column.index, "variable": variable, "value": column.values}
    )


def item_year_imports(exports, production, item_code, year, iso3, parameters):
    """
    Computes reported and re-export-corrected imports by partner for one item
    and year.

    Arguments:
        exports (pandas.DataFrame): output of load_exports
        production (pandas.DataFrame): output of load_production
        item_code (int): FAOSTAT item code
        year (int): the year
        iso3 (str): the importing country
        parameters (dict): model parameters from load_parameters

    Returns:
        pandas.DataFrame: partner, variable, value for this item and year.
    """
    matrix = trade_matrix(exports, item_code, year)
    supply = production_vector(production, item_code, year)
    reported = imports_by_partner(matrix, iso3, "imports_reported")
    corrected = corrected_trade(supply, matrix, parameters)
    return pd.concat(
        [reported, imports_by_partner(corrected, iso3, "imports_by_producer")]
    )


def country_imports(iso3, years, parameters):
    """
    Builds the tidy import table of one country for all tradable items.

    Arguments:
        iso3 (str): the importing country
        years (list[int]): the years to cover
        parameters (dict): model parameters from load_parameters

    Returns:
        pandas.DataFrame: tidy rows country, scenario, item, item_code, year,
            partner, variable, unit, value.
    """
    exports = load_exports().query("year in @years")
    production = load_production().query("year in @years")
    items = tradable_items(exports, production, years)
    print(f"{len(items)} items traded and produced in {years}")
    frames = []
    for item_code, item in items.itertuples(index=False):
        for year in years:
            rows = item_year_imports(
                exports, production, item_code, year, iso3, parameters
            )
            frames.append(rows.assign(item=item, item_code=item_code, year=year))
    table = pd.concat(frames, ignore_index=True)
    table = table.assign(country=iso3, scenario="baseline", unit="t")
    columns = ["country", "scenario", "item", "item_code", "year", "partner"]
    return table[[*columns, "variable", "unit", "value"]]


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
    table = country_imports(iso3, years, parameters)
    path = DATA_PROCESSED / f"trade_imports_{iso3}.csv"
    table.to_csv(path, index=False)
    print(f"Wrote {len(table)} rows to {path}")
    return path


if __name__ == "__main__":
    main(*sys.argv[1:])
