"""
Turns diet scenarios into new food demand per FAOSTAT food balance item.

A share scenario removes share s of the protein people get from animal foods
(land animals, and aquatic foods if the row says so) and adds the same protein
from a substitute mix (D1, D2). Animal items shrink in proportion; the added
protein is spread over the mix's groups by the mix's protein shares, and
within a group over its items by their current protein. Protein becomes food
tonnes with each item's own protein per tonne from the food balance, so the
tonnes stay in FAOSTAT's units (e.g. tree nuts in shell). Calories follow the
food tonnes and are reported, not held constant.

Usage:
    uv run python src/diet.py [ISO3]
"""

import sys

import pandas as pd
from matplotlib import pyplot as plt

from src.baseline import group_crop_series, load_area, load_crops, load_groups
from src.config import (
    DATA_PROCESSED,
    FIGURES,
    get_value,
    load_config,
    load_parameters,
    print_assumptions,
)
from src.plot_style import TEAL, TERRACOTTA, save_figure, use_style
from src.scenarios import CURRENT_MIX, load_scenarios, model_runs, resolve_levers
from src.trade_network import country_name, load_production

ANIMAL = ["land_animal"]
AQUATIC = "aquatic"
MIX_CATEGORY = "plant_protein"
QUANTITIES = ["food", "protein_per_capita_day", "kcal_per_capita_day"]
UNITS = {"food": "t", "protein_per_capita_day": "g/cap/d"}
UNITS |= {"kcal_per_capita_day": "kcal/cap/d"}
DAYS = 365
GRAMS_PER_TONNE = 1e6
MIN_PROTEIN = "min_protein_for_item_density"
PROTEIN_CONTENT = "protein_content_{group}"
CAPPED_GROUPS = "capped_substitute_groups"
PEAK_AREA = "historic_peak_area_{group}_{iso3}"
CAP_TOLERANCE = 1e-12
ID_DECIMALS = 4
SCENARIO_PATTERN = r"share_(\d+(?:p\d+)?)_(.+?)(_land_only)?(_no_exports)?$"


def load_baseline(iso3):
    """
    Reads the baseline food balance written by baseline.py.

    Arguments:
        iso3 (str): the country

    Returns:
        pandas.DataFrame: the tidy baseline table.
    """
    return pd.read_csv(DATA_PROCESSED / f"baseline_{iso3}.csv")


def item_table(baseline):
    """
    Puts food, protein and kcal of every item side by side.

    Arguments:
        baseline (pandas.DataFrame): output of load_baseline

    Returns:
        pandas.DataFrame: index item_code; columns item, group, category,
            food, protein_per_capita_day, kcal_per_capita_day (missing = 0).
    """
    rows = baseline[baseline["variable"].isin(QUANTITIES)].dropna(subset="item_code")
    rows = rows.astype({"item_code": int})
    wide = rows.pivot_table(
        index=["item_code", "item", "group", "category"],
        columns="variable",
        values="value",
        aggfunc="sum",
        fill_value=0.0,
    )
    wide = wide.reindex(columns=QUANTITIES, fill_value=0.0)
    return wide.reset_index(["item", "group", "category"]).rename_axis(columns=None)


def population(baseline):
    """
    Returns the population of the baseline.

    Arguments:
        baseline (pandas.DataFrame): output of load_baseline

    Returns:
        float: persons.
    """
    return baseline.loc[baseline["variable"] == "population", "value"].iat[0]


def protein_tonnes(grams_per_day, persons):
    """
    Converts protein per person and day into tonnes per year.

    Arguments:
        grams_per_day (float | pandas.Series): g per person per day
        persons (float): population

    Returns:
        float | pandas.Series: tonnes per year.
    """
    return grams_per_day * persons * DAYS / GRAMS_PER_TONNE


def protein_density(items, persons, min_protein, group_content):
    """
    Protein per tonne of food for every substitute item. Uses the item's own
    food balance ratio where its protein supply is large enough for FAOSTAT's
    rounding (0.01 g) not to matter, otherwise the group's protein content if
    parameters.yaml has one, otherwise the item's own ratio after all.

    Arguments:
        items (pandas.DataFrame): output of item_table
        persons (float): population
        min_protein (float): smallest protein supply that gives a reliable
            ratio (g/cap/d)
        group_content (dict[str, float]): group to protein content (g/100 g)

    Returns:
        pandas.Series: t protein per t food, by item_code, substitute items.
    """
    mix = items[items["category"] == MIX_CATEGORY]
    protein = protein_tonnes(mix["protein_per_capita_day"], persons)
    own = protein / mix["food"].where(mix["food"] > 0)
    fallback = (mix["group"].map(group_content) / 100).fillna(own)
    reliable = mix["protein_per_capita_day"] >= min_protein
    return own.where(reliable, fallback)


