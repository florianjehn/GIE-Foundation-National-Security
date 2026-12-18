"""
Counts the farm animals behind each scenario: how many fewer animals are
slaughtered (cattle, pigs, poultry, sheep and goats) or kept (laying hens,
dairy cows and goats) each year, in the country and abroad behind the
imports that fall.

Animals per tonne come from FAOSTAT (head counts over the food balance
production of the same product, base-year means); config/animal_counts.csv
links each animal to its food balance item. Animals abroad use the home
country's animals per tonne, an approximation (context/model_assumptions.md,
P11).

Usage:
    uv run python src/animals.py [ISO3]
"""

import sys
import zipfile

import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.csv as pacsv
from matplotlib import pyplot as plt

from src.config import CONFIG_DIR, DATA_PROCESSED, DATA_RAW, FIGURES, load_config
from src.plot_style import PALE_TEAL, TEAL, save_figure, use_style
from src.trade_network import BLOCK_BYTES, country_name, load_cached, to_iso3

ANIMAL_COUNTS = CONFIG_DIR / "animal_counts.csv"
HEAD_ELEMENTS = ["Producing Animals/Slaughtered", "Laying", "Milk Animals"]
HEAD_UNITS = {"An": 1, "1000 An": 1000}
HEAD_COLUMNS = {
    "Area Code (M49)": "m49",
    "Item Code": "qcl_code",
    "Element": "element",
    "Year": "year",
    "Unit": "unit",
    "Value": "value",
}
CHANGES = {"production_change": "domestic", "imports_change": "abroad"}


