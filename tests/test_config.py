"""Tests for src/config.py and the YAML files in config/."""

import re

import pytest

from src import config


def test_load_config_reads_yaml(tmp_path):
    """
    Tests that load_config parses a YAML file by name.
    """
    (tmp_path / "demo.yaml").write_text("a: 1\nb: [x, y]\n")
    assert config.load_config("demo", tmp_path) == {"a": 1, "b": ["x", "y"]}


def test_find_parameter_problems_accepts_valid_entry():
    """
    Tests that a complete, sourced entry passes.
    """
    params = {"p": {"value": 1.0, "unit": "t", "source": "Smith 2020, doi:x"}}
    assert config.find_parameter_problems(params) == []


def test_find_parameter_problems_flags_missing_fields():
    """
    Tests that missing value, unit and source are each reported.
    """
    problems = config.find_parameter_problems({"p": {"value": None}})
    assert problems == ["p: missing value", "p: missing unit", "p: missing source"]


def test_find_parameter_problems_keeps_zero_value():
    """
    Tests that a value of 0 counts as present.
    """
    params = {"p": {"value": 0, "unit": "t", "source": "Smith 2020"}}
    assert config.find_parameter_problems(params) == []


def test_find_parameter_problems_requires_note_for_assumption():
    """
    Tests that an assumption without a note is reported.
    """
    params = {"p": {"value": 1, "unit": "t", "source": "ASSUMPTION, ask Florian"}}
    assert config.find_parameter_problems(params) == ["p: assumption without note"]


def test_find_parameter_problems_flags_non_mapping():
    """
    Tests that an entry that is a bare number is reported.
    """
    assert config.find_parameter_problems({"p": 3}) == ["p: entry is not a mapping"]


def test_load_parameters_raises_on_invalid_file(tmp_path):
    """
    Tests that load_parameters stops on a malformed parameters.yaml.
    """
    (tmp_path / "parameters.yaml").write_text("p:\n  value: 1\n")
    with pytest.raises(ValueError, match="p: missing unit"):
        config.load_parameters(tmp_path)


def test_print_assumptions_returns_only_assumptions(capsys):
    """
    Tests that only assumption entries are printed and returned.
    """
    params = {
        "a": {"value": 1, "unit": "t", "source": "ASSUMPTION", "note": "why"},
        "b": {"value": 2, "unit": "t", "source": "Smith 2020"},
    }
    assert config.print_assumptions(params, ["a", "b"]) == ["a"]
    assert capsys.readouterr().out == "ASSUMPTION a = 1 t: why\n"


def test_get_value():
    """
    Tests that get_value returns the value field.
    """
    assert config.get_value({"p": {"value": 0.5}}, "p") == 0.5


def test_repo_parameters_are_valid():
    """
    Tests that the real parameters.yaml passes all checks.
    """
    assert config.load_parameters()


def test_risk_weights_sum_to_one():
    """
    Tests that the governance and alignment weights add up to 1.
    """
    params = config.load_parameters()
    total = config.get_value(params, "risk_weight_governance") + config.get_value(
        params, "risk_weight_alignment"
    )
    assert total == pytest.approx(1.0)


def test_countries_have_required_keys():
    """
    Tests that each country entry is keyed by ISO3 and has its settings.
    """
    countries = config.load_config("countries")
    for iso3, entry in countries.items():
        assert re.fullmatch(r"[A-Z]{3}", iso3)
        assert {"name", "m49_code", "base_years", "alignment_reference"} <= set(entry)


def test_hs_codes_are_four_digit_strings():
    """
    Tests that every HS code is a quoted 4-digit string with a description.
    """
    for group in config.load_config("hs_codes").values():
        for code, description in group.items():
            assert isinstance(code, str) and re.fullmatch(r"\d{4}", code)
            assert description


def test_share_grid_spans_zero_to_one():
    """
    Tests that the share grid covers 0 to 1 with 21 steps of 0.05.
    """
    grid = config.load_config("scenarios")["share_grid"]
    n_steps = round((grid["stop"] - grid["start"]) / grid["step"]) + 1
    assert (grid["start"], grid["stop"], n_steps) == (0.0, 1.0, 21)
