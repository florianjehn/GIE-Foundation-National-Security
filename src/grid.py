"""
Precomputes the web tool's data: one small JSON per model run (slider
positions and the country's named scenarios) and an index with the controls,
the named scenarios, the baseline and the headline curves. Writes to
results/grid/ and copies the grid into docs/data/. Also writes the world map
of the country picker (docs/data/world.json) and the list of countries with
results (docs/data/countries.json).

Usage:
    uv run python src/grid.py [ISO3]
"""

import json
import shutil
import sys

import geopandas as gpd
import pandas as pd

from src.config import DATA_PROCESSED, DATA_RAW, REPO_ROOT, RESULTS, load_config
from src.diet import ID_DECIMALS, country_tables, load_baseline, scenario_id
from src.production import production_id, totals_table
from src.scenarios import model_runs, named_scenarios
from src.trade_network import country_name

GRID = RESULTS / "grid"
SITE_DATA = REPO_ROOT / "docs" / "data"
MIX_LABELS = {
    "current": "Plant protein foods eaten today",
    "eat_lancet": "EAT-Lancet mix",
}
DIET_VARIABLES = ["protein_per_capita_day", "kcal_per_capita_day", "food"]
HEADLINES = {
    "cropland_freed": "ha",
    "cropland_freed_feed": "ha",
    "cropland_freed_hay": "ha",
    "cropland_needed": "ha",
    "cropland_left_over": "ha",
    "grassland_freed": "ha",
    "feed_fall_fraction": "fraction",
    "ruminant_fall_fraction": "fraction",
    "monogastric_fall_fraction": "fraction",
}
ADDITIVE_NAMES = {"292241": "Lysine", "293040": "Methionine"}
SIGNIFICANT = 4
ANIMAL_VARIABLES = ["animals_spared_domestic", "animals_spared_abroad"]
WINKEL_TRIPEL = "+proj=wintri"
COUNTRY_SHAPES = DATA_RAW / "ne_110m_admin_0_countries.zip"
MAP_BORDER = REPO_ROOT / "data" / "border.geojson"
MAP_WIDTH = 1000
MAP_SIMPLIFY_M = 15000
MAP_DIGITS = 1
NO_ISO = "-99"


def rounded(value):
    """
    Rounds a number to a few significant digits to keep the JSON small.

    Arguments:
        value (float): the number

    Returns:
        float: the rounded number (0 stays 0).
    """
    return float(f"{value:.{SIGNIFICANT}g}")


def group_totals(diets, scenario):
    """
    Sums the diet variables of one scenario by food group and category.

    Arguments:
        diets (pandas.DataFrame): diet_<ISO3>.csv
        scenario (str): the diet scenario id

    Returns:
        list[dict]: one record per group with category, protein (g/cap/d),
            kcal (kcal/cap/d) and food (t).
    """
    rows = diets[
        (diets["scenario"] == scenario) & diets["variable"].isin(DIET_VARIABLES)
    ]
    wide = rows.pivot_table(
        index=["group", "category"], columns="variable", values="value", aggfunc="sum"
    ).reset_index()
    return [
        {
            "group": row["group"],
            "category": row["category"],
            "protein": rounded(row["protein_per_capita_day"]),
            "kcal": rounded(row["kcal_per_capita_day"]),
            "food_t": rounded(row["food"]),
        }
        for _, row in wide.iterrows()
    ]


def land_items(production, scenario, variable):
    """
    Lists one per-item land or production variable of a scenario, largest
    first.

    Arguments:
        production (pandas.DataFrame): production_<ISO3>.csv
        scenario (str): the production scenario id
        variable (str): e.g. "cropland_freed"

    Returns:
        list[dict]: item and value records.
    """
    rows = production[
        (production["scenario"] == scenario)
        & (production["variable"] == variable)
        & (production["item"] != "total")
    ]
    rows = rows.reindex(rows["value"].abs().sort_values(ascending=False).index)
    return [{"item": r.item, "value": rounded(r.value)} for r in rows.itertuples()]


def animal_groups(production, diets, scenario):
    """
    Production change of land-animal products by food group.

    Arguments:
        production (pandas.DataFrame): production_<ISO3>.csv
        diets (pandas.DataFrame): diet_<ISO3>.csv (for item groups)
        scenario (str): the production scenario id

    Returns:
        list[dict]: group and production change (t) records.
    """
    groups = diets.drop_duplicates("item_code").set_index("item_code")
    rows = production[
        (production["scenario"] == scenario)
        & (production["variable"] == "production_change")
    ].dropna(subset="item_code")
    rows = rows.assign(item_code=rows["item_code"].astype(int))
    rows = rows[rows["item_code"].map(groups["category"]) == "land_animal"]
    change = rows.groupby(rows["item_code"].map(groups["group"]))["value"].sum()
    return [{"group": g, "change_t": rounded(v)} for g, v in change.items()]


