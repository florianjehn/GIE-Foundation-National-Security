"""
Builds the baseline food balance of one country from FAOSTAT Food Balances:
per item, how much is produced, imported, exported, eaten, fed to animals and
processed, and how much protein and energy each person gets from it. Items
are grouped by config/fbs_groups.csv into land-animal products, aquatic
products, the protein-rich plant foods of the substitute mix, and the rest.

Usage:
    uv run python src/baseline.py [ISO3]
"""

import sys
import zipfile
from functools import partial

import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.csv as pacsv
from matplotlib import pyplot as plt

from src.config import (
    CONFIG_DIR,
    DATA_PROCESSED,
    DATA_RAW,
    FIGURES,
    get_value,
    load_config,
    load_parameters,
    print_assumptions,
)
from src.plot_style import CONTEXT_GREY, PALE_TEAL, TEAL, save_figure, use_style
from src.trade_network import (
    BLOCK_BYTES,
    PRODUCTION_COLUMNS,
    country_name,
    load_cached,
    read_faostat_bulk,
    to_iso3,
)

GROUPS_PATH = CONFIG_DIR / "fbs_groups.csv"
CROPS_PATH = CONFIG_DIR / "fbs_crops.csv"
CATEGORIES = {"land_animal", "aquatic", "plant_protein", "rest", "aggregate"}
CATEGORIES |= {"population"}
GRAND_TOTAL = 2901
SOY_GROUP = "soybeans"
EXTRA_SOY = "soy_food_protein_outside_fao_{iso3}"
FBS_COLUMNS = {
    "Area Code (M49)": "m49",
    "Item Code": "item_code",
    "Item": "item",
    "Element": "element",
    "Year": "year",
    "Unit": "unit",
    "Value": "value",
}
# FAOSTAT element -> (variable, unit, factor to that unit)
ELEMENTS = {
    "Production": ("production", "t", 1000.0),
    "Import quantity": ("imports", "t", 1000.0),
    "Export quantity": ("exports", "t", 1000.0),
    "Stock Variation": ("stock_variation", "t", 1000.0),
    "Domestic supply quantity": ("domestic_supply", "t", 1000.0),
    "Food": ("food", "t", 1000.0),
    "Feed": ("feed", "t", 1000.0),
    "Seed": ("seed", "t", 1000.0),
    "Losses": ("losses", "t", 1000.0),
    "Processing": ("processing", "t", 1000.0),
    "Other uses (non-food)": ("other_uses", "t", 1000.0),
    "Tourist consumption": ("tourist_consumption", "t", 1000.0),
    "Residuals": ("residuals", "t", 1000.0),
    "Food supply (kcal/capita/day)": ("kcal_per_capita_day", "kcal/cap/d", 1.0),
    "Protein supply quantity (g/capita/day)": (
        "protein_per_capita_day",
        "g/cap/d",
        1.0,
    ),
    "Fat supply quantity (g/capita/day)": ("fat_per_capita_day", "g/cap/d", 1.0),
    "Total Population - Both sexes": ("population", "persons", 1000.0),
}
# Crops compared with USDA PSD: check -> (FBS item, PSD file key, PSD
# commodity, PSD attribute of the use compared, FBS variable of that use)
PSD_CHECKS = {
    "maize feed": (2514, "usda_psd_grains", "Corn", "Feed Dom. Consumption", "feed"),
    "soybeans crushed": (
        2555,
        "usda_psd_oilseeds",
        "Oilseed, Soybean",
        "Crush",
        "processing",
    ),
}


def read_fbs(zip_path):
    """
    Streams the FAOSTAT Food Balances bulk file and keeps the elements the
    model uses, for all areas and years.

    Arguments:
        zip_path (pathlib.Path): the FBS "(Normalized)" zip file

    Returns:
        pandas.DataFrame: columns m49, item_code, item, element, year, unit,
            value.
    """
    member = zip_path.name.replace(".zip", ".csv")
    text = ["Area Code (M49)", "Item", "Element", "Unit"]
    convert = pacsv.ConvertOptions(
        include_columns=list(FBS_COLUMNS),
        column_types={
            **{c: pa.string() for c in text},
            "Item Code": pa.int64(),
            "Year": pa.int64(),
            "Value": pa.float64(),
        },
    )
    wanted = pa.array(list(ELEMENTS))
    batches = []
    with zipfile.ZipFile(zip_path) as archive, archive.open(member) as f:
        reader = pacsv.open_csv(
            f,
            read_options=pacsv.ReadOptions(block_size=BLOCK_BYTES),
            convert_options=convert,
        )
        for batch in reader:
            batches.append(batch.filter(pc.is_in(batch["Element"], wanted)))
    table = pa.Table.from_batches(batches).rename_columns(list(FBS_COLUMNS.values()))
    return table.to_pandas()


