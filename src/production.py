"""
Turns the diet scenarios into changes in production, imports and land.

Animal products: domestic production and imports fall with food demand in
proportion to their current shares of supply; exports stay (D4). Feed falls
by one overall fraction, the protein-weighted fall in domestic land-animal
production (P3), split between domestic production and imports the same way
(P4). Less feed frees cropland: crops grown as feed at their domestic yield,
oilseed meals through a value share of their parent oilseed's land,
processing leftovers not at all (P1, P2). Hay land and grassland fall with
ruminant production (P5). The substitutes are grown at home (D3) at domestic
yield on freed cropland; what is left over leaves production (D5).

Usage:
    uv run python src/production.py [ISO3]
"""

import sys
import zipfile

import pandas as pd
from matplotlib import pyplot as plt

from src.baseline import load_area, load_crops
from src.commodity_tree import load_tree
from src.config import (
    DATA_PROCESSED,
    DATA_RAW,
    FIGURES,
    get_value,
    load_config,
    load_parameters,
)
from src.diet import (
    SCENARIO_PATTERN,
    item_table,
    key_percent,
    population,
    protein_tonnes,
    scenario_id,
)
from src.plot_style import (
    CONTEXT_GREY,
    MUTED,
    PALE_TEAL,
    TEAL,
    save_figure,
    use_style,
)
from src.scenarios import model_runs
from src.trade_network import (
    PRODUCTION_COLUMNS,
    TRADE_COLUMNS,
    country_name,
    load_cached,
    load_production,
    read_faostat_bulk,
    to_iso3,
)

LAND_ANIMAL = "land_animal"
RUMINANT_GROUPS = ["bovine_meat", "dairy", "sheep_goat_meat"]
MONOGASTRIC_GROUPS = ["pig_meat", "poultry_meat", "eggs"]
MIX_CATEGORY = "plant_protein"
OILSEED_CPC = "014"
MEAL_PREFIX = "Cake of"
OIL_WORD = "oil"
PASTURE_ITEM = "Permanent meadows and pastures"
HAY_AREA = "hay_area_{iso3}"
NO_EXPORTS = "_no_exports"
NON_FOOD_USES = ["feed", "processing", "other_uses", "losses"]
THOUSAND = 1000
SCL_ELEMENTS = {
    "production": "Production",
    "imports": "Import quantity",
    "exports": "Export quantity",
    "feed": "Feed",
    "processed": "Processed",
}
LAND_COLUMNS = {
    "Area Code (M49)": "m49",
    "Item": "item",
    "Year": "year",
    "Value": "value",
}


def load_scl(name):
    """
    Loads one element of FAOSTAT's supply-utilization accounts (t), all
    countries and years.

    Arguments:
        name (str): a key of SCL_ELEMENTS, e.g. "feed"

    Returns:
        pandas.DataFrame: columns country, item_code, item, year, value.
    """
    path = DATA_RAW / load_config("sources")["fao_scl"]["file"]

    def build():
        frame = read_faostat_bulk(path, PRODUCTION_COLUMNS, SCL_ELEMENTS[name])
        return to_iso3(frame, {"m49": "country"})

    return load_cached(f"faostat_scl_{name}", build)


def load_export_values():
    """
    Loads FAOSTAT bilateral export values (1000 USD), all years.

    Returns:
        pandas.DataFrame: columns exporter, importer, item_code, item, year,
            value.
    """
    path = DATA_RAW / load_config("sources")["fao_tm"]["file"]

    def build():
        frame = read_faostat_bulk(path, TRADE_COLUMNS, "Export value", "1000 USD")
        columns = {"exporter_m49": "exporter", "importer_m49": "importer"}
        return to_iso3(frame, columns)

    return load_cached("faostat_tm_export_values", build)


def load_pasture(iso3, years):
    """
    Reads the country's permanent meadows and pastures (ha), base-year mean.

    Arguments:
        iso3 (str): the country
        years (list[int]): the base years

    Returns:
        float: ha.
    """
    path = DATA_RAW / load_config("sources")["fao_rl"]["file"]
    frame = read_faostat_bulk(path, LAND_COLUMNS, "Area", "1000 ha")
    frame = to_iso3(frame, {"m49": "country"})
    rows = frame[(frame["country"] == iso3) & (frame["item"] == PASTURE_ITEM)]
    return base_mean(rows.set_index("year")["value"], years) * THOUSAND


