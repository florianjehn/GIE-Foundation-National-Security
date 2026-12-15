"""Paths and config loading shared by all modules."""

from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = REPO_ROOT / "config"
DATA_RAW = REPO_ROOT / "data" / "raw"
DATA_PROCESSED = REPO_ROOT / "data" / "processed"
RESULTS = REPO_ROOT / "results"
FIGURES = RESULTS / "figures"

REQUIRED_PARAMETER_FIELDS = ("value", "unit", "source")
ASSUMPTION_MARKER = "ASSUMPTION"


def load_config(name, config_dir=CONFIG_DIR):
    """
    Loads one YAML file from the config folder.

    Arguments:
        name (str): file name without extension, e.g. "parameters"
        config_dir (pathlib.Path): folder holding the YAML files

    Returns:
        dict: the parsed YAML content.
    """
    with open(config_dir / f"{name}.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def find_parameter_problems(parameters):
    """
    Lists parameters that lack a required field or an assumption note.

    Arguments:
        parameters (dict): parameter name to entry, as in parameters.yaml

    Returns:
        list[str]: one message per problem; empty if all entries are valid.
    """
    problems = []
    for name, entry in parameters.items():
        if not isinstance(entry, dict):
            problems.append(f"{name}: entry is not a mapping")
            continue
        for field in REQUIRED_PARAMETER_FIELDS:
            if entry.get(field) in (None, ""):
                problems.append(f"{name}: missing {field}")
        if is_assumption(entry) and not entry.get("note"):
            problems.append(f"{name}: assumption without note")
    return problems


def is_assumption(entry):
    """
    Tells whether a parameter entry is an unsourced assumption.

    Arguments:
        entry (dict): one parameter entry from parameters.yaml

    Returns:
        bool: True if its source starts with the assumption marker.
    """
    return str(entry.get("source", "")).startswith(ASSUMPTION_MARKER)


def load_parameters(config_dir=CONFIG_DIR):
    """
    Loads parameters.yaml and stops if any entry is malformed.

    Arguments:
        config_dir (pathlib.Path): folder holding the YAML files

    Returns:
        dict: parameter name to entry.
    """
    parameters = load_config("parameters", config_dir)
    problems = find_parameter_problems(parameters)
    if problems:
        raise ValueError("Invalid parameters.yaml:\n" + "\n".join(problems))
    return parameters


def get_value(parameters, name):
    """
    Returns the value of one parameter.

    Arguments:
        parameters (dict): parameter name to entry, from load_parameters
        name (str): the parameter to look up

    Returns:
        float | list: the parameter's value.
    """
    return parameters[name]["value"]


def print_assumptions(parameters, names):
    """
    Prints the unsourced assumptions among the parameters a module used.

    Arguments:
        parameters (dict): parameter name to entry, from load_parameters
        names (list[str]): the parameters the module used

    Returns:
        list[str]: the names that are assumptions.
    """
    assumptions = [name for name in names if is_assumption(parameters[name])]
    for name in assumptions:
        entry = parameters[name]
        print(f"ASSUMPTION {name} = {entry['value']} {entry['unit']}: {entry['note']}")
    return assumptions