def load_fbs():
    """
    Loads the FAOSTAT Food Balances of all countries, cached after first use.

    Returns:
        pandas.DataFrame: columns country, item_code, item, element, year,
            unit, value.
    """
    path = DATA_RAW / load_config("sources")["fao_fbs"]["file"]
    return load_cached(
        "faostat_fbs", lambda: to_iso3(read_fbs(path), {"m49": "country"})
    )


def load_groups(path=GROUPS_PATH):
    """
    Loads the item grouping and checks that every category is known.

    Arguments:
        path (pathlib.Path): the grouping CSV

    Returns:
        pandas.DataFrame: item_code, item, group, category, note.
    """
    groups = pd.read_csv(path, keep_default_na=False)
    unknown = sorted(set(groups["category"]) - CATEGORIES)
    if unknown:
        raise ValueError(f"fbs_groups.csv: unknown categories {unknown}")
    return groups


def average_years(rows, years):
    """
    Averages FBS values over the base years, converting each element to the
    model's variable and unit. A missing year counts as zero, as FAOSTAT
    leaves out zero rows.

    Arguments:
        rows (pandas.DataFrame): FBS rows of one country
        years (list[int]): the base years

    Returns:
        pandas.DataFrame: item_code, variable, unit, value.
    """
    rows = rows[rows["year"].isin(years)]
    sums = rows.groupby(["item_code", "element"], as_index=False)["value"].sum()
    spec = pd.DataFrame(ELEMENTS, index=["variable", "unit", "factor"]).T
    sums = sums.join(spec, on="element")
    sums["value"] = sums["value"] * sums["factor"].astype(float) / len(years)
    return sums[["item_code", "variable", "unit", "value"]]


def unlisted_items(balance, groups):
    """
    Lists items in the data that the grouping does not cover.

    Arguments:
        balance (pandas.DataFrame): output of average_years
        groups (pandas.DataFrame): output of load_groups

    Returns:
        list[int]: item codes missing from fbs_groups.csv.
    """
    return sorted(set(balance["item_code"]) - set(groups["item_code"]))


def group_balance(balance, groups):
    """
    Attaches item names, groups and categories and drops FAO's aggregates.

    Arguments:
        balance (pandas.DataFrame): output of average_years
        groups (pandas.DataFrame): output of load_groups

    Returns:
        pandas.DataFrame: item_code, item, group, category, variable, unit,
            value, for single items only.
    """
    columns = ["item_code", "item", "group", "category"]
    merged = balance.merge(groups[columns], on="item_code")
    return merged[merged["category"] != "aggregate"]


def load_area():
    """
    Loads FAOSTAT harvested area (ha) of crops in current countries, all years.

    Returns:
        pandas.DataFrame: columns country, item_code, item, year, value.
    """
    path = DATA_RAW / load_config("sources")["fao_qcl"]["file"]

    def build():
        frame = read_faostat_bulk(path, PRODUCTION_COLUMNS, "Area harvested", "ha")
        return to_iso3(frame, {"m49": "country"})

    return load_cached("faostat_qcl_area", build)


def load_crops(path=CROPS_PATH):
    """
    Reads which FAOSTAT crops make up each food balance item.

    Arguments:
        path (pathlib.Path): config/fbs_crops.csv

    Returns:
        pandas.DataFrame: fbs_code, fbs_item, crop_code, crop, source.
    """
    return pd.read_csv(path)


def group_crop_series(frame, iso3, crops, groups, group):
    """
    Sums a FAOSTAT crop series (area or production) over the crops of one
    food group, per year.

    Arguments:
        frame (pandas.DataFrame): output of load_area or load_production
        iso3 (str): the country
        crops (pandas.DataFrame): output of load_crops
        groups (pandas.DataFrame): output of load_groups
        group (str): e.g. "tree_nuts"

    Returns:
        pandas.Series: value by year.
    """
    items = groups.loc[groups["group"] == group, "item_code"]
    codes = crops.loc[crops["fbs_code"].isin(items), "crop_code"]
    rows = frame[(frame["country"] == iso3) & frame["item_code"].isin(codes)]
    return rows.groupby("year")["value"].sum()