def load_cpc():
    """
    Reads the CPC code of every FAOSTAT crop and livestock item.

    Returns:
        pandas.Series: CPC code (str, without the leading quote) by item code.
    """
    path = DATA_RAW / load_config("sources")["fao_qcl"]["file"]
    member = path.name.replace("All_Data_(Normalized).zip", "ItemCodes.csv")
    with zipfile.ZipFile(path) as archive, archive.open(member) as file:
        codes = pd.read_csv(file, dtype=str, encoding="latin-1")
    codes = codes[codes["Item Code"].str.isdigit()]
    cpc = codes["CPC Code"].str.lstrip("'")
    return pd.Series(cpc.values, index=codes["Item Code"].astype(int))


def base_mean(series, years):
    """
    Averages a yearly series over the base years, missing years as zero.

    Arguments:
        series (pandas.Series): value by year
        years (list[int]): the base years

    Returns:
        float: the mean.
    """
    return series.groupby(level=0).sum().reindex(years, fill_value=0).mean()


def country_means(frame, iso3, years):
    """
    Averages a FAOSTAT table per item over the base years for one country.

    Arguments:
        frame (pandas.DataFrame): country, item_code, item, year, value
        iso3 (str): the country
        years (list[int]): the base years

    Returns:
        pandas.Series: mean value by item_code.
    """
    rows = frame[(frame["country"] == iso3) & frame["year"].isin(years)]
    return rows.groupby("item_code")["value"].sum() / len(years)


def domestic_share(production, imports):
    """
    Share of domestic supply (production plus imports) that is produced at
    home; used to split a fall in use between production and imports (D4, P4).

    Arguments:
        production (pandas.Series): production by item
        imports (pandas.Series): imports by item

    Returns:
        pandas.Series: share 0 to 1 by item (0 where both are zero).
    """
    production, imports = production.align(imports, fill_value=0)
    supply = production + imports
    return (production / supply.where(supply > 0)).fillna(0)


def animal_changes(base, scenario, balance, stop_exports):
    """
    Change in production and imports of each land-animal item. Every domestic
    use (food, feed, processing, other uses, losses) falls by the share food
    falls (P7); the change is split by current supply shares (D4); if exports
    stop, domestic production falls by the exports too (P10). Production
    never falls below zero (FAOSTAT's stock changes and residuals can make
    uses plus exports exceed production slightly).

    Arguments:
        base (pandas.DataFrame): item_table of the baseline
        scenario (pandas.DataFrame): item_table of the scenario
        balance (pandas.DataFrame): production, imports, exports, non_food
            by item_code
        stop_exports (bool): whether livestock exports stop

    Returns:
        pandas.DataFrame: production and imports change (t) by item_code.
    """
    animal = base.index[base["category"] == LAND_ANIMAL]
    before = base.loc[animal, "food"]
    after = scenario.loc[animal, "food"]
    overall = after.sum() / before.sum()
    ratio = (after / before.where(before > 0)).fillna(overall)
    uses = before + balance["non_food"].reindex(animal, fill_value=0)
    change = uses * (ratio - 1)
    share = domestic_share(balance["production"], balance["imports"])
    share = share.reindex(animal, fill_value=0)
    production = change * share
    if stop_exports:
        production -= balance["exports"].reindex(animal, fill_value=0)
    production = production.clip(
        lower=-balance["production"].reindex(animal, fill_value=0)
    )
    return pd.DataFrame({"production": production, "imports": change * (1 - share)})


def protein_fall(base, persons, production, change, groups):
    """
    Protein-weighted fraction by which domestic production of the given
    groups falls (P3, P5).

    Arguments:
        base (pandas.DataFrame): item_table of the baseline
        persons (float): population
        production (pandas.Series): baseline production by item_code
        change (pandas.Series): production change by item_code
        groups (list[str]): the food groups to include

    Returns:
        float: 0 to 1.
    """
    items = base.index[base["group"].isin(groups)]
    protein = protein_tonnes(base.loc[items, "protein_per_capita_day"], persons)
    food = base.loc[items, "food"]
    density = (protein / food.where(food > 0)).fillna(0)
    before = (production.reindex(items, fill_value=0) * density).sum()
    after = (change.reindex(items, fill_value=0) * density).sum()
    return -after / before if before > 0 else 0.0


