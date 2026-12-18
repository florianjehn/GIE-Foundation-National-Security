"""
Generates the scenario notebooks from one template with papermill: one
notebook per named scenario in config/scenarios/scenarios.csv, with the
detail the web tool does not show (item-level tables). Also holds the tables
and figures the template shows, so the notebooks contain no logic.

Usage:
    uv run python src/notebooks.py [ISO3]
"""

import re
import sys

import pandas as pd
from IPython.display import Markdown
from matplotlib import pyplot as plt

from src.config import DATA_PROCESSED, REPO_ROOT
from src.diet import ID_DECIMALS, country_tables, load_baseline, scenario_id, totals
from src.grid import animal_groups, animal_production
from src.plot_style import (
    CHARCOAL,
    CONTEXT_GREY,
    MUTED,
    PALE_TEAL,
    TEAL,
    TERRACOTTA,
    use_style,
)
from src.production import production_id, totals_table
from src.scenarios import CURRENT_MIX, named_scenarios
from src.trade_network import country_name

TEMPLATE = REPO_ROOT / "notebooks" / "templates" / "Scenario Template.ipynb"
OUTPUT = REPO_ROOT / "notebooks" / "scenarios"
SIGNIFICANT = 3
MIN_ITEM_CHANGE = 0.5
ITEM_LABELS = {
    "production_change": "Production change (kt)",
    "imports_change": "Import change (kt)",
    "feed_production_change": "Feed production change (kt)",
    "cropland_freed": "Cropland freed (kha)",
    "cropland_needed": "Cropland needed (kha)",
}
MIX_LABELS = {CURRENT_MIX: "Current mix", "eat_lancet": "EAT-Lancet mix"}
MIX_COLORS = {CURRENT_MIX: TEAL, "eat_lancet": TERRACOTTA}
GROUP_LABELS = {
    "rest": "Other plant foods",
    "bovine_meat": "Beef",
    "pig_meat": "Pork",
    "poultry_meat": "Poultry",
    "sheep_goat_meat": "Sheep and goat",
    "other_meat": "Other meat",
    "offals": "Offal",
    "animal_fats": "Animal fats",
    "dairy": "Dairy",
    "eggs": "Eggs",
    "aquatic": "Fish and seafood",
    "pulses": "Pulses",
    "soybeans": "Soybeans",
    "groundnuts": "Peanuts",
    "tree_nuts": "Tree nuts",
    "seeds": "Seeds",
}
LAND_ROWS = {
    "cropland_freed_feed": "Cropland freed: feed crops and meal (Mha)",
    "cropland_freed_hay": "Cropland freed: hay land (Mha)",
    "cropland_needed": "Cropland needed for substitutes (Mha)",
    "cropland_left_over": "Cropland left over (Mha)",
    "grassland_freed": "Grazing land freed (Mha)",
}
LAND_LINES = [
    ("cropland_freed", "Freed", CONTEXT_GREY),
    ("cropland_needed", "Needed", PALE_TEAL),
    ("cropland_left_over", "Left over", TEAL),
]
EXPORT_LABELS = {False: "exports kept", True: "exports stopped"}
CATEGORY_ORDER = ["land_animal", "aquatic", "plant_protein", "rest"]
LABEL_GAP = 0.06


def load_results(iso3):
    """
    Loads the module outputs the notebooks show.

    Arguments:
        iso3 (str): the country

    Returns:
        dict: diets, production (tidy tables), totals (production totals by
            scenario) and animal (baseline production by animal group).
    """
    production = pd.read_csv(DATA_PROCESSED / f"production_{iso3}.csv")
    baseline = pd.read_csv(DATA_PROCESSED / f"baseline_{iso3}.csv")
    return {
        "iso3": iso3,
        "diets": pd.read_csv(DATA_PROCESSED / f"diet_{iso3}.csv"),
        "production": production,
        "totals": totals_table(production),
        "animal": animal_production(baseline),
        "inputs": pd.read_csv(
            DATA_PROCESSED / f"inputs_{iso3}.csv", dtype={"item_code": str}
        ),
    }