def animal_records(animals, scenario):
    """
    Animals spared per year in one scenario, by animal, in the country and
    abroad.

    Arguments:
        animals (pandas.DataFrame): animals_<ISO3>.csv
        scenario (str): the production scenario id

    Returns:
        list[dict]: animal, domestic and abroad records.
    """
    rows = animals[animals["scenario"] == scenario]
    wide = rows.pivot_table(index="item", columns="variable", values="value")
    wide = wide.reindex(columns=ANIMAL_VARIABLES, fill_value=0.0).fillna(0.0)
    return [
        {
            "animal": name,
            "domestic": rounded(r["animals_spared_domestic"]),
            "abroad": rounded(r["animals_spared_abroad"]),
        }
        for name, r in wide.iterrows()
    ]


def scenario_record(diets, production, animals, row):
    """
    Builds the JSON record of one slider position.

    Arguments:
        diets (pandas.DataFrame): diet_<ISO3>.csv
        production (pandas.DataFrame): production_<ISO3>.csv
        animals (pandas.DataFrame): animals_<ISO3>.csv
        row: a row of scenarios.model_runs

    Returns:
        tuple[str, dict]: the scenario id and its record.
    """
    diet_id = scenario_id(row.share, row.mix, row.include_aquatic)
    prod_id = production_id(diet_id, row.stop_livestock_exports)
    record = {
        "id": prod_id,
        "diet": group_totals(diets, diet_id),
        "animals": animal_groups(production, diets, prod_id),
        "cropland_freed": land_items(production, prod_id, "cropland_freed"),
        "cropland_needed": land_items(production, prod_id, "cropland_needed"),
        "animals_spared": animal_records(animals, prod_id),
    }
    return prod_id, record


def curves(production, runs):
    """
    Headline numbers of every model run, for the curves in the tool.

    Arguments:
        production (pandas.DataFrame): production_<ISO3>.csv
        runs (pandas.DataFrame): output of scenarios.model_runs

    Returns:
        list[dict]: one record per run.
    """
    wide = totals_table(production)
    records = []
    for row in runs.itertuples():
        diet_id = scenario_id(row.share, row.mix, row.include_aquatic)
        prod_id = production_id(diet_id, row.stop_livestock_exports)
        values = {k: rounded(wide.loc[prod_id, k]) for k in HEADLINES}
        records.append(
            {
                "id": prod_id,
                "diet": diet_id,
                "share": round(100 * row.share, ID_DECIMALS),
                "mix": row.mix,
                "include_aquatic": bool(row.include_aquatic),
                "stop_exports": bool(row.stop_livestock_exports),
                **values,
            }
        )
    return records


def kcal_curve(diets):
    """
    Food energy per person and day of every diet, for the curves.

    Arguments:
        diets (pandas.DataFrame): diet_<ISO3>.csv

    Returns:
        dict[str, float]: kcal by diet scenario id.
    """
    rows = diets[diets["variable"] == "kcal_per_capita_day"]
    kcal = rows.groupby("scenario")["value"].sum()
    return {k: rounded(v) for k, v in kcal.items()}


def animal_production(baseline):
    """
    Baseline production of land-animal products by food group.

    Arguments:
        baseline (pandas.DataFrame): baseline_<ISO3>.csv

    Returns:
        dict[str, float]: t by group.
    """
    rows = baseline[
        (baseline["category"] == "land_animal") & (baseline["variable"] == "production")
    ]
    return {g: rounded(v) for g, v in rows.groupby("group")["value"].sum().items()}


def named_records(named):
    """
    Lists the named scenarios the web tool can show as presets: those with a
    share (share scenarios and resolved policy levers). Guideline diets wait
    for step 6.

    Arguments:
        named (pandas.DataFrame): the country's rows of scenarios.csv, levers
            resolved

    Returns:
        list[dict]: one record per preset, in file order.
    """
    rows = named[named["share"].notna()]
    return [
        {
            "id": row.id,
            "name": row.name,
            "type": row.type,
            "share": round(100 * row.share, ID_DECIMALS),
            "mix": row.mix,
            "include_aquatic": bool(row.include_aquatic),
            "stop_exports": bool(row.stop_livestock_exports),
            "scenario": production_id(
                scenario_id(row.share, row.mix, row.include_aquatic),
                row.stop_livestock_exports,
            ),
            "description": row.description,
            "source": row.source,
        }
        for row in rows.itertuples()
    ]