def country_baseline(iso3, fbs, groups, years):
    """
    Builds the tidy baseline food balance of one country.

    Arguments:
        iso3 (str): the country
        fbs (pandas.DataFrame): output of load_fbs
        groups (pandas.DataFrame): output of load_groups
        years (list[int]): the base years

    Returns:
        pandas.DataFrame: country, scenario, item, item_code, group, category,
            variable, unit, value.
    """
    balance = average_years(fbs[fbs["country"] == iso3], years)
    missing = unlisted_items(balance, groups)
    if missing:
        raise ValueError(f"Add these FBS items to fbs_groups.csv: {missing}")
    table = group_balance(balance, groups).assign(country=iso3, scenario="baseline")
    columns = ["country", "scenario", "item", "item_code", "group", "category"]
    return table[[*columns, "variable", "unit", "value"]].reset_index(drop=True)


def current_mix(table, extra_soy):
    """
    Computes the current substitute mix: each plant_protein group's share of
    the protein people eat from the mix, with soy protein that FAOSTAT does
    not record as soybeans added to the soybean group (D2, B4).

    Arguments:
        table (pandas.DataFrame): output of country_baseline
        extra_soy (float): soy protein outside FAOSTAT (g/cap/d)

    Returns:
        pandas.DataFrame: the baseline columns, one mix_share row per group.
    """
    mix = table[table["category"] == "plant_protein"]
    protein = per_capita_by(mix, "group")
    protein[SOY_GROUP] = protein.get(SOY_GROUP, 0) + extra_soy
    share = (protein / protein.sum()).rename("value").rename_axis("group")
    rows = share.reset_index().assign(
        country=table["country"].iat[0],
        scenario="baseline",
        item=lambda d: d["group"],
        item_code=pd.NA,
        category="plant_protein",
        variable="mix_share_current",
        unit="fraction of protein",
    )
    return rows[table.columns]


def per_capita_by(table, key, variable="protein_per_capita_day"):
    """
    Sums one per-capita variable by a grouping column.

    Arguments:
        table (pandas.DataFrame): output of country_baseline
        key (str): "group" or "category"
        variable (str): the per-capita variable

    Returns:
        pandas.Series: the sums, largest first.
    """
    rows = table[table["variable"] == variable]
    return rows.groupby(key)["value"].sum().sort_values(ascending=False)


def grand_total_gap(fbs, iso3, years, table, variable):
    """
    Compares the sum of single items with FAO's grand total.

    Arguments:
        fbs (pandas.DataFrame): output of load_fbs
        iso3 (str): the country
        years (list[int]): the base years
        table (pandas.DataFrame): output of country_baseline
        variable (str): a per-capita variable

    Returns:
        tuple[float, float]: (sum of items, FAO grand total).
    """
    balance = average_years(fbs[fbs["country"] == iso3], years)
    total = balance[(balance["item_code"] == GRAND_TOTAL)]
    total = total.loc[total["variable"] == variable, "value"].sum()
    items = table.loc[table["variable"] == variable, "value"].sum()
    return items, total


def market_year_mean(psd, country, commodity, attribute, years):
    """
    Averages one USDA PSD value over market years.

    Arguments:
        psd (pandas.DataFrame): a PSD bulk table
        country (str): the PSD country name
        commodity (str): the PSD commodity description
        attribute (str): the PSD attribute description
        years (list[int]): market years (2021 = 2021/22)

    Returns:
        float: the mean, in the PSD unit (1000 t).
    """
    rows = psd[
        (psd["Country_Name"] == country)
        & (psd["Commodity_Description"] == commodity)
        & (psd["Attribute_Description"] == attribute)
        & psd["Market_Year"].isin(years)
    ]
    return rows["Value"].sum() / len(years)


def usda_check(table, country, years):
    """
    Compares production and one use share of maize and soybeans with USDA
    PSD supply and use tables.

    Arguments:
        table (pandas.DataFrame): output of country_baseline
        country (str): the PSD country name
        years (list[int]): the base years, read as PSD market years

    Returns:
        pandas.DataFrame: one row per check: FAOSTAT and USDA production
            (Mt) and use share of domestic supply (%).
    """
    sources = load_config("sources")
    rows = []
    for name, (item, key, commodity, attribute, variable) in PSD_CHECKS.items():
        psd = pd.read_csv(DATA_RAW / sources[key]["file"])
        mean = partial(market_year_mean, psd, country, commodity, years=years)
        fao = table[table["item_code"] == item].set_index("variable")["value"]
        rows.append(
            {
                "check": name,
                "fao_production_mt": fao.get("production", 0) / 1e6,
                "usda_production_mt": mean("Production") / 1e3,
                "fao_share_pct": 100 * fao.get(variable, 0) / fao["domestic_supply"],
                "usda_share_pct": 100 * mean(attribute) / mean("Domestic Consumption"),
            }
        )
    return pd.DataFrame(rows).set_index("check")