def significant(table, digits=SIGNIFICANT):
    """
    Rounds every cell to a few significant digits, so small policy levers
    and large shares both stay readable; removes negative zeros.

    Arguments:
        table (pandas.DataFrame): numbers
        digits (int): significant digits

    Returns:
        pandas.DataFrame: the rounded table.
    """
    rounded = table.map(lambda v: float(f"{v:.{digits}g}") if pd.notna(v) else v)
    return rounded + 0.0


def run_ids(share, mix, include_aquatic, stop_exports):
    """
    The diet and production scenario ids of one run.

    Arguments:
        share (int): percent replaced
        mix (str): the substitute mix
        include_aquatic (bool): whether fish is replaced too
        stop_exports (bool): whether livestock exports stop

    Returns:
        tuple[str, str]: diet id and production id.
    """
    diet = scenario_id(share / 100, mix, include_aquatic)
    return diet, production_id(diet, stop_exports)


def columns(shares, mixes, exports):
    """
    The column keys of a comparison table.

    Arguments:
        shares (list[int]): percent replaced
        mixes (list[str]): substitute mixes
        exports (list[bool]): export settings

    Returns:
        list[tuple]: (mix, exports, share) keys.
    """
    return [(m, e, s) for m in mixes for e in exports for s in shares]


def frame(data, keys, show_exports=True):
    """
    Builds a table with readable two-level column names.

    Arguments:
        data (dict[tuple, pandas.Series]): column key to values
        keys (list[tuple]): (mix, exports, share) keys in order
        show_exports (bool): whether the export setting matters for the table

    Returns:
        pandas.DataFrame: the table.
    """
    table = pd.DataFrame({k: data[k] for k in keys})
    names = [
        MIX_LABELS.get(m, m) + (f", {EXPORT_LABELS[e]}" if show_exports else "")
        for m, e, _ in keys
    ]
    table.columns = pd.MultiIndex.from_tuples(
        [(name, f"{s} %") for name, (_, _, s) in zip(names, keys)]
    )
    return table


def group_order(diets):
    """
    Food group labels ordered animal, aquatic, substitutes, other foods, and
    by today's protein within each.

    Arguments:
        diets (pandas.DataFrame): diet_<ISO3>.csv

    Returns:
        list[str]: group labels.
    """
    rows = diets[diets["variable"] == "protein_per_capita_day"]
    base = rows[rows["scenario"] == rows["scenario"].iloc[0]]
    groups = base.groupby(["category", "group"])["value"].sum().reset_index()
    groups["rank"] = groups["category"].map(CATEGORY_ORDER.index)
    groups = groups.sort_values(["rank", "value"], ascending=[True, False])
    return [GROUP_LABELS.get(g, g) for g in groups["group"]]


def diet_table(results, shares, mixes, include_aquatic):
    """
    Protein supply by food group and total food energy per person and day.

    Arguments:
        results (dict): output of load_results
        shares (list[int]): percent replaced
        mixes (list[str]): substitute mixes
        include_aquatic (bool): whether fish is replaced too

    Returns:
        pandas.DataFrame: g protein per person and day by group, plus the
            total kcal.
    """
    diets = results["diets"]
    protein = diets[diets["variable"] == "protein_per_capita_day"]
    by_group = protein.groupby(["scenario", "group"])["value"].sum()
    kcal = totals(diets, "kcal_per_capita_day")
    keys = columns(shares, mixes, [False])
    data = {}
    for mix, stop, share in keys:
        diet, _ = run_ids(share, mix, include_aquatic, stop)
        values = by_group[diet].rename(lambda g: GROUP_LABELS.get(g, g))
        data[(mix, stop, share)] = pd.concat(
            [values, pd.Series({"Food energy (kcal)": kcal[diet]})]
        )
    order = group_order(diets)
    table = frame(data, keys, show_exports=False)
    table = table.reindex([*order, "Food energy (kcal)"])
    table.index.name = "Protein (g per person per day)"
    return significant(table)