def additive_imports(inputs):
    """
    Base-year feed additive imports by product and partner, largest first.

    Arguments:
        inputs (pandas.DataFrame): inputs_<ISO3>.csv

    Returns:
        list[dict]: item, partner (ISO3), partner_name, tonnes, value (USD).
    """
    rows = inputs[inputs["scenario"] == "baseline"]
    wide = rows.pivot_table(
        index=["item_code", "partner"], columns="unit", values="value", aggfunc="sum"
    ).reset_index()
    wide = wide.sort_values(["item_code", "t"], ascending=[True, False])
    return [
        {
            "item": ADDITIVE_NAMES.get(str(r.item_code).zfill(6), r.item_code),
            "partner": r.partner,
            "partner_name": country_name(r.partner),
            "tonnes": rounded(r.t),
            "value": rounded(r.USD),
        }
        for r in wide.itertuples()
        if r.t > 0
    ]


def build_index(iso3, diets, production, tables):
    """
    Builds the index: country, controls, named scenarios, baseline diet and
    curves.

    Arguments:
        iso3 (str): the country
        diets (pandas.DataFrame): diet_<ISO3>.csv
        production (pandas.DataFrame): production_<ISO3>.csv
        tables (dict[str, pandas.DataFrame]): output of diet.country_tables

    Returns:
        dict: the index.
    """
    country = load_config("countries")[iso3]
    years = country["base_years"]
    sweep = tables["share_sweep"]
    baseline_id = scenario_id(0.0, "current", True)
    return {
        "country": iso3,
        "country_name": country_name(iso3),
        "base_years": f"{years[0]}–{years[-1]}",
        "shares": sorted({round(100 * s) for s in sweep["share"]}),
        "mixes": [
            {"id": m, "label": MIX_LABELS.get(m, m)} for m in sweep["mix"].unique()
        ],
        "named": named_records(named_scenarios(tables, iso3)),
        "baseline": group_totals(diets, baseline_id),
        "animal_production": animal_production(
            pd.read_csv(DATA_PROCESSED / f"baseline_{iso3}.csv")
        ),
        "curves": curves(production, model_runs(tables, iso3)),
        "kcal": kcal_curve(diets),
        "additives": additive_imports(
            pd.read_csv(DATA_PROCESSED / f"inputs_{iso3}.csv", dtype={"item_code": str})
        ),
        "files": "scenarios/{id}.json",
    }


def write_grid(iso3):
    """
    Writes the index and every scenario JSON, then copies the grid into
    docs/data/.

    Arguments:
        iso3 (str): the country

    Returns:
        int: total size of the grid in bytes.
    """
    diets = pd.read_csv(DATA_PROCESSED / f"diet_{iso3}.csv")
    production = pd.read_csv(DATA_PROCESSED / f"production_{iso3}.csv")
    animals = pd.read_csv(DATA_PROCESSED / f"animals_{iso3}.csv")
    tables = country_tables(load_baseline(iso3))
    folder = GRID / iso3
    shutil.rmtree(folder, ignore_errors=True)
    (folder / "scenarios").mkdir(parents=True)
    index = build_index(iso3, diets, production, tables)
    dump(index, folder / "index.json")
    for row in model_runs(tables, iso3).itertuples():
        scenario, record = scenario_record(diets, production, animals, row)
        dump(record, folder / "scenarios" / f"{scenario}.json")
    shutil.rmtree(SITE_DATA / iso3, ignore_errors=True)
    shutil.copytree(folder, SITE_DATA / iso3)
    return sum(f.stat().st_size for f in folder.rglob("*.json"))


def map_frame(bounds, width=MAP_WIDTH):
    """
    Scales projected map coordinates to SVG units: x from the left edge,
    y down from the top edge.

    Arguments:
        bounds (tuple[float, float, float, float]): xmin, ymin, xmax, ymax of
            the map in projected units
        width (float): SVG width of the map

    Returns:
        dict: scale, origin (xmin, ymax), and SVG width and height.
    """
    xmin, ymin, xmax, ymax = bounds
    scale = width / (xmax - xmin)
    return {
        "scale": scale,
        "x0": xmin,
        "y0": ymax,
        "width": width,
        "height": round((ymax - ymin) * scale, MAP_DIGITS),
    }