def yields(iso3, years, area, production):
    """
    Domestic yield of every crop with harvested area in the base years.

    Arguments:
        iso3 (str): the country
        years (list[int]): the base years
        area (pandas.DataFrame): output of load_area
        production (pandas.DataFrame): output of load_production

    Returns:
        pandas.Series: t per ha by crop item_code.
    """
    hectares = country_means(area, iso3, years)
    tonnes = country_means(production, iso3, years).reindex(hectares.index)
    return (tonnes / hectares.where(hectares > 0)).dropna()


def item_yields(crop_yields, crops, production_means, area_means):
    """
    Yield of every food balance item from its crops (total production over
    total area).

    Arguments:
        crop_yields (pandas.Series): output of yields (unused crops ignored)
        crops (pandas.DataFrame): output of load_crops
        production_means (pandas.Series): base-year production by crop
        area_means (pandas.Series): base-year area by crop

    Returns:
        pandas.Series: t per ha by food balance item code.
    """
    links = crops[crops["crop_code"].isin(crop_yields.index)]
    tonnes = links["crop_code"].map(production_means).groupby(links["fbs_code"]).sum()
    hectares = links["crop_code"].map(area_means).groupby(links["fbs_code"]).sum()
    return tonnes / hectares


def oil_sibling(tree, parent):
    """
    Finds the oil made from the same parent as a meal, e.g. soybean oil for
    soybean cake.

    Arguments:
        tree (pandas.DataFrame): output of load_tree
        parent (int): the parent crop code

    Returns:
        int | None: the oil's item code, or None.
    """
    children = tree[(tree["parent_code"] == parent)]
    oils = children[children["item"].str.contains(OIL_WORD, case=False)]
    return int(oils["item_code"].iat[0]) if len(oils) else None


def unit_values(values, quantities, years):
    """
    World export unit value of every item over the base years (P2).

    Arguments:
        values (pandas.DataFrame): output of load_export_values
        quantities (pandas.DataFrame): output of trade_network.load_exports
        years (list[int]): the base years

    Returns:
        pandas.Series: USD per t by item_code.
    """
    usd = values[values["year"].isin(years)].groupby("item_code")["value"].sum()
    tonnes = quantities[quantities["year"].isin(years)]
    tonnes = tonnes.groupby("item_code")["value"].sum()
    return (usd * THOUSAND / tonnes.where(tonnes > 0)).dropna()


def meal_land(meal, parent, oil, extraction, prices, crop_yields):
    """
    Land behind one tonne of meal: the parent's land per tonne crushed times
    the meal's share of the value of the products (P1, P2).

    Arguments:
        meal (int): the meal's item code
        parent (int): the parent oilseed's item code
        oil (int): the oil's item code
        extraction (pandas.Series): t product per t parent processed, by item
        prices (pandas.Series): USD per t by item (missing: split by mass)
        crop_yields (pandas.Series): t per ha by crop

    Returns:
        float: ha per t of meal.
    """
    if meal in prices.index and oil in prices.index:
        meal_value = extraction[meal] * prices[meal]
        oil_value = extraction[oil] * prices[oil]
    else:
        print(f"No world price for {meal} or {oil}: meal land split by mass")
        meal_value, oil_value = extraction[meal], extraction[oil]
    share = meal_value / (meal_value + oil_value)
    return share / extraction[meal] / crop_yields[parent]


def classify_feed(feed_items, tree, cpc, crop_yields):
    """
    Sorts feed items into crops grown as feed, oilseed meals and processing
    leftovers (P1).

    Arguments:
        feed_items (pandas.Index): item codes used as feed
        tree (pandas.DataFrame): output of load_tree
        cpc (pandas.Series): output of load_cpc
        crop_yields (pandas.Series): output of yields

    Returns:
        pandas.DataFrame: by item_code: kind ("crop", "meal", "leftover"),
            parent (meal parent or NA), oil (meal's oil or NA).
    """
    parents = tree.drop_duplicates("item_code").set_index("item_code")
    rows = []
    for code in feed_items:
        kind, parent, oil = "leftover", pd.NA, pd.NA
        if code in crop_yields.index and code not in parents.index:
            kind = "crop"
        elif code in parents.index:
            name = parents.loc[code, "item"]
            candidate = int(parents.loc[code, "parent_code"])
            oilseed = str(cpc.get(candidate, "")).startswith(OILSEED_CPC)
            sibling = oil_sibling(tree, candidate)
            if name.startswith(MEAL_PREFIX) and oilseed and sibling is not None:
                if candidate in crop_yields.index:
                    kind, parent, oil = "meal", candidate, sibling
        rows.append({"item_code": code, "kind": kind, "parent": parent, "oil": oil})
    return pd.DataFrame(rows).set_index("item_code")