def guideline_shares(mixes, mix, group_content):
    """
    Converts a guideline mix's grams per day into protein shares.

    Arguments:
        mixes (pandas.DataFrame): substitute_mixes.csv
        mix (str): the mix name
        group_content (dict[str, float]): group to protein content (g/100 g)

    Returns:
        pandas.Series: share of protein by group, summing to 1.
    """
    rows = mixes[mixes["mix"] == mix].set_index("group")["g_per_day"]
    protein = rows * rows.index.map(group_content) / 100
    return protein / protein.sum()


def current_shares(baseline):
    """
    Returns the current mix's protein shares computed by baseline.py.

    Arguments:
        baseline (pandas.DataFrame): output of load_baseline

    Returns:
        pandas.Series: share of protein by group, summing to 1.
    """
    rows = baseline[baseline["variable"] == "mix_share_current"]
    return rows.set_index("group")["value"]


def mix_shares(mix, baseline, mixes, group_content):
    """
    Returns the protein shares of a named mix.

    Arguments:
        mix (str): "current" or a mix in substitute_mixes.csv
        baseline (pandas.DataFrame): output of load_baseline
        mixes (pandas.DataFrame): substitute_mixes.csv
        group_content (dict[str, float]): group to protein content (g/100 g)

    Returns:
        pandas.Series: share of protein by group, summing to 1.
    """
    if mix == CURRENT_MIX:
        return current_shares(baseline)
    return guideline_shares(mixes, mix, group_content)


def within_group_weights(items):
    """
    Splits each substitute group's protein over its items by their current
    protein supply.

    Arguments:
        items (pandas.DataFrame): output of item_table

    Returns:
        pandas.Series: weight by item_code, summing to 1 within each group.
    """
    mix = items[items["category"] == MIX_CATEGORY]
    protein = mix["protein_per_capita_day"]
    totals = protein.groupby(mix["group"]).transform("sum")
    if (totals <= 0).any():
        empty = sorted(set(mix.loc[totals <= 0, "group"]))
        raise ValueError(f"No current protein supply to split groups: {empty}")
    return protein / totals


def replaced_categories(include_aquatic):
    """
    Lists the categories whose protein the scenario replaces.

    Arguments:
        include_aquatic (bool): whether fish and seafood are replaced too

    Returns:
        list[str]: the categories.
    """
    return ANIMAL + [AQUATIC] if include_aquatic else ANIMAL


def allocate(total, shares, caps):
    """
    Splits protein over the mix groups by their shares, with no group above
    its cap; protein above a cap goes to the groups with room, by their
    shares (D11).

    Arguments:
        total (float): protein to add (g/cap/d)
        shares (pandas.Series): protein share by group, summing to 1
        caps (pandas.Series): most protein a capped group may get (g/cap/d)

    Returns:
        pandas.Series: protein by group (g/cap/d), summing to total.
    """
    limit = caps.reindex(shares.index).fillna(float("inf"))
    allocation = total * shares
    while True:
        excess = (allocation - limit).clip(lower=0)
        if excess.sum() <= CAP_TOLERANCE * max(total, 1):
            return allocation
        allocation = allocation.clip(upper=limit)
        room = (allocation < limit - CAP_TOLERANCE) & (shares > 0)
        if not room.any():
            raise ValueError("Every substitute group is at its cap")
        weights = shares[room] / shares[room].sum()
        allocation[room] += excess.sum() * weights


def added_protein(items, share, include_aquatic, shares, caps):
    """
    Protein added per substitute item: the protein removed from animal foods,
    split over the groups by mix share within their caps, then over each
    group's items by within-group weight.

    Arguments:
        items (pandas.DataFrame): output of item_table
        share (float): fraction of animal protein replaced, 0 to 1
        include_aquatic (bool): whether fish and seafood are replaced too
        shares (pandas.Series): protein share by group of the mix
        caps (pandas.Series): most protein a capped group may get (g/cap/d)

    Returns:
        pandas.Series: g/cap/d by item_code, substitute items only.
    """
    animal = items["category"].isin(replaced_categories(include_aquatic))
    removed = share * items.loc[animal, "protein_per_capita_day"].sum()
    by_group = allocate(removed, shares, caps)
    mix = items[items["category"] == MIX_CATEGORY]
    return mix["group"].map(by_group).fillna(0) * within_group_weights(items)


