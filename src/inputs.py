"""
Farm inputs behind each scenario. Built so far: feed additives (lysine and
methionine), counted as gross imports by partner from CEPII BACI. They fall
with domestic pig, poultry and egg production (context/model_assumptions.md,
S4 and I4). Fertilizer, pesticides and energy follow (I1-I3).

Usage:
    uv run python src/inputs.py [ISO3]
"""

import sys
import zipfile

import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.csv as pacsv
from matplotlib import pyplot as plt

from src.config import DATA_PROCESSED, DATA_RAW, FIGURES, load_config
from src.plot_style import CHARCOAL, CONTEXT_GREY, TEAL, save_figure, use_style
from src.trade_network import country_name, load_cached

ADDITIVE_GROUP = "feed_additives"
FALL_VARIABLE = "monogastric_fall_fraction"
BACI_TYPES = {"t": pa.int64(), "k": pa.int64(), "v": pa.float64(), "q": pa.float64()}
BACI_COLUMNS = {
    "t": "year",
    "i": "exporter",
    "j": "importer",
    "k": "hs6",
    "v": "value",
    "q": "tonnes",
}
THOUSAND = 1000
TOP_PARTNERS = 4
ALL_PARTNERS = "all"
LYSINE = "292241"


def hs_codes():
    """
    All HS codes of inputs in config/hs_codes.yaml, with their group.

    Returns:
        dict[str, str]: code (4 or 6 digits) to group.
    """
    groups = load_config("hs_codes")
    return {code: group for group, codes in groups.items() for code in codes}


def hs6_matches(hs6, codes):
    """
    Marks the 6-digit products that fall under any of the codes, which may be
    4- or 6-digit.

    Arguments:
        hs6 (pyarrow.Array): 6-digit product codes as integers
        codes (list[str]): HS codes

    Returns:
        pyarrow.Array: booleans.
    """
    keep = pc.is_in(hs6, pa.array([int(c) for c in codes if len(c) == 6]))
    headings = pa.array([int(c) for c in codes if len(c) == 4], pa.int64())
    heading = pc.divide(hs6, pa.scalar(100, pa.int64()))
    return pc.or_(keep, pc.is_in(heading, headings))


def read_baci_year(archive, member, codes):
    """
    Reads one year of BACI and keeps the products under the given codes.

    Arguments:
        archive (zipfile.ZipFile): the BACI zip
        member (str): the year's CSV inside it
        codes (list[str]): HS codes

    Returns:
        pandas.DataFrame: columns t, i, j, k, v, q.
    """
    convert = pacsv.ConvertOptions(column_types=BACI_TYPES, null_values=["NA", ""])
    with archive.open(member) as f:
        table = pacsv.read_csv(f, convert_options=convert)
    return table.filter(hs6_matches(table["k"], codes)).to_pandas()


def baci_countries(archive):
    """
    BACI country codes to ISO3.

    Arguments:
        archive (zipfile.ZipFile): the BACI zip

    Returns:
        pandas.Series: ISO3 by BACI code.
    """
    name = next(n for n in archive.namelist() if n.startswith("country_codes"))
    codes = pd.read_csv(archive.open(name), keep_default_na=False)
    return codes.set_index("country_code")["country_iso3"]


def tidy_baci(frame, iso3_of, group_of):
    """
    Renames BACI columns, maps countries to ISO3 and converts values from
    thousand USD to USD.

    Arguments:
        frame (pandas.DataFrame): BACI rows
        iso3_of (pandas.Series): output of baci_countries
        group_of (dict[str, str]): output of hs_codes

    Returns:
        pandas.DataFrame: year, exporter, importer, hs6, group, value (USD),
            tonnes.
    """
    frame = frame.rename(columns=BACI_COLUMNS)
    six = frame["hs6"].astype(str).str.zfill(6)
    group = six.map(group_of).fillna(six.str[:4].map(group_of))
    return frame.assign(
        exporter=frame["exporter"].map(iso3_of),
        importer=frame["importer"].map(iso3_of),
        group=group,
        value=frame["value"] * THOUSAND,
    )