def extraction_rates(iso3, years, scl):
    """
    Tonnes of each product per tonne of parent processed, from the country's
    supply-utilization accounts, or the world's where the country crushes
    nothing.

    Arguments:
        iso3 (str): the country
        years (list[int]): the base years
        scl (dict[str, pandas.DataFrame]): SCL tables by element name

    Returns:
        callable: (product, parent) -> t product per t parent.
    """

    def rate(frame_iso):
        production = country_means(scl["production"], frame_iso, years)
        processed = country_means(scl["processed"], frame_iso, years)
        return production, processed

    country = rate(iso3)
    world_rows = {
        name: scl[name].assign(country="WLD") for name in ["production", "processed"]
    }
    world = (
        country_means(world_rows["production"], "WLD", years),
        country_means(world_rows["processed"], "WLD", years),
    )

    def lookup(product, parent):
        for production, processed in (country, world):
            if processed.get(parent, 0) > 0 and production.get(product, 0) > 0:
                return production[product] / processed[parent]
        raise ValueError(f"No extraction rate for {product} from {parent}")

    return lookup


def feed_land(classes, lookup, prices, crop_yields):
    """
    Hectares freed per tonne less of each feed item.

    Arguments:
        classes (pandas.DataFrame): output of classify_feed
        lookup (callable): output of extraction_rates
        prices (pandas.Series): output of unit_values
        crop_yields (pandas.Series): output of yields

    Returns:
        pandas.Series: ha per t by item_code (0 for leftovers).
    """
    land = pd.Series(0.0, index=classes.index)
    for code, row in classes.iterrows():
        if row["kind"] == "crop":
            land[code] = 1 / crop_yields[code]
        elif row["kind"] == "meal":
            extraction = pd.Series(
                {
                    code: lookup(code, row["parent"]),
                    row["oil"]: lookup(row["oil"], row["parent"]),
                }
            )
            land[code] = meal_land(
                code, row["parent"], row["oil"], extraction, prices, crop_yields
            )
    return land


def scenario_land(changes, feed, feed_share, land_per_t, rum_fall, fixed):
    """
    Freed and needed land of one scenario.

    Arguments:
        changes (dict): feed_fall (float), substitute production change by
            item (pandas.Series)
        feed (pandas.Series): baseline feed by item (t)
        feed_share (pandas.Series): domestic share of each feed's supply
        land_per_t (pandas.Series): output of feed_land
        rum_fall (float): fall of ruminant production, 0 to 1
        fixed (dict): hay (ha), pasture (ha), substitute yields (t/ha)

    Returns:
        dict[str, pandas.Series | float]: feed production change, cropland
            freed by feed item, needed by substitute item, hay and
            grassland freed.
    """
    feed_change = (
        -changes["feed_fall"] * feed * feed_share.reindex(feed.index, fill_value=0)
    )
    freed = -feed_change * land_per_t.reindex(feed.index, fill_value=0)
    substitutes = changes["substitutes"]
    needed = substitutes / fixed["yields"].reindex(substitutes.index)
    return {
        "feed_change": feed_change,
        "freed": freed,
        "needed": needed,
        "hay": rum_fall * fixed["hay"],
        "grassland": rum_fall * fixed["pasture"],
    }


def load_diets(iso3):
    """
    Reads the scenario diets written by diet.py.

    Arguments:
        iso3 (str): the country

    Returns:
        pandas.DataFrame: the tidy diet table.
    """
    return pd.read_csv(DATA_PROCESSED / f"diet_{iso3}.csv")


def scenario_items(diets, scenario):
    """
    Puts one scenario's food, protein and kcal per item side by side.

    Arguments:
        diets (pandas.DataFrame): output of load_diets
        scenario (str): the scenario id

    Returns:
        pandas.DataFrame: in the format of diet.item_table.
    """
    return item_table(diets[diets["scenario"] == scenario])