def protein_caps(items, density, persons, food_caps):
    """
    Converts the extra food each capped group may get into protein, with the
    group's items in their within-group proportions.

    Arguments:
        items (pandas.DataFrame): output of item_table
        density (pandas.Series): t protein per t food, substitute items
        persons (float): population
        food_caps (pandas.Series): extra food allowed by group (t/yr)

    Returns:
        pandas.Series: most protein by group (g/cap/d).
    """
    mix = items[items["category"] == MIX_CATEGORY]
    food_per_protein = (within_group_weights(items) / density).groupby(mix["group"])
    tonnes = food_caps / food_per_protein.sum().reindex(food_caps.index)
    return tonnes * GRAMS_PER_TONNE / (persons * DAYS)


def scenario_items(items, share, include_aquatic, shares, density, persons, caps):
    """
    Computes food, protein and kcal per item under one share scenario.

    Arguments:
        items (pandas.DataFrame): output of item_table
        share (float): fraction of animal protein replaced, 0 to 1
        include_aquatic (bool): whether fish and seafood are replaced too
        shares (pandas.Series): protein share by group of the mix
        density (pandas.Series): t protein per t food, substitute items
        persons (float): population
        caps (pandas.Series): most protein a capped group may get (g/cap/d)

    Returns:
        pandas.DataFrame: items with food, protein and kcal changed.
    """
    result = items.copy()
    animal = result["category"].isin(replaced_categories(include_aquatic))
    result.loc[animal, QUANTITIES] *= 1 - share
    extra = added_protein(items, share, include_aquatic, shares, caps)
    extra_food = (protein_tonnes(extra, persons) / density).where(extra > 0, 0.0)
    old_food = items.loc[extra.index, "food"]
    kcal_per_food = items.loc[extra.index, "kcal_per_capita_day"] / old_food
    kcal_per_food = kcal_per_food.where(old_food > 0, 0.0)
    result.loc[extra.index, "food"] += extra_food
    result.loc[extra.index, "protein_per_capita_day"] += extra
    result.loc[extra.index, "kcal_per_capita_day"] += kcal_per_food * extra_food
    return result


def share_key(share):
    """
    Writes a share as the percent part of a scenario id: three digits for
    whole percents ("005"), otherwise four decimals with "p" for the point
    ("0p0350"), for policy levers far below 1 %.

    Arguments:
        share (float): fraction replaced

    Returns:
        str: the key.
    """
    percent = round(100 * share, ID_DECIMALS)
    if percent == round(percent):
        return f"{round(percent):03d}"
    return f"{percent:.{ID_DECIMALS}f}".replace(".", "p")


def key_percent(key):
    """
    Reads the percent back from the share part of a scenario id.

    Arguments:
        key (str): e.g. "005" or "0p0246"

    Returns:
        float: percent replaced.
    """
    return float(key.replace("p", "."))


def scenario_id(share, mix, include_aquatic):
    """
    Names a diet scenario, e.g. "share_050_current".

    Arguments:
        share (float): fraction replaced
        mix (str): the mix
        include_aquatic (bool): whether fish is replaced too

    Returns:
        str: the scenario id.
    """
    land_only = "" if include_aquatic else "_land_only"
    return f"share_{share_key(share)}_{mix}{land_only}"


def animal_protein_per_year(baseline, include_aquatic):
    """
    The country's yearly supply of the animal protein a scenario replaces.

    Arguments:
        baseline (pandas.DataFrame): output of load_baseline
        include_aquatic (bool): whether fish and seafood count

    Returns:
        float: g per year.
    """
    rows = baseline[
        (baseline["variable"] == "protein_per_capita_day")
        & baseline["category"].isin(replaced_categories(include_aquatic))
    ]
    return rows["value"].sum() * population(baseline) * DAYS


def country_tables(baseline):
    """
    Loads the scenario tables with every policy lever turned into its
    national-equivalent share.

    Arguments:
        baseline (pandas.DataFrame): output of load_baseline

    Returns:
        dict[str, pandas.DataFrame]: output of load_scenarios, levers resolved.
    """
    supply = {flag: animal_protein_per_year(baseline, flag) for flag in (True, False)}
    return resolve_levers(load_scenarios(), supply)


def to_long(result, iso3, scenario):
    """
    Turns one scenario's item table into the tidy output format.

    Arguments:
        result (pandas.DataFrame): output of scenario_items
        iso3 (str): the country
        scenario (str): the scenario id

    Returns:
        pandas.DataFrame: country, scenario, item, item_code, group, category,
            variable, unit, value.
    """
    long = result.reset_index().melt(
        id_vars=["item_code", "item", "group", "category"],
        value_vars=QUANTITIES,
        var_name="variable",
    )
    long = long.assign(
        country=iso3, scenario=scenario, unit=long["variable"].map(UNITS)
    )
    columns = ["country", "scenario", "item", "item_code", "group", "category"]
    return long[[*columns, "variable", "unit", "value"]]


