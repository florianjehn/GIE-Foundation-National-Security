"""
Loads and checks the editable scenario CSVs in config/scenarios/.

The CSVs are edited by people without code, so every row is checked and all
problems are reported at once, with file, row and column, before the model
runs. config/scenarios/README.md documents the columns.
"""

import csv
import re

import pandas as pd

from src.config import CONFIG_DIR, load_config

SCENARIO_DIR = CONFIG_DIR / "scenarios"
COLUMNS = {
    "scenarios": [
        "id",
        "country",
        "name",
        "type",
        "share",
        "reference",
        "include_aquatic",
        "mix",
        "stop_livestock_exports",
        "description",
        "source",
    ],
    "policy_levers": [
        "id",
        "name",
        "meals_per_year",
        "animal_protein_g_per_meal",
        "shift_share",
        "source",
        "note",
    ],
    "guideline_diets": ["diet", "food_group", "g_per_day", "source"],
    "share_sweep": ["share", "include_aquatic", "mix", "stop_livestock_exports"],
    "substitute_mixes": ["mix", "group", "g_per_day", "source", "note"],
}
CURRENT_MIX = "current"
FBS_GROUPS = CONFIG_DIR / "fbs_groups.csv"
FLAGS = ["include_aquatic", "stop_livestock_exports"]
BOOLEAN_COLUMNS = {"scenarios": FLAGS, "share_sweep": FLAGS}
SWEEP_KEY = ["share", "include_aquatic", "mix", "stop_livestock_exports"]
REFERENCE_TABLES = {"guideline_diet": ("guideline_diets", "diet")}
REFERENCE_TABLES["policy_lever"] = ("policy_levers", "id")
SCENARIO_TYPES = {"share", *REFERENCE_TABLES}
NUMERIC_COLUMNS = {
    "scenarios": ["share"],
    "policy_levers": ["meals_per_year", "animal_protein_g_per_meal", "shift_share"],
    "guideline_diets": ["g_per_day"],
    "share_sweep": ["share"],
    "substitute_mixes": ["g_per_day"],
}
SHARE_DIGITS = 6
LEVER_JOIN = "+"
ID_PATTERN = re.compile(r"[a-z][a-z0-9_]*")


def check_cell_counts(path):
    """
    Stops with a clear message if a row has more cells than the header, e.g.
    a comma inside an unquoted cell.

    Arguments:
        path (pathlib.Path): a scenario CSV

    Returns:
        None
    """
    with open(path, newline="", encoding="utf-8") as file:
        rows = list(csv.reader(file))
    bad = [i + 1 for i, row in enumerate(rows[1:], 1) if len(row) > len(rows[0])]
    if bad:
        raise ValueError(
            f"{path.name} rows {bad}: more cells than columns; "
            "put cells that contain commas in double quotes"
        )


def read_table(name, folder=SCENARIO_DIR):
    """
    Reads one scenario CSV as text, with blank cells as empty strings.

    Arguments:
        name (str): table name without extension, e.g. "scenarios"
        folder (pathlib.Path): folder holding the CSVs

    Returns:
        pandas.DataFrame: the table, all cells stripped strings.
    """
    path = folder / f"{name}.csv"
    check_cell_counts(path)
    table = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8")
    table.columns = table.columns.str.strip()
    return table.apply(lambda column: column.str.strip())


def as_number(text, low=None, high=None):
    """
    Parses a cell as a number within optional bounds.

    Arguments:
        text (str): the cell content
        low (float | None): smallest allowed value
        high (float | None): largest allowed value

    Returns:
        float | None: the number, or None if it is not a number in bounds.
    """
    try:
        value = float(text)
    except ValueError:
        return None
    if (low is not None and value < low) or (high is not None and value > high):
        return None
    return value


def where(table_name, index, column):
    """
    Formats the location of a cell for error messages (spreadsheet row numbers).

    Arguments:
        table_name (str): table name
        index (int): zero-based data row index
        column (str): column name

    Returns:
        str: e.g. "scenarios.csv row 3, column share".
    """
    return f"{table_name}.csv row {index + 2}, column {column}"