def baseline_balance(baseline):
    """
    Production and imports of every food balance item in the baseline.

    Arguments:
        baseline (pandas.DataFrame): output of diet.load_baseline

    Returns:
        pandas.DataFrame: production, imports, exports and non_food (feed,
            processing, other uses, losses) in t by item_code.
    """
    columns = ["production", "imports", "exports", *NON_FOOD_USES]
    rows = baseline[baseline["variable"].isin(columns)]
    rows = rows.dropna(subset="item_code").astype({"item_code": int})
    wide = rows.pivot_table(index="item_code", columns="variable", values="value")
    wide = wide.reindex(columns=columns).fillna(0)
    return wide.assign(non_food=wide[NON_FOOD_USES].sum(axis=1))


def prepare(iso3, baseline, parameters):
    """
    Computes everything that does not depend on the scenario: feed, its land
    per tonne, yields, hay land and grassland.

    Arguments:
        iso3 (str): the country
        baseline (pandas.DataFrame): output of diet.load_baseline
        parameters (dict): output of load_parameters

    Returns:
        dict: base items, balance, persons, feed, feed classes, feed share,
            land per tonne, hay, pasture, substitute yields.
    """
    from src.trade_network import load_exports

    years = load_config("countries")[iso3]["base_years"]
    scl = {name: load_scl(name) for name in SCL_ELEMENTS}
    area, production = load_area(), load_production()
    crop_yields = yields(iso3, years, area, production)
    feed = country_means(scl["feed"], iso3, years)
    feed = feed[feed > 0]
    classes = classify_feed(feed.index, load_tree(), load_cpc(), crop_yields)
    prices = unit_values(load_export_values(), load_exports(), years)
    lookup = extraction_rates(iso3, years, scl)
    share = domestic_share(
        country_means(scl["production"], iso3, years),
        country_means(scl["imports"], iso3, years),
    )
    sub_yields = item_yields(
        crop_yields,
        load_crops(),
        country_means(production, iso3, years),
        country_means(area, iso3, years),
    )
    return {
        "base": item_table(baseline),
        "balance": baseline_balance(baseline),
        "persons": population(baseline),
        "feed": feed,
        "classes": classes,
        "feed_share": share,
        "land_per_t": feed_land(classes, lookup, prices, crop_yields),
        "fixed": {
            "hay": get_value(parameters, HAY_AREA.format(iso3=iso3)),
            "pasture": load_pasture(iso3, years),
            "yields": sub_yields,
        },
    }


def run_scenario(prep, scenario_table, stop_exports):
    """
    Computes production, imports and land changes of one scenario.

    Arguments:
        prep (dict): output of prepare
        scenario_table (pandas.DataFrame): output of scenario_items
        stop_exports (bool): whether livestock exports stop

    Returns:
        dict: animal changes, feed fall, ruminant fall and the land results.
    """
    base, balance, persons = prep["base"], prep["balance"], prep["persons"]
    animals = animal_changes(base, scenario_table, balance, stop_exports)
    production = balance["production"]
    feed_fall = protein_fall(
        base, persons, production, animals["production"], load_groups_of(base)
    )
    rum_fall = protein_fall(
        base, persons, production, animals["production"], RUMINANT_GROUPS
    )
    mono_fall = protein_fall(
        base, persons, production, animals["production"], MONOGASTRIC_GROUPS
    )
    mix = base.index[base["category"] == MIX_CATEGORY]
    substitutes = scenario_table.loc[mix, "food"] - base.loc[mix, "food"]
    land = scenario_land(
        {"feed_fall": feed_fall, "substitutes": substitutes},
        prep["feed"],
        prep["feed_share"],
        prep["land_per_t"],
        rum_fall,
        prep["fixed"],
    )
    return {
        "animals": animals,
        "substitutes": substitutes,
        "feed_fall": feed_fall,
        "rum_fall": rum_fall,
        "mono_fall": mono_fall,
        **land,
    }


def load_groups_of(base):
    """
    Lists the land-animal food groups in the baseline.

    Arguments:
        base (pandas.DataFrame): item_table of the baseline

    Returns:
        list[str]: the groups.
    """
    return sorted(set(base.loc[base["category"] == LAND_ANIMAL, "group"]))