def livestock_table(results, shares, mixes, exports, include_aquatic):
    """
    Change in domestic production of each land-animal product group.

    Arguments:
        results (dict): output of load_results
        shares (list[int]): percent replaced
        mixes (list[str]): substitute mixes
        exports (list[bool]): export settings
        include_aquatic (bool): whether fish is replaced too

    Returns:
        pandas.DataFrame: change in percent of today's production.
    """
    keys = columns(shares, mixes, exports)
    data = {}
    for mix, stop, share in keys:
        _, scenario = run_ids(share, mix, include_aquatic, stop)
        changes = animal_groups(results["production"], results["diets"], scenario)
        data[(mix, stop, share)] = pd.Series(
            {
                GROUP_LABELS.get(r["group"], r["group"]): 100
                * r["change_t"]
                / results["animal"][r["group"]]
                for r in changes
                if results["animal"].get(r["group"], 0) > 0
            }
        )
    table = frame(data, keys).fillna(0.0)
    table.index.name = "Production change (%)"
    return significant(table)


def land_table(results, shares, mixes, exports, include_aquatic):
    """
    Cropland freed, needed and left over, and grazing land freed.

    Arguments:
        results (dict): output of load_results
        shares (list[int]): percent replaced
        mixes (list[str]): substitute mixes
        exports (list[bool]): export settings
        include_aquatic (bool): whether fish is replaced too

    Returns:
        pandas.DataFrame: land in Mha.
    """
    keys = columns(shares, mixes, exports)
    data = {}
    for mix, stop, share in keys:
        _, scenario = run_ids(share, mix, include_aquatic, stop)
        row = results["totals"].loc[scenario, list(LAND_ROWS)] / 1e6
        data[(mix, stop, share)] = row.rename(LAND_ROWS)
    table = frame(data, keys)
    table.index.name = "Land"
    return significant(table.astype(float))


def additive_table(results, shares, mixes, exports, include_aquatic):
    """
    Feed additive imports by supplier today and in each run: every
    supplier's imports fall with pig, poultry and egg production (I4).

    Arguments:
        results (dict): output of load_results
        shares (list[int]): percent replaced
        mixes (list[str]): substitute mixes
        exports (list[bool]): export settings
        include_aquatic (bool): whether fish is replaced too

    Returns:
        pandas.DataFrame: imports in tonnes per year, as traded.
    """
    inputs = results["inputs"]
    rows = inputs[(inputs["scenario"] == "baseline") & (inputs["unit"] == "t")]
    today = rows.set_index(
        [rows["item"].str.split(" and ").str[0], rows["partner"].map(country_name)]
    )["value"]
    today = (
        today.sort_index(level=0)
        .groupby(level=0, group_keys=False)
        .apply(lambda s: s.sort_values(ascending=False))
    )
    keys = columns(shares, mixes, exports)
    data = {}
    for mix, stop, share in keys:
        _, scenario = run_ids(share, mix, include_aquatic, stop)
        fall = results["totals"].loc[scenario, "monogastric_fall_fraction"]
        data[(mix, stop, share)] = today * (1 - fall)
    table = frame(data, keys)
    table.index.names = ["Additive", "Supplier"]
    return significant(table.astype(float))