def sweep_diets(iso3, baseline, tables, parameters, food_caps):
    """
    Runs every diet the model needs: the slider positions and the named
    share scenarios (runs differing only in livestock exports share one
    diet).

    Arguments:
        iso3 (str): the country
        baseline (pandas.DataFrame): output of load_baseline
        tables (dict[str, pandas.DataFrame]): output of load_scenarios
        parameters (dict): output of load_parameters
        food_caps (pandas.Series): extra food allowed by capped group (t/yr)

    Returns:
        pandas.DataFrame: the tidy diet table for all runs.
    """
    items = item_table(baseline)
    persons = population(baseline)
    content = group_contents(items, parameters)
    density = protein_density(
        items, persons, get_value(parameters, MIN_PROTEIN), content
    )
    caps = protein_caps(items, density, persons, food_caps)
    frames = []
    diets = model_runs(tables, iso3).drop_duplicates(
        ["share", "include_aquatic", "mix"]
    )
    for row in diets.itertuples():
        shares = mix_shares(row.mix, baseline, tables["substitute_mixes"], content)
        result = scenario_items(
            items, row.share, row.include_aquatic, shares, density, persons, caps
        )
        scenario = scenario_id(row.share, row.mix, row.include_aquatic)
        frames.append(to_long(result, iso3, scenario))
    return pd.concat(frames, ignore_index=True)


def peak_area(area_by_year, iso3, group, parameters):
    """
    The largest harvested area on record: FAOSTAT's series, or an earlier
    record from parameters.yaml if larger.

    Arguments:
        area_by_year (pandas.Series): the group's area by year (ha)
        iso3 (str): the country
        group (str): the substitute group
        parameters (dict): output of load_parameters

    Returns:
        float: ha.
    """
    name = PEAK_AREA.format(group=group, iso3=iso3)
    earlier = get_value(parameters, name) if name in parameters else 0.0
    return max(area_by_year.max(), earlier)


def extra_food_cap(area_by_year, production_by_year, peak, years):
    """
    Extra food a capped group may supply: the room up to its peak area at
    base-year yield. Grown domestically (D3), so extra food = extra harvest.

    Arguments:
        area_by_year (pandas.Series): area by year (ha)
        production_by_year (pandas.Series): production by year (t)
        peak (float): peak area (ha)
        years (list[int]): the base years

    Returns:
        float: t per year, at least 0.
    """
    area = area_by_year.reindex(years, fill_value=0).mean()
    production = production_by_year.reindex(years, fill_value=0).mean()
    return max(peak - area, 0.0) * production / area


def extra_food_caps(iso3, parameters, years):
    """
    Computes the extra food allowed for every capped substitute group.

    Arguments:
        iso3 (str): the country
        parameters (dict): output of load_parameters
        years (list[int]): the base years

    Returns:
        pandas.Series: t per year by group.
    """
    area, production = load_area(), load_production()
    crops, groups = load_crops(), load_groups()
    caps = {}
    for group in get_value(parameters, CAPPED_GROUPS):
        series = [
            group_crop_series(f, iso3, crops, groups, group) for f in (area, production)
        ]
        peak = peak_area(series[0], iso3, group, parameters)
        caps[group] = extra_food_cap(series[0], series[1], peak, years)
    return pd.Series(caps, dtype=float)


def group_contents(items, parameters):
    """
    Reads the protein content of every substitute group from parameters.yaml.
    Groups without an entry (e.g. seeds) get none and must not need one.

    Arguments:
        items (pandas.DataFrame): output of item_table
        parameters (dict): output of load_parameters

    Returns:
        dict[str, float]: group to g protein per 100 g.
    """
    groups = set(items.loc[items["category"] == MIX_CATEGORY, "group"])
    names = {group: PROTEIN_CONTENT.format(group=group) for group in groups}
    return {g: get_value(parameters, n) for g, n in names.items() if n in parameters}


def totals(diets, variable):
    """
    Sums one variable over all items per scenario.

    Arguments:
        diets (pandas.DataFrame): output of sweep_diets
        variable (str): e.g. "kcal_per_capita_day"

    Returns:
        pandas.Series: total by scenario.
    """
    rows = diets[diets["variable"] == variable]
    return rows.groupby("scenario", sort=False)["value"].sum()