def ring_path(coordinates, frame):
    """
    Writes one polygon ring as an SVG path segment.

    Arguments:
        coordinates (iterable[tuple[float, float]]): the ring's points in
            projected units
        frame (dict): output of map_frame

    Returns:
        str: e.g. "M0,0L10,0L10,10Z".
    """
    points = [
        (
            round((x - frame["x0"]) * frame["scale"], MAP_DIGITS),
            round((frame["y0"] - y) * frame["scale"], MAP_DIGITS),
        )
        for x, y in coordinates
    ]
    text = "L".join(f"{x:g},{y:g}" for x, y in points)
    return f"M{text}Z"


def svg_path(geometry, frame):
    """
    Writes a polygon or multipolygon, holes included, as SVG path data.

    Arguments:
        geometry (shapely.Geometry): a Polygon or MultiPolygon
        frame (dict): output of map_frame

    Returns:
        str: the path data.
    """
    polygons = getattr(geometry, "geoms", [geometry])
    rings = [r for p in polygons for r in [p.exterior, *p.interiors]]
    return "".join(ring_path(r.coords, frame) for r in rings)


def shape_iso3(row):
    """
    The ISO3 code of a Natural Earth country, falling back to its admin code
    where Natural Earth has no ISO code (e.g. Kosovo).

    Arguments:
        row (pandas.Series): a Natural Earth record

    Returns:
        str: the code.
    """
    return row["ADM0_A3"] if row["ISO_A3_EH"] == NO_ISO else row["ISO_A3_EH"]


def world_map(shapes_path=COUNTRY_SHAPES, border_path=MAP_BORDER):
    """
    Projects Natural Earth countries to Winkel Tripel and writes them, with
    the map border, as SVG path data for the country picker.

    Arguments:
        shapes_path (pathlib.Path): the Natural Earth country zip
        border_path (pathlib.Path): data/border.geojson (Winkel Tripel)

    Returns:
        dict: width, height, border path and one record per country.
    """
    border = gpd.read_file(border_path).set_crs(WINKEL_TRIPEL, allow_override=True)
    frame = map_frame(border.total_bounds)
    shapes = gpd.read_file(f"zip://{shapes_path}").to_crs(WINKEL_TRIPEL)
    shapes["geometry"] = shapes.simplify(MAP_SIMPLIFY_M)
    return {
        "width": frame["width"],
        "height": frame["height"],
        "border": svg_path(border.geometry.iloc[0], frame),
        "countries": [
            {
                "iso3": shape_iso3(row),
                "name": row["NAME"],
                "d": svg_path(row.geometry, frame),
            }
            for _, row in shapes.iterrows()
        ],
    }


def country_list(site_data=SITE_DATA):
    """
    Lists the countries the web tool has results for, from their index files.

    Arguments:
        site_data (pathlib.Path): docs/data/

    Returns:
        list[dict]: ISO3, name and number of named scenarios per country.
    """
    records = []
    for path in sorted(site_data.glob("*/index.json")):
        index = json.loads(path.read_text(encoding="utf-8"))
        records.append(
            {
                "iso3": index["country"],
                "name": index["country_name"],
                "named": len(index.get("named", [])),
            }
        )
    return records


def write_site_files():
    """
    Writes the picker map and the country list into docs/data/.

    Returns:
        list[dict]: the country list.
    """
    dump(world_map(), SITE_DATA / "world.json")
    countries = country_list()
    dump(countries, SITE_DATA / "countries.json")
    return countries


def dump(data, path):
    """
    Writes compact JSON.

    Arguments:
        data (dict): the data
        path (pathlib.Path): the file

    Returns:
        None
    """
    path.write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False))


def main(iso3="USA"):
    """
    Writes the web tool grid for one country and prints its size.

    Arguments:
        iso3 (str): the country

    Returns:
        pathlib.Path: the grid folder.
    """
    size = write_grid(iso3)
    files = len(list((GRID / iso3 / "scenarios").glob("*.json")))
    print(f"Wrote {files} scenario files and index.json, {size / 1e6:.2f} MB")
    print(f"Copied to {SITE_DATA / iso3}")
    countries = write_site_files()
    world = (SITE_DATA / "world.json").stat().st_size
    print(f"Map: world.json, {world / 1e3:.0f} kB")
    for country in countries:
        print(f"Results for {country['iso3']}: {country['named']} named scenarios")
    return GRID / iso3


if __name__ == "__main__":
    main(*sys.argv[1:])