def item_table(results, variable, shares, mixes, exports, include_aquatic, category):
    """
    One per-item production variable in thousands of its unit (kt or kha),
    largest change first; items below MIN_ITEM_CHANGE in every column are
    left out.

    Arguments:
        results (dict): output of load_results
        variable (str): e.g. "production_change" or "cropland_freed"
        shares (list[int]): percent replaced
        mixes (list[str]): substitute mixes
        exports (list[bool]): export settings
        include_aquatic (bool): whether fish is replaced too
        category (str | None): keep only items of this diet category, e.g.
            "plant_protein"; None keeps all

    Returns:
        pandas.DataFrame: values in thousands of the variable's unit.
    """
    production = results["production"]
    rows = production[
        (production["variable"] == variable) & (production["item"] != "total")
    ]
    if category is not None:
        items = results["diets"].drop_duplicates("item_code")
        codes = items.loc[items["category"] == category, "item_code"]
        rows = rows[rows["item_code"].isin(codes)]
    keys = columns(shares, mixes, exports)
    data = {}
    for mix, stop, share in keys:
        _, scenario = run_ids(share, mix, include_aquatic, stop)
        chosen = rows[rows["scenario"] == scenario]
        data[(mix, stop, share)] = chosen.groupby("item")["value"].sum() / 1e3
    table = frame(data, keys).fillna(0.0)
    table = table[(table.abs() >= MIN_ITEM_CHANGE).any(axis=1)]
    order = table.abs().max(axis=1).sort_values(ascending=False).index
    table = table.reindex(order)
    table.index.name = ITEM_LABELS.get(variable, variable)
    return significant(table)


def curve(results, mix, include_aquatic, stop_exports, variable):
    """
    One production total over all slider shares.

    Arguments:
        results (dict): output of load_results
        mix (str): substitute mix
        include_aquatic (bool): whether fish is replaced too
        stop_exports (bool): whether livestock exports stop
        variable (str): a totals column

    Returns:
        pandas.Series: value by percent replaced.
    """
    shares = range(0, 101, 5)
    ids = [run_ids(s, mix, include_aquatic, stop_exports)[1] for s in shares]
    return pd.Series(results["totals"].loc[ids, variable].values, index=shares)


def point(results, share, mix, include_aquatic, stop_exports, variable):
    """
    One production total of one run, also for shares between slider
    positions (policy levers).

    Arguments:
        results (dict): output of load_results
        share (float): percent replaced
        mix (str): substitute mix
        include_aquatic (bool): whether fish is replaced too
        stop_exports (bool): whether livestock exports stop
        variable (str): a totals column

    Returns:
        float: the value.
    """
    scenario = run_ids(share, mix, include_aquatic, stop_exports)[1]
    return results["totals"].loc[scenario, variable]


def label_ends(ax, ends, x=100):
    """
    Labels lines at their right end, moving labels apart so they don't
    overlap.

    Arguments:
        ax (matplotlib.axes.Axes): the axes
        ends (list[tuple[float, str, str]]): end value, label and color
        x (float): where the lines end

    Returns:
        None
    """
    low, high = ax.get_ylim()
    gap = LABEL_GAP * (high - low)
    placed = []
    for value, label, color in sorted(ends):
        y = max(value, placed[-1] + gap) if placed else value
        placed.append(y)
        ax.annotate(
            label,
            (x, value),
            xytext=(x, y),
            textcoords="data",
            va="center",
            color=color,
            annotation_clip=False,
        )