def read_heads(zip_path):
    """
    Streams the FAOSTAT production file and keeps the head counts of
    slaughtered, laying and milk animals.

    Arguments:
        zip_path (pathlib.Path): the FAOSTAT QCL "(Normalized)" zip file

    Returns:
        pandas.DataFrame: columns m49, qcl_code, element, year, unit, value.
    """
    member = zip_path.name.replace(".zip", ".csv")
    convert = pacsv.ConvertOptions(
        include_columns=list(HEAD_COLUMNS),
        column_types={
            "Area Code (M49)": pa.string(),
            "Element": pa.string(),
            "Unit": pa.string(),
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
            keep = pc.is_in(batch["Element"], pa.array(HEAD_ELEMENTS))
            batches.append(batch.filter(keep).select(list(HEAD_COLUMNS)))
    table = pa.Table.from_batches(batches).rename_columns(list(HEAD_COLUMNS.values()))
    return table.to_pandas()


def load_heads():
    """
    Loads FAOSTAT head counts of current countries, in animals.

    Returns:
        pandas.DataFrame: columns country, qcl_code, element, year, value.
    """
    path = DATA_RAW / load_config("sources")["fao_qcl"]["file"]

    def build():
        frame = read_heads(path)
        frame = frame.assign(value=frame["value"] * frame["unit"].map(HEAD_UNITS))
        return to_iso3(frame.drop(columns="unit"), {"m49": "country"})

    return load_cached("faostat_qcl_heads", build)


def base_heads(heads, links, iso3, years):
    """
    Mean head count of each linked animal product over the base years.

    Arguments:
        heads (pandas.DataFrame): output of load_heads
        links (pandas.DataFrame): config/animal_counts.csv
        iso3 (str): the country
        years (list[int]): the base years

    Returns:
        pandas.Series: animals per year by row of links (missing = 0).
    """
    rows = heads[(heads["country"] == iso3) & heads["year"].isin(years)]
    means = rows.groupby(["qcl_code", "element"])["value"].sum() / len(years)
    keys = pd.MultiIndex.from_frame(links[["qcl_code", "element"]])
    return pd.Series(means.reindex(keys).fillna(0.0).values, index=links.index)


def animals_per_tonne(links, heads, production):
    """
    Animals behind one tonne of each food balance item, by animal.

    Arguments:
        links (pandas.DataFrame): config/animal_counts.csv
        heads (pandas.Series): output of base_heads
        production (pandas.Series): base-year production (t) by fbs_code

    Returns:
        pandas.DataFrame: columns fbs_code, animal, per_tonne.
    """
    tonnes = links["fbs_code"].map(production)
    per_tonne = (heads / tonnes.where(tonnes > 0)).fillna(0.0)
    frame = links[["fbs_code", "animal"]].assign(per_tonne=per_tonne)
    return frame.groupby(["fbs_code", "animal"], as_index=False)["per_tonne"].sum()


def animals_spared(changes, rates):
    """
    Fewer animals per year from falls in production and imports: a fall of
    one tonne spares per_tonne animals (a rise counts as negative).

    Arguments:
        changes (pandas.DataFrame): production rows with scenario, item_code,
            variable (production_change, imports_change) and value (t)
        rates (pandas.DataFrame): output of animals_per_tonne

    Returns:
        pandas.DataFrame: columns scenario, animal, where, value (animals).
    """
    rows = changes[changes["variable"].isin(CHANGES)].dropna(subset="item_code")
    rows = rows.assign(fbs_code=rows["item_code"].astype(int))
    merged = rows.merge(rates, on="fbs_code")
    merged = merged.assign(
        where=merged["variable"].map(CHANGES),
        value=-merged["value"] * merged["per_tonne"],
    )
    keys = ["scenario", "animal", "where"]
    return merged.groupby(keys, as_index=False)["value"].sum()


def to_long(spared, iso3):
    """
    Puts the animal counts in the module output format.

    Arguments:
        spared (pandas.DataFrame): output of animals_spared
        iso3 (str): the country

    Returns:
        pandas.DataFrame: columns country, scenario, item, variable, unit,
            value.
    """
    return pd.DataFrame(
        {
            "country": iso3,
            "scenario": spared["scenario"],
            "item": spared["animal"],
            "variable": "animals_spared_" + spared["where"],
            "unit": "animals per year",
            "value": spared["value"],
        }
    )


def base_production(iso3):
    """
    Base-year production (t) of every food balance item.

    Arguments:
        iso3 (str): the country

    Returns:
        pandas.Series: t by fbs_code.
    """
    baseline = pd.read_csv(DATA_PROCESSED / f"baseline_{iso3}.csv")
    rows = baseline[baseline["variable"] == "production"].dropna(subset="item_code")
    return rows.groupby(rows["item_code"].astype(int))["value"].sum()


def print_summary(table, rates, iso3):
    """
    Prints animals per tonne and the animals spared at 5 %, 50 % and 100 %.

    Arguments:
        table (pandas.DataFrame): output of to_long
        rates (pandas.DataFrame): output of animals_per_tonne
        iso3 (str): the country

    Returns:
        None
    """
    print("Animals per tonne of product:")
    print(rates.round(2).to_string(index=False))
    picks = ["share_005_current", "share_050_current", "share_100_current"]
    rows = table[table["scenario"].isin(picks)]
    wide = rows.pivot_table(
        index="item", columns=["scenario", "variable"], values="value", aggfunc="sum"
    )
    print(f"Animals spared per year, million ({country_name(iso3)}, exports kept):")
    print((wide / 1e6).round(2).to_string())


def plot_animals(table, iso3, scenario="share_050_current"):
    """
    Draws the check figure: animals spared per year in one scenario, in the
    country and abroad, stacked.

    Arguments:
        table (pandas.DataFrame): output of to_long
        iso3 (str): the country
        scenario (str): the scenario to draw

    Returns:
        list[pathlib.Path]: the PNG and SVG written to results/figures/checks/.
    """
    rows = table[table["scenario"] == scenario]
    wide = rows.pivot_table(index="item", columns="variable", values="value") / 1e6
    wide = wide.assign(total=wide.sum(axis=1)).sort_values("total")
    use_style()
    fig, ax = plt.subplots(figsize=(7, 4.5))
    domestic = wide["animals_spared_domestic"]
    ax.barh(wide.index, domestic, color=TEAL, label="In the country")
    ax.barh(wide.index, wide["animals_spared_abroad"], left=domestic, color=PALE_TEAL)
    for name, total in wide["total"].items():
        ax.annotate(f" {total:,.1f}", (total, name), va="center", fontsize=9)
    ax.set_xlabel("Animals spared per year (million)")
    ax.set_title(
        f"Replacing 50 % of animal protein spares {wide['total'].sum() / 1e3:.1f} "
        f"billion farm animals a year ({country_name(iso3)})",
        loc="left",
    )
    ax.legend(["In the country", "Abroad"], frameon=False, loc="lower right")
    return save_figure(fig, f"animals_{iso3}", FIGURES / "checks")


def main(iso3="USA"):
    """
    Writes the animals spared in every scenario and prints the checks.

    Arguments:
        iso3 (str): the country

    Returns:
        pathlib.Path: the CSV written to data/processed/.
    """
    years = load_config("countries")[iso3]["base_years"]
    links = pd.read_csv(ANIMAL_COUNTS)
    heads = base_heads(load_heads(), links, iso3, years)
    rates = animals_per_tonne(links, heads, base_production(iso3))
    production = pd.read_csv(DATA_PROCESSED / f"production_{iso3}.csv")
    table = to_long(animals_spared(production, rates), iso3)
    path = DATA_PROCESSED / f"animals_{iso3}.csv"
    table.to_csv(path, index=False)
    print(f"Wrote {len(table)} rows to {path}")
    print_summary(table, rates, iso3)
    print("Figure:", plot_animals(table, iso3)[0])
    return path


if __name__ == "__main__":
    main(*sys.argv[1:])