def check_columns(tables):
    """
    Lists tables whose header lacks a required column.

    Arguments:
        tables (dict[str, pandas.DataFrame]): the scenario tables

    Returns:
        list[str]: one message per missing column.
    """
    return [
        f"{name}.csv: missing column {column}"
        for name, columns in COLUMNS.items()
        for column in columns
        if column not in tables[name].columns
    ]


def check_required(tables, name, columns):
    """
    Lists empty cells in columns that must be filled.

    Arguments:
        tables (dict[str, pandas.DataFrame]): the scenario tables
        name (str): table to check
        columns (list[str]): columns that must not be empty

    Returns:
        list[str]: one message per empty cell.
    """
    table = tables[name]
    return [
        f"{where(name, i, column)}: empty"
        for column in columns
        for i, value in table[column].items()
        if value == ""
    ]


def check_numbers(tables, name, column, low=None, high=None):
    """
    Lists cells in a column that are not numbers within bounds.

    Arguments:
        tables (dict[str, pandas.DataFrame]): the scenario tables
        name (str): table to check
        column (str): column to check
        low (float | None): smallest allowed value
        high (float | None): largest allowed value

    Returns:
        list[str]: one message per invalid cell.
    """
    return [
        f"{where(name, i, column)}: '{value}' is not a number from {low} to {high}"
        for i, value in tables[name][column].items()
        if as_number(value, low, high) is None
    ]


def check_unique(tables, name, columns):
    """
    Lists duplicate keys in a table.

    Arguments:
        tables (dict[str, pandas.DataFrame]): the scenario tables
        name (str): table to check
        columns (list[str]): the columns that together must be unique

    Returns:
        list[str]: one message per duplicated key.
    """
    duplicated = tables[name][tables[name].duplicated(columns)]
    return [
        f"{name}.csv row {i + 2}: duplicate {', '.join(columns)}"
        for i in duplicated.index
    ]


def check_ids(tables, name):
    """
    Lists ids that are not lowercase names with underscores.

    Arguments:
        tables (dict[str, pandas.DataFrame]): the scenario tables
        name (str): table with an id column

    Returns:
        list[str]: one message per invalid id.
    """
    return [
        f"{where(name, i, 'id')}: '{value}' must be lowercase, digits, underscores"
        for i, value in tables[name]["id"].items()
        if not ID_PATTERN.fullmatch(value)
    ]


def check_booleans(tables, name, column):
    """
    Lists cells in a column that are not true or false (any case).

    Arguments:
        tables (dict[str, pandas.DataFrame]): the scenario tables
        name (str): table to check
        column (str): column to check

    Returns:
        list[str]: one message per invalid cell.
    """
    return [
        f"{where(name, i, column)}: use true or false"
        for i, value in tables[name][column].items()
        if value.lower() not in {"true", "false"}
    ]


def plant_protein_groups(path=FBS_GROUPS):
    """
    Lists the food groups of the substitute mix, from the food grouping.

    Arguments:
        path (pathlib.Path): config/fbs_groups.csv

    Returns:
        set[str]: the groups in category plant_protein.
    """
    groups = pd.read_csv(path, keep_default_na=False)
    return set(groups.loc[groups["category"] == "plant_protein", "group"])


def check_mixes(tables):
    """
    Checks the substitute mix table and that scenarios and slider rows name a
    mix that exists ("current" or one defined in substitute_mixes.csv).

    Arguments:
        tables (dict[str, pandas.DataFrame]): the scenario tables

    Returns:
        list[str]: the problems found.
    """
    name = "substitute_mixes"
    problems = check_required(tables, name, ["mix", "group", "source"])
    problems += check_unique(tables, name, ["mix", "group"])
    problems += check_numbers(tables, name, "g_per_day", 0)
    allowed = plant_protein_groups()
    for i, row in tables[name].iterrows():
        if row["group"] not in allowed:
            problems.append(f"{where(name, i, 'group')}: not a plant_protein group")
        if row["mix"] == CURRENT_MIX:
            problems.append(f"{where(name, i, 'mix')}: '{CURRENT_MIX}' is reserved")
    mixes = {CURRENT_MIX} | set(tables[name]["mix"])
    for table in ["scenarios", "share_sweep"]:
        problems += [
            f"{where(table, i, 'mix')}: '{value}' is not a mix"
            for i, value in tables[table]["mix"].items()
            if value not in mixes
        ]
    return problems