def kcal_figure(results, mixes, include_aquatic, highlight=None):
    """
    Food energy per person and day against the share replaced, one line per
    mix, with the scenario's share marked.

    Arguments:
        results (dict): output of load_results
        mixes (list[str]): substitute mixes
        include_aquatic (bool): whether fish is replaced too
        highlight (int | None): percent replaced to mark

    Returns:
        matplotlib.figure.Figure: the figure.
    """
    kcal = totals(results["diets"], "kcal_per_capita_day")
    use_style()
    fig, ax = plt.subplots(figsize=(7, 4))
    shares = list(range(0, 101, 5))
    ends, gaps = [], []
    for mix in mixes:
        values = [kcal[run_ids(s, mix, include_aquatic, False)[0]] for s in shares]
        gaps += [v - values[0] for v in values]
        color = MIX_COLORS.get(mix, TEAL)
        ax.plot(shares, values, color=color)
        ends.append((values[-1], f"  {MIX_LABELS.get(mix, mix)}", color))
        if highlight is not None:
            mark = kcal[run_ids(highlight, mix, include_aquatic, False)[0]]
            ax.plot([highlight], [mark], "o", color=color)
    ax.set_xlabel("Animal protein replaced (%)")
    ax.set_ylabel("Food energy (kcal per person per day)")
    label_ends(ax, ends)
    base = kcal[run_ids(0, mixes[0], include_aquatic, False)[0]]
    if highlight is None:
        finding = f"Food energy stays within {max(map(abs, gaps)):.0f} kcal of"
    else:
        change = kcal[run_ids(highlight, mixes[0], include_aquatic, False)[0]] - base
        finding = (
            f"With {highlight} % replaced, food energy changes by {change:+.0f} kcal"
            " from"
        )
    ax.set_title(
        f"{finding} today's {base:,.0f} kcal per person and day "
        f"({country_name(results['iso3'])})",
        loc="left",
    )
    plt.close(fig)
    return fig


def area_range(values):
    """
    Writes a range of areas for a title: in Mha from 0.1 Mha up, otherwise
    in hectares (policy levers).

    Arguments:
        values (list[float]): areas (Mha)

    Returns:
        str: e.g. "19–26 Mha" or "3,220 ha".
    """
    if max(abs(v) for v in values) >= 0.1:
        low, high = f"{min(values):.3g}", f"{max(values):.3g}"
        unit = "Mha"
    else:
        low, high = (
            f"{float(f'{v * 1e6:.3g}'):,.0f}" for v in (min(values), max(values))
        )
        unit = "ha"
    return f"{low}–{high} {unit}" if low != high else f"{low} {unit}"


def land_figure(results, mixes, exports, include_aquatic, highlight=None):
    """
    Cropland freed, needed and left over against the share replaced: one
    panel per export setting, solid lines for the first mix and dashed for
    the second, with the scenario's share marked.

    Arguments:
        results (dict): output of load_results
        mixes (list[str]): substitute mixes
        exports (list[bool]): export settings
        include_aquatic (bool): whether fish is replaced too
        highlight (int | None): percent replaced to mark

    Returns:
        matplotlib.figure.Figure: the figure.
    """
    use_style()
    fig, axes = plt.subplots(
        1, len(exports), figsize=(5 * len(exports) + 1.5, 4), sharey=True, squeeze=False
    )
    left = []
    for ax, stop in zip(axes[0], exports):
        ends = []
        for mix, style in zip(mixes, ["-", "--"]):
            for variable, label, color in LAND_LINES:
                values = curve(results, mix, include_aquatic, stop, variable) / 1e6
                ax.plot(values.index, values.values, style, color=color)
                if mix == mixes[0]:
                    ends.append((values.iloc[-1], f"  {label}", color))
                share = 100 if highlight is None else highlight
                value = point(results, share, mix, include_aquatic, stop, variable)
                if variable == "cropland_left_over":
                    left.append(value / 1e6)
                if highlight is not None:
                    ax.plot([highlight], [value / 1e6], "o", color=color)
        label_ends(ax, ends)
        ax.set_title(f"Livestock {EXPORT_LABELS[stop]}", loc="left", fontsize=10)
        ax.set_xlabel("Animal protein replaced (%)")
    axes[0][0].set_ylabel("Cropland (Mha)")
    share = "all" if highlight is None else f"{highlight} % of"
    fig.suptitle(
        f"Replacing {share} animal protein leaves {area_range(left)} "
        f"of cropland beyond the substitutes ({country_name(results['iso3'])})",
        x=0.01,
        ha="left",
        color=CHARCOAL,
    )
    if len(mixes) > 1:
        fig.text(
            0.01,
            -0.02,
            f"Solid: {MIX_LABELS.get(mixes[0])}; dashed: {MIX_LABELS.get(mixes[1])}",
            color=MUTED,
            fontsize=8,
        )
    plt.close(fig)
    return fig