def load_baci():
    """
    Loads BACI trade of every input in config/hs_codes.yaml, all years and
    countries (cached).

    Returns:
        pandas.DataFrame: output of tidy_baci.
    """
    path = DATA_RAW / load_config("sources")["baci_hs17"]["file"]
    group_of = hs_codes()

    def build():
        with zipfile.ZipFile(path) as archive:
            years = [n for n in archive.namelist() if n.startswith("BACI_")]
            frame = pd.concat(read_baci_year(archive, n, list(group_of)) for n in years)
            return tidy_baci(frame, baci_countries(archive), group_of)

    return load_cached("baci_inputs", build)


def partner_imports(baci, iso3, years, group):
    """
    Mean yearly imports of one input group by product and partner.

    Arguments:
        baci (pandas.DataFrame): output of load_baci
        iso3 (str): the importing country
        years (list[int]): the base years
        group (str): the input group in config/hs_codes.yaml

    Returns:
        pandas.DataFrame: hs6, partner, tonnes, value (USD).
    """
    rows = baci[
        (baci["importer"] == iso3) & baci["year"].isin(years) & (baci["group"] == group)
    ]
    sums = rows.groupby(["hs6", "exporter"])[["tonnes", "value"]].sum(min_count=1)
    means = (sums / len(years)).reset_index()
    return means.rename(columns={"exporter": "partner"})


def scenario_changes(imports, falls):
    """
    Import changes of each product in every scenario: imports from every
    partner fall by the scenario's fall fraction, so the total does too.

    Arguments:
        imports (pandas.DataFrame): output of partner_imports
        falls (pandas.Series): fall fraction (0 to 1) by scenario

    Returns:
        pandas.DataFrame: scenario, hs6, partner (ALL_PARTNERS), tonnes,
            value (changes).
    """
    totals = imports.groupby("hs6", as_index=False)[["tonnes", "value"]].sum()
    totals = totals.assign(partner=ALL_PARTNERS)
    parts = [
        totals.assign(
            scenario=scenario,
            tonnes=-fall * totals["tonnes"],
            value=-fall * totals["value"],
        )
        for scenario, fall in falls.items()
    ]
    return pd.concat(parts, ignore_index=True)


def to_long(frame, iso3, scenario, prefix, names):
    """
    Puts partner imports in the output format, with a partner column as in
    trade_imports_<ISO3>.csv.

    Arguments:
        frame (pandas.DataFrame): hs6, partner, tonnes, value and, unless
            scenario is given, scenario
        iso3 (str): the country
        scenario (str | None): the scenario for all rows, or None to keep
            the frame's scenario column
        prefix (str): variable name start (imports or imports_change)
        names (dict[str, str]): product name by 6-digit code

    Returns:
        pandas.DataFrame: country, scenario, item, item_code, partner,
            variable, unit, value.
    """
    if scenario is not None:
        frame = frame.assign(scenario=scenario)
    keys = ["scenario", "hs6", "partner"]
    long = frame.melt(
        id_vars=keys, value_vars=["tonnes", "value"], var_name="kind", value_name="x"
    )
    code = long["hs6"].astype(str).str.zfill(6)
    return pd.DataFrame(
        {
            "country": iso3,
            "scenario": long["scenario"],
            "item": code.map(names),
            "item_code": code,
            "partner": long["partner"],
            "variable": prefix,
            "unit": long["kind"].map({"tonnes": "t", "value": "USD"}),
            "value": long["x"],
        }
    )


def load_falls(iso3):
    """
    Fall of domestic pig, poultry and egg production in every scenario.

    Arguments:
        iso3 (str): the country

    Returns:
        pandas.Series: fraction by scenario.
    """
    production = pd.read_csv(DATA_PROCESSED / f"production_{iso3}.csv")
    rows = production[production["variable"] == FALL_VARIABLE]
    return rows.set_index("scenario")["value"]