def print_summary(diets, items):
    """
    Prints the checks: protein is unchanged in every scenario, the zero
    scenario equals the baseline, and the calorie and food changes.

    Arguments:
        diets (pandas.DataFrame): output of sweep_diets
        items (pandas.DataFrame): output of item_table

    Returns:
        None
    """
    protein = totals(diets, "protein_per_capita_day")
    base_protein = items["protein_per_capita_day"].sum()
    print(f"Scenarios: {diets['scenario'].nunique()}")
    gap = (protein - base_protein).abs().max()
    print(f"Largest protein change vs baseline: {gap:.2e} g/cap/d")
    kcal = totals(diets, "kcal_per_capita_day")
    food = diets[(diets["variable"] == "food") & (diets["category"] == MIX_CATEGORY)]
    mix_food = food.groupby(["scenario", "group"], sort=False)["value"].sum().unstack()
    picks = [
        s for s in kcal.index if s.startswith(("share_000", "share_050", "share_100"))
    ]
    print(
        f"\nBaseline kcal {items['kcal_per_capita_day'].sum():.0f} per person and day"
    )
    print("kcal per person and day by scenario:")
    print(kcal[picks].round(0).to_string())
    print("\nSubstitute food (Mt/yr):")
    print((mix_food.loc[picks] / 1e6).round(2).to_string())


def plot_sweep(diets, items, iso3):
    """
    Draws the check figure: food energy per person and day against the share
    replaced, one line per mix.

    Arguments:
        diets (pandas.DataFrame): output of sweep_diets
        items (pandas.DataFrame): output of item_table
        iso3 (str): the country

    Returns:
        list[pathlib.Path]: the PNG and SVG written to results/figures/checks/.
    """
    kcal = totals(diets, "kcal_per_capita_day").reset_index()
    parts = kcal["scenario"].str.extract(SCENARIO_PATTERN)
    kcal = kcal.assign(share=parts[0].map(key_percent), mix=parts[1])
    kcal = kcal[parts[2].isna().values].sort_values("share")
    use_style()
    fig, ax = plt.subplots(figsize=(7, 4.5))
    labels = {"current": "Current plant protein foods", "eat_lancet": "EAT-Lancet mix"}
    for (mix, rows), color in zip(kcal.groupby("mix"), [TEAL, TERRACOTTA]):
        ax.plot(rows["share"], rows["value"], color=color)
        last = rows.iloc[-1]
        ax.annotate(
            labels.get(mix, mix),
            (last["share"], last["value"]),
            xytext=(4, 0),
            textcoords="offset points",
            va="center",
            color=color,
        )
    ax.set_xlabel("Animal protein replaced (%)")
    ax.set_ylabel("Food energy (kcal per person per day)")
    base = items["kcal_per_capita_day"].sum()
    gap = (kcal["value"] - base).abs().max()
    ax.set_title(
        f"Food energy stays within {gap:.0f} kcal of today's {base:,.0f} kcal "
        f"per person and day ({country_name(iso3)})",
        loc="left",
    )
    return save_figure(fig, f"diet_kcal_{iso3}", FIGURES / "checks")


def print_levers(tables, iso3):
    """
    Prints the national-equivalent share of each of the country's policy
    levers.

    Arguments:
        tables (dict[str, pandas.DataFrame]): output of country_tables
        iso3 (str): the country

    Returns:
        None
    """
    named = tables["scenarios"]
    levers = named[(named["country"] == iso3) & (named["type"] == "policy_lever")]
    for row in levers.itertuples():
        print(f"Policy lever {row.id}: {100 * row.share:.4f} % of animal protein")


def main(iso3="USA"):
    """
    Writes the diet of every sweep scenario and prints its checks.

    Arguments:
        iso3 (str): the country

    Returns:
        pathlib.Path: the CSV written to data/processed/.
    """
    baseline = load_baseline(iso3)
    parameters = load_parameters()
    years = load_config("countries")[iso3]["base_years"]
    food_caps = extra_food_caps(iso3, parameters, years)
    print(
        "Extra food allowed by peak area (Mt/yr):", (food_caps / 1e6).round(2).to_dict()
    )
    tables = country_tables(baseline)
    print_levers(tables, iso3)
    diets = sweep_diets(iso3, baseline, tables, parameters, food_caps)
    path = DATA_PROCESSED / f"diet_{iso3}.csv"
    diets.to_csv(path, index=False)
    print(f"Wrote {len(diets)} rows to {path}")
    items = item_table(baseline)
    print_summary(diets, items)
    print_assumptions(parameters, [CAPPED_GROUPS, MIN_PROTEIN])
    print("Figure:", plot_sweep(diets, items, iso3)[0])
    return path


if __name__ == "__main__":
    main(*sys.argv[1:])