def check_countries(tables, countries):
    """
    Lists named scenarios whose country is not set up in countries.yaml.

    Arguments:
        tables (dict[str, pandas.DataFrame]): the scenario tables
        countries (set[str]): ISO3 codes in config/countries.yaml

    Returns:
        list[str]: one message per unknown country.
    """
    return [
        f"{where('scenarios', i, 'country')}: '{value}' is not in countries.yaml"
        for i, value in tables["scenarios"]["country"].items()
        if value and value not in countries
    ]


def references(row):
    """
    Lists the ids a scenario refers to: one guideline diet, or one or more
    policy levers joined with "+" (run together).

    Arguments:
        row (pandas.Series): a scenarios.csv row

    Returns:
        list[str]: the referenced ids.
    """
    if row["type"] == "policy_lever":
        return [name.strip() for name in row["reference"].split(LEVER_JOIN)]
    return [row["reference"]]


def check_scenario_row(tables, i, row):
    """
    Checks the type-specific fields of one row of scenarios.csv.

    Arguments:
        tables (dict[str, pandas.DataFrame]): the scenario tables
        i (int): zero-based row index
        row (pandas.Series): the row

    Returns:
        list[str]: the problems in this row.
    """
    problems = []
    if row["type"] == "share" and as_number(row["share"], 0, 1) is None:
        problems.append(f"{where('scenarios', i, 'share')}: needs a number 0 to 1")
    elif row["type"] in REFERENCE_TABLES:
        table, key = REFERENCE_TABLES[row["type"]]
        problems += [
            f"{where('scenarios', i, 'reference')}: '{name}' not found in {table}.csv"
            for name in references(row)
            if name not in set(tables[table][key])
        ]
    elif row["type"] != "share":
        allowed = ", ".join(sorted(SCENARIO_TYPES))
        problems.append(
            f"{where('scenarios', i, 'type')}: '{row['type']}' not in {allowed}"
        )
    return problems


def find_scenario_problems(tables, countries):
    """
    Runs every check on the scenario tables.

    Arguments:
        tables (dict[str, pandas.DataFrame]): the scenario tables
        countries (set[str]): ISO3 codes in config/countries.yaml

    Returns:
        list[str]: all problems found; empty if the tables are valid.
    """
    problems = check_columns(tables)
    if problems:
        return problems
    required = ["id", "country", "name", "type", "source"]
    problems += check_required(tables, "scenarios", required)
    problems += check_countries(tables, countries)
    problems += check_ids(tables, "scenarios") + check_ids(tables, "policy_levers")
    problems += check_unique(tables, "scenarios", ["id"])
    for name, columns in BOOLEAN_COLUMNS.items():
        problems += [p for c in columns for p in check_booleans(tables, name, c)]
    for i, row in tables["scenarios"].iterrows():
        problems += check_scenario_row(tables, i, row)
    problems += check_required(tables, "policy_levers", ["id", "name", "source"])
    problems += check_unique(tables, "policy_levers", ["id"])
    problems += check_numbers(tables, "policy_levers", "meals_per_year", 0)
    problems += check_numbers(tables, "policy_levers", "animal_protein_g_per_meal", 0)
    problems += check_numbers(tables, "policy_levers", "shift_share", 0, 1)
    problems += check_required(tables, "guideline_diets", ["diet", "food_group"])
    problems += check_required(tables, "guideline_diets", ["source"])
    problems += check_unique(tables, "guideline_diets", ["diet", "food_group"])
    problems += check_numbers(tables, "guideline_diets", "g_per_day", 0)
    problems += check_numbers(tables, "share_sweep", "share", 0, 1)
    problems += check_unique(tables, "share_sweep", SWEEP_KEY)
    problems += check_mixes(tables)
    return problems