def print_summary(table, iso3):
    """
    Prints base-year additive imports, the main partners and the changes at
    5 %, 50 % and 100 %.

    Arguments:
        table (pandas.DataFrame): the module output
        iso3 (str): the country

    Returns:
        None
    """
    base = table[(table["scenario"] == "baseline") & (table["unit"] == "t")]
    for item, rows in base.groupby("item"):
        total = rows["value"].sum()
        shares = (rows.groupby("partner")["value"].sum() / total).nlargest(3)
        tops = ", ".join(f"{country_name(p)} {s:.0%}" for p, s in shares.items())
        print(f"{item}: {total / THOUSAND:,.1f} kt a year imported; {tops}")
    picks = ["share_005_current", "share_050_current", "share_100_current"]
    rows = table[table["scenario"].isin(picks) & (table["unit"] == "t")]
    change = rows.pivot_table(
        index="item", columns="scenario", values="value", aggfunc="sum"
    )
    print(f"Import change, kt a year ({country_name(iso3)}, exports kept):")
    print((change / THOUSAND).round(2).to_string())


def plot_partners(table, iso3):
    """
    Draws the check figure: base-year imports of each additive by partner,
    the largest partner highlighted.

    Arguments:
        table (pandas.DataFrame): the module output
        iso3 (str): the country

    Returns:
        list[pathlib.Path]: the PNG and SVG written to results/figures/checks/.
    """
    base = table[(table["scenario"] == "baseline") & (table["unit"] == "t")]
    items = sorted(base["item"].unique())
    use_style()
    fig, axes = plt.subplots(1, len(items), figsize=(9, 3.6))
    for ax, item in zip(axes, items):
        rows = base[base["item"] == item].groupby("partner")["value"].sum()
        tops = rows.nlargest(TOP_PARTNERS) / THOUSAND
        tops["Other"] = (rows.sum() - rows.nlargest(TOP_PARTNERS).sum()) / THOUSAND
        labels = [p if p == "Other" else country_name(p) for p in tops.index]
        colors = [TEAL] + [CONTEXT_GREY] * (len(tops) - 1)
        ax.barh(labels[::-1], tops.values[::-1], color=colors[::-1])
        ax.set_title(item.split(" and ")[0], loc="left")
        ax.set_xlabel("Imports (kt a year)")
    lysine = base[base["item_code"] == LYSINE].groupby("partner")["value"].sum()
    fig.suptitle(
        f"{country_name(lysine.idxmax())} supplies {lysine.max() / lysine.sum():.0%}"
        f" of lysine imports ({country_name(iso3)}, base years)".replace("%", " %"),
        x=0.02,
        ha="left",
        color=CHARCOAL,
    )
    return save_figure(fig, f"inputs_additives_{iso3}", FIGURES / "checks")


def main(iso3="USA"):
    """
    Writes feed additive imports in the base years and in every scenario.

    Arguments:
        iso3 (str): the country

    Returns:
        pathlib.Path: the CSV written to data/processed/.
    """
    years = load_config("countries")[iso3]["base_years"]
    names = load_config("hs_codes")[ADDITIVE_GROUP]
    imports = partner_imports(load_baci(), iso3, years, ADDITIVE_GROUP)
    changes = scenario_changes(imports, load_falls(iso3))
    table = pd.concat(
        [
            to_long(imports, iso3, "baseline", "imports", names),
            to_long(changes, iso3, None, "imports_change", names),
        ],
        ignore_index=True,
    )
    path = DATA_PROCESSED / f"inputs_{iso3}.csv"
    table.to_csv(path, index=False)
    print(f"Wrote {len(table)} rows to {path}")
    print_summary(table, iso3)
    print("Figure:", plot_partners(table, iso3)[0])
    return path


if __name__ == "__main__":
    main(*sys.argv[1:])