def header(title, description, include_aquatic, iso3):
    """
    The notebook's heading as Markdown.

    Arguments:
        title (str): scenario name
        description (str): one sentence on the scenario
        include_aquatic (bool): whether fish is replaced too
        iso3 (str): the country

    Returns:
        IPython.display.Markdown: the heading.
    """
    fish = "including" if include_aquatic else "not including"
    return Markdown(
        f"# {title}: {country_name(iso3)}\n\n{description}\n\n"
        f"Animal protein is replaced {fish} fish and seafood."
    )


def notebook_name(iso3, name):
    """
    The file name of a generated notebook, in Camel Case With Spaces.

    Arguments:
        iso3 (str): the country
        name (str): the scenario's readable name

    Returns:
        str: e.g. "USA Half Replaced.ipynb".
    """
    words = re.sub(r"[^\w\s-]", "", name).split()
    return f"{iso3} " + " ".join(w[:1].upper() + w[1:] for w in words) + ".ipynb"


def scenario_parameters(iso3, row):
    """
    Parameters of one named scenario's notebook.

    Arguments:
        iso3 (str): the country
        row: a scenarios.csv row with a share (levers resolved)

    Returns:
        dict: papermill parameters.
    """
    share = round(100 * row.share, ID_DECIMALS)
    if share == round(share):
        share = round(share)
    return {
        "iso3": iso3,
        "title": row.name,
        "description": row.description,
        "shares": sorted({0, share}),
        "mixes": [row.mix],
        "exports": [bool(row.stop_livestock_exports)],
        "include_aquatic": bool(row.include_aquatic),
        "highlight": share,
    }


def notebook_jobs(iso3, tables):
    """
    Lists the notebooks to generate, one per named scenario of the country
    that has a share (share scenarios and resolved policy levers). Guideline
    diets are skipped until the model runs them (step 6).

    Arguments:
        iso3 (str): the country
        tables (dict[str, pandas.DataFrame]): output of diet.country_tables

    Returns:
        list[tuple[str, dict]]: file name and parameters per notebook.
    """
    jobs = []
    for row in named_scenarios(tables, iso3).itertuples():
        if pd.isna(row.share):
            print(f"Skipped {row.id}: {row.type} scenarios run from step 6")
            continue
        jobs.append((notebook_name(iso3, row.name), scenario_parameters(iso3, row)))
    return jobs


def generate(iso3, jobs, folder=OUTPUT):
    """
    Runs the template once per job and removes notebooks of scenarios that
    no longer exist.

    Arguments:
        iso3 (str): the country
        jobs (list[tuple[str, dict]]): output of notebook_jobs
        folder (pathlib.Path): where to write the notebooks

    Returns:
        list[pathlib.Path]: the notebooks written.
    """
    import papermill

    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob(f"{iso3} *.ipynb"):
        old.unlink()
    paths = []
    for name, parameters in jobs:
        path = folder / name
        papermill.execute_notebook(
            str(TEMPLATE),
            str(path),
            parameters=parameters,
            cwd=str(REPO_ROOT),
            kernel_name="python3",
            progress_bar=False,
        )
        paths.append(path)
    return paths


def main(iso3="USA"):
    """
    Generates the scenario notebooks for one country and prints their sizes.

    Arguments:
        iso3 (str): the country

    Returns:
        list[pathlib.Path]: the notebooks written.
    """
    tables = country_tables(load_baseline(iso3))
    paths = generate(iso3, notebook_jobs(iso3, tables))
    if not paths:
        print("No named scenarios with a share for this country: no notebooks")
    for path in paths:
        print(
            f"Wrote {path.relative_to(REPO_ROOT)} ({path.stat().st_size / 1e3:.0f} kB)"
        )
    return paths


if __name__ == "__main__":
    main(*sys.argv[1:])