def convert_types(tables):
    """
    Turns numeric columns into floats and true/false columns into booleans.

    Arguments:
        tables (dict[str, pandas.DataFrame]): valid scenario tables

    Returns:
        dict[str, pandas.DataFrame]: copies with typed columns.
    """
    typed = {name: table.copy() for name, table in tables.items()}
    for name, columns in NUMERIC_COLUMNS.items():
        for column in columns:
            cells = typed[name][column].replace("", None)
            typed[name][column] = pd.to_numeric(cells).astype(float)
    for name, columns in BOOLEAN_COLUMNS.items():
        for column in columns:
            typed[name][column] = typed[name][column].str.lower() == "true"
    return typed


def load_scenarios(folder=SCENARIO_DIR):
    """
    Loads all scenario CSVs and stops with every problem listed if any is
    invalid.

    Arguments:
        folder (pathlib.Path): folder holding the CSVs

    Returns:
        dict[str, pandas.DataFrame]: table name to typed table.
    """
    tables = {name: read_table(name, folder) for name in COLUMNS}
    problems = find_scenario_problems(tables, set(load_config("countries")))
    if problems:
        raise ValueError("Invalid scenario files:\n" + "\n".join(problems))
    return convert_types(tables)


def lever_share(lever, supply):
    """
    Turns a policy lever into a national-equivalent share: meals per year x
    animal protein per meal x shift share, over the yearly supply of the
    animal protein replaced.

    Arguments:
        lever (pandas.Series): a typed policy_levers.csv row
        supply (float): yearly animal protein supply (g)

    Returns:
        float: fraction of animal protein replaced.
    """
    grams = (
        lever["meals_per_year"]
        * lever["animal_protein_g_per_meal"]
        * lever["shift_share"]
    )
    return grams / supply


def resolve_levers(tables, supply):
    """
    Fills the share of every policy lever scenario from its levers; a
    scenario naming several levers adds up their shares.

    Arguments:
        tables (dict[str, pandas.DataFrame]): output of load_scenarios
        supply (dict[bool, float]): yearly animal protein supply (g), with
            fish (True) and without (False)

    Returns:
        dict[str, pandas.DataFrame]: the tables, scenarios with shares filled.
    """
    levers = tables["policy_levers"].set_index("id")
    named = tables["scenarios"].copy()
    for i, row in named[named["type"] == "policy_lever"].iterrows():
        total = supply[row["include_aquatic"]]
        shares = [lever_share(levers.loc[n], total) for n in references(row)]
        named.loc[i, "share"] = sum(shares)
    return {**tables, "scenarios": named}


def named_scenarios(tables, iso3):
    """
    Selects the named scenarios of one country.

    Arguments:
        tables (dict[str, pandas.DataFrame]): output of load_scenarios
        iso3 (str): the country

    Returns:
        pandas.DataFrame: the country's rows of scenarios.csv.
    """
    named = tables["scenarios"]
    return named[named["country"] == iso3]


def model_runs(tables, iso3):
    """
    Lists every share run the model needs for one country: the slider
    positions plus the country's named scenarios that have a share (share
    scenarios and resolved policy levers), without duplicates. Shares are
    rounded to the resolution of the scenario ids (1e-6).

    Arguments:
        tables (dict[str, pandas.DataFrame]): output of load_scenarios
        iso3 (str): the country

    Returns:
        pandas.DataFrame: one row per run with the SWEEP_KEY columns.
    """
    named = named_scenarios(tables, iso3)
    named = named[named["share"].notna()]
    runs = pd.concat([tables["share_sweep"][SWEEP_KEY], named[SWEEP_KEY]])
    runs = runs.assign(share=runs["share"].astype(float).round(SHARE_DIGITS))
    return runs.drop_duplicates().reset_index(drop=True)