def summary_rows(result):
    """
    Totals of one scenario: fractions, cropland freed by kind, needed, left
    over, hay land and grassland.

    Arguments:
        result (dict): output of run_scenario

    Returns:
        dict[str, tuple[float, str]]: variable to (value, unit).
    """
    freed = result["freed"].sum() + result["hay"]
    needed = result["needed"].sum()
    return {
        "feed_fall_fraction": (result["feed_fall"], "fraction"),
        "ruminant_fall_fraction": (result["rum_fall"], "fraction"),
        "monogastric_fall_fraction": (result["mono_fall"], "fraction"),
        "cropland_freed_feed": (result["freed"].sum(), "ha"),
        "cropland_freed_hay": (result["hay"], "ha"),
        "cropland_freed": (freed, "ha"),
        "cropland_needed": (needed, "ha"),
        "cropland_left_over": (freed - needed, "ha"),
        "grassland_freed": (result["grassland"], "ha"),
        "land_freed_total": (freed - needed + result["grassland"], "ha"),
    }


def tidy(iso3, scenario, result, names):
    """
    Turns one scenario's results into the tidy output format.

    Arguments:
        iso3 (str): the country
        scenario (str): the scenario id
        result (dict): output of run_scenario
        names (pandas.Series): item name by item_code

    Returns:
        pandas.DataFrame: country, scenario, item, item_code, variable, unit,
            value.
    """
    parts = [
        item_rows(result["animals"]["production"], "production_change", "t", names),
        item_rows(result["animals"]["imports"], "imports_change", "t", names),
        item_rows(result["substitutes"], "production_change", "t", names),
        item_rows(result["feed_change"], "feed_production_change", "t", names),
        item_rows(result["freed"], "cropland_freed", "ha", names),
        item_rows(result["needed"], "cropland_needed", "ha", names),
    ]
    totals = pd.DataFrame(
        [
            {"item": "total", "item_code": pd.NA, "variable": k, "unit": u, "value": v}
            for k, (v, u) in summary_rows(result).items()
        ]
    )
    table = pd.concat([*parts, totals], ignore_index=True)
    table = table.assign(country=iso3, scenario=scenario)
    columns = ["country", "scenario", "item", "item_code", "variable", "unit", "value"]
    return table[columns]


def item_rows(values, variable, unit, names):
    """
    Builds tidy rows for one per-item variable, leaving out zeros.

    Arguments:
        values (pandas.Series): value by item_code
        variable (str): the variable name
        unit (str): its unit
        names (pandas.Series): item name by item_code

    Returns:
        pandas.DataFrame: item, item_code, variable, unit, value.
    """
    values = values[values.abs() > 0]
    return pd.DataFrame(
        {
            "item": values.index.map(names),
            "item_code": values.index,
            "variable": variable,
            "unit": unit,
            "value": values.values,
        }
    )


def item_names(prep, scl_feed):
    """
    Names every item that can appear in the output.

    Arguments:
        prep (dict): output of prepare
        scl_feed (pandas.DataFrame): output of load_scl("feed")

    Returns:
        pandas.Series: name by item_code.
    """
    feed_names = scl_feed.drop_duplicates("item_code").set_index("item_code")["item"]
    return pd.concat([prep["base"]["item"], feed_names]).groupby(level=0).first()


def production_id(diet_scenario, stop_exports):
    """
    Names a production scenario: the diet's id, plus "_no_exports" if
    livestock exports stop.

    Arguments:
        diet_scenario (str): the diet scenario id
        stop_exports (bool): whether livestock exports stop

    Returns:
        str: the scenario id.
    """
    return diet_scenario + (NO_EXPORTS if stop_exports else "")


def sweep(iso3, diets, prep, sweep_rows):
    """
    Runs every model run (slider positions and named share scenarios).

    Arguments:
        iso3 (str): the country
        diets (pandas.DataFrame): output of load_diets
        prep (dict): output of prepare
        sweep_rows (pandas.DataFrame): output of scenarios.model_runs

    Returns:
        pandas.DataFrame: the tidy production table.
    """
    names = item_names(prep, load_scl("feed"))
    frames = []
    for row in sweep_rows.itertuples():
        diet_id = scenario_id(row.share, row.mix, row.include_aquatic)
        table = scenario_items(diets, diet_id)
        result = run_scenario(prep, table, row.stop_livestock_exports)
        scenario = production_id(diet_id, row.stop_livestock_exports)
        frames.append(tidy(iso3, scenario, result, names))
    return pd.concat(frames, ignore_index=True)