def print_summary(table, fbs, years, psd_country):
    """
    Prints the sanity summary: protein and energy by category, the animal
    share, the substitute mix, the check against FAO's grand total, and the
    comparison with USDA.

    Arguments:
        table (pandas.DataFrame): output of country_baseline
        fbs (pandas.DataFrame): output of load_fbs
        years (list[int]): the base years
        psd_country (str): the country's name in USDA PSD

    Returns:
        None
    """
    iso3 = table["country"].iat[0]
    protein = per_capita_by(table, "category")
    kcal = per_capita_by(table, "category", "kcal_per_capita_day")
    print(f"\n{country_name(iso3)} {years[0]}-{years[-1]}, per person and day:")
    print(pd.DataFrame({"protein_g": protein, "kcal": kcal}).round(1).to_string())
    animal = protein[["land_animal", "aquatic"]].sum()
    print(
        f"Animal protein: {animal:.1f} g of {protein.sum():.1f} g "
        f"({100 * animal / protein.sum():.0f} %); aquatic {protein['aquatic']:.1f} g"
    )
    mix = table[table["variable"] == "mix_share_current"].set_index("group")["value"]
    print(
        "Current substitute mix by protein, soy outside FAOSTAT added (%):",
        (100 * mix.sort_values(ascending=False)).round(1).to_dict(),
    )
    for variable in ["protein_per_capita_day", "kcal_per_capita_day"]:
        items, total = grand_total_gap(fbs, iso3, years, table, variable)
        print(
            f"Sum of items vs FAO grand total, {variable}: {items:.1f} vs {total:.1f}"
        )
    print(
        "\nCheck against USDA PSD (market years "
        f"{years[0]}/{years[0] + 1}-{years[-1]}/{years[-1] + 1}):"
    )
    print(usda_check(table, psd_country, years).round(1).to_string())


def plot_protein_sources(table, years):
    """
    Draws the check figure: protein supply per person and day by group,
    animal groups in teal, the substitute mix in pale teal, the rest grey.

    Arguments:
        table (pandas.DataFrame): output of country_baseline
        years (list[int]): the base years

    Returns:
        list[pathlib.Path]: the PNG and SVG written to results/figures/checks/.
    """
    iso3 = table["country"].iat[0]
    rows = table[table["variable"] == "protein_per_capita_day"]
    by_group = rows.groupby(["group", "category"])["value"].sum().reset_index()
    by_group = by_group.sort_values("value")
    colors = {"land_animal": TEAL, "aquatic": TEAL, "plant_protein": PALE_TEAL}
    animal = by_group[by_group["category"].isin(["land_animal", "aquatic"])]
    share = 100 * animal["value"].sum() / by_group["value"].sum()
    use_style()
    fig, ax = plt.subplots(figsize=(7, 6))
    ax.barh(
        by_group["group"].replace({"rest": "other plant foods"}).str.replace("_", " "),
        by_group["value"],
        color=[colors.get(c, CONTEXT_GREY) for c in by_group["category"]],
    )
    ax.set_xlabel("Protein supply (g per person per day)")
    ax.set_title(
        f"Animal foods supply {share:.0f} % of protein ({country_name(iso3)}, "
        f"{years[0]}–{years[-1]})",
        loc="left",
    )
    return save_figure(fig, f"baseline_protein_{iso3}", FIGURES / "checks")


def main(iso3="USA"):
    """
    Writes the baseline food balance of one country and prints its checks.

    Arguments:
        iso3 (str): the country

    Returns:
        pathlib.Path: the CSV written to data/processed/.
    """
    country = load_config("countries")[iso3]
    years = country["base_years"]
    fbs = load_fbs()
    parameters = load_parameters()
    extra_soy = EXTRA_SOY.format(iso3=iso3)
    table = country_baseline(iso3, fbs, load_groups(), years)
    mix = current_mix(table, get_value(parameters, extra_soy))
    table = pd.concat([table, mix], ignore_index=True)
    path = DATA_PROCESSED / f"baseline_{iso3}.csv"
    table.to_csv(path, index=False)
    print(f"Wrote {len(table)} rows to {path}")
    print_summary(table, fbs, years, country["psd_country"])
    print_assumptions(parameters, [extra_soy])
    print("Figure:", plot_protein_sources(table, years)[0])
    return path


if __name__ == "__main__":
    main(*sys.argv[1:])
