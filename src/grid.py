"""
Precomputes the web tool's data: one small JSON per slider position and an
index with the controls, the baseline and the headline curves. Writes to
results/grid/ and copies the grid into site/data/.

Usage:
    uv run python src/grid.py [ISO3]
"""

import json
import shutil
import sys

import pandas as pd

from src.config import DATA_PROCESSED, REPO_ROOT, RESULTS, load_config
from src.diet import scenario_id
from src.production import production_id, totals_table
from src.scenarios import load_scenarios
from src.trade_network import country_name

GRID = RESULTS / "grid"
SITE_DATA = REPO_ROOT / "site" / "data"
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
}
SIGNIFICANT = 4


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


def scenario_record(diets, production, row):
    """
    Builds the JSON record of one slider position.

    Arguments:
        diets (pandas.DataFrame): diet_<ISO3>.csv
        production (pandas.DataFrame): production_<ISO3>.csv
        row: a share_sweep.csv row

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
    }
    return prod_id, record


def curves(production, sweep):
    """
    Headline numbers of every slider position, for the curves in the tool.

    Arguments:
        production (pandas.DataFrame): production_<ISO3>.csv
        sweep (pandas.DataFrame): share_sweep.csv

    Returns:
        list[dict]: one record per slider position.
    """
    wide = totals_table(production)
    records = []
    for row in sweep.itertuples():
        diet_id = scenario_id(row.share, row.mix, row.include_aquatic)
        prod_id = production_id(diet_id, row.stop_livestock_exports)
        values = {k: rounded(wide.loc[prod_id, k]) for k in HEADLINES}
        records.append(
            {
                "id": prod_id,
                "share": round(100 * row.share),
                "mix": row.mix,
                "stop_exports": bool(row.stop_livestock_exports),
                **values,
            }
        )
    return records


def kcal_curve(diets, sweep):
    """
    Food energy per person and day of every diet, for the curves.

    Arguments:
        diets (pandas.DataFrame): diet_<ISO3>.csv
        sweep (pandas.DataFrame): share_sweep.csv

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


def build_index(iso3, diets, production, sweep):
    """
    Builds the index: country, controls, baseline diet and curves.

    Arguments:
        iso3 (str): the country
        diets (pandas.DataFrame): diet_<ISO3>.csv
        production (pandas.DataFrame): production_<ISO3>.csv
        sweep (pandas.DataFrame): share_sweep.csv

    Returns:
        dict: the index.
    """
    country = load_config("countries")[iso3]
    years = country["base_years"]
    baseline_id = scenario_id(0.0, "current", True)
    return {
        "country": iso3,
        "country_name": country_name(iso3),
        "base_years": f"{years[0]}–{years[-1]}",
        "shares": sorted({round(100 * s) for s in sweep["share"]}),
        "mixes": [
            {"id": m, "label": MIX_LABELS.get(m, m)} for m in sweep["mix"].unique()
        ],
        "baseline": group_totals(diets, baseline_id),
        "animal_production": animal_production(
            pd.read_csv(DATA_PROCESSED / f"baseline_{iso3}.csv")
        ),
        "curves": curves(production, sweep),
        "kcal": kcal_curve(diets, sweep),
        "files": "scenarios/{id}.json",
    }


def write_grid(iso3):
    """
    Writes the index and every scenario JSON, then copies the grid into
    site/data/.

    Arguments:
        iso3 (str): the country

    Returns:
        int: total size of the grid in bytes.
    """
    diets = pd.read_csv(DATA_PROCESSED / f"diet_{iso3}.csv")
    production = pd.read_csv(DATA_PROCESSED / f"production_{iso3}.csv")
    sweep = load_scenarios()["share_sweep"]
    folder = GRID / iso3
    shutil.rmtree(folder, ignore_errors=True)
    (folder / "scenarios").mkdir(parents=True)
    index = build_index(iso3, diets, production, sweep)
    dump(index, folder / "index.json")
    for row in sweep.itertuples():
        scenario, record = scenario_record(diets, production, row)
        dump(record, folder / "scenarios" / f"{scenario}.json")
    shutil.rmtree(SITE_DATA / iso3, ignore_errors=True)
    shutil.copytree(folder, SITE_DATA / iso3)
    return sum(f.stat().st_size for f in folder.rglob("*.json"))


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
    return GRID / iso3


if __name__ == "__main__":
    main(*sys.argv[1:])