def totals_table(table):
    """
    The scenario totals as a wide table with share and mix columns.

    Arguments:
        table (pandas.DataFrame): output of sweep

    Returns:
        pandas.DataFrame: one row per scenario.
    """
    totals = table[table["item"] == "total"]
    wide = totals.pivot(index="scenario", columns="variable", values="value")
    parts = wide.index.str.extract(SCENARIO_PATTERN)
    return wide.assign(
        share=parts[0].map(key_percent).values,
        mix=parts[1].values,
        exports=parts[3].isna().map({True: "kept", False: "stopped"}).values,
    )


def print_summary(table, prep):
    """
    Prints the checks: feed by kind, the fall fractions and the land balance
    at 0, 50 and 100 %.

    Arguments:
        table (pandas.DataFrame): output of sweep
        prep (dict): output of prepare

    Returns:
        None
    """
    feed = prep["feed"].groupby(prep["classes"]["kind"]).sum() / 1e6
    print("Baseline feed by kind (Mt/yr):", feed.round(1).to_dict())
    meals = prep["land_per_t"][prep["classes"]["kind"] == "meal"]
    print("Meal land (ha per t):", meals.round(3).to_dict())
    wide = totals_table(table)
    picks = wide[wide["share"].isin([0, 50, 100])]
    picks = picks.sort_values(["exports", "mix", "share"])
    columns = [
        "feed_fall_fraction",
        "ruminant_fall_fraction",
        "cropland_freed_feed",
        "cropland_freed_hay",
        "cropland_needed",
        "cropland_left_over",
        "grassland_freed",
    ]
    shown = picks[columns].copy()
    shown[columns[2:]] = shown[columns[2:]] / 1e6
    print("\nLand (Mha) and fractions:")
    print(shown.round(2).to_string())


def plot_land(table, iso3):
    """
    Draws the check figure: cropland freed, needed and left over against the
    share replaced, both mixes.

    Arguments:
        table (pandas.DataFrame): output of sweep
        iso3 (str): the country

    Returns:
        list[pathlib.Path]: the PNG and SVG written to results/figures/checks/.
    """
    wide = totals_table(table).sort_values("share")
    wide = wide[wide["exports"] == "kept"]
    use_style()
    fig, ax = plt.subplots(figsize=(7, 4.5))
    lines = [
        ("cropland_freed", "Cropland freed", CONTEXT_GREY),
        ("cropland_needed", "Needed for substitutes", PALE_TEAL),
        ("cropland_left_over", "Left over", TEAL),
    ]
    for mix, rows in wide.groupby("mix"):
        style = "-" if mix == "current" else "--"
        for column, label, color in lines:
            ax.plot(rows["share"], rows[column] / 1e6, style, color=color)
            if mix == "current":
                last = rows.iloc[-1]
                ax.annotate(
                    label,
                    (100, last[column] / 1e6),
                    xytext=(4, 0),
                    textcoords="offset points",
                    va="center",
                    color=color,
                )
    ax.set_xlabel("Animal protein replaced (%)")
    ax.set_ylabel("Cropland (Mha)")
    left = wide.loc[wide["share"] == 100, "cropland_left_over"] / 1e6
    ax.set_title(
        f"Replacing all animal protein frees {left.min():.0f}–{left.max():.0f} Mha "
        f"of cropland beyond the substitutes ({country_name(iso3)})",
        loc="left",
    )
    ax.text(
        0,
        -0.2,
        "Solid: current mix; dashed: EAT-Lancet mix",
        transform=ax.transAxes,
        color=MUTED,
        fontsize=8,
    )
    return save_figure(fig, f"production_land_{iso3}", FIGURES / "checks")


def main(iso3="USA"):
    """
    Writes production, imports and land changes of every diet scenario and
    prints the checks.

    Arguments:
        iso3 (str): the country

    Returns:
        pathlib.Path: the CSV written to data/processed/.
    """
    from src.diet import country_tables, load_baseline

    parameters = load_parameters()
    baseline = load_baseline(iso3)
    prep = prepare(iso3, baseline, parameters)
    runs = model_runs(country_tables(baseline), iso3)
    table = sweep(iso3, load_diets(iso3), prep, runs)
    path = DATA_PROCESSED / f"production_{iso3}.csv"
    table.to_csv(path, index=False)
    print(f"Wrote {len(table)} rows to {path}")
    print_summary(table, prep)
    print("Figure:", plot_land(table, iso3)[0])
    return path


if __name__ == "__main__":
    main(*sys.argv[1:])
