"""Tests for src/scenarios.py and the CSVs in config/scenarios/."""

import pandas as pd
import pytest

from src import scenarios

VALID = {
    "scenarios": [
        "id,country,name,type,share,reference,include_aquatic,mix,"
        "stop_livestock_exports,description,source",
        "half,USA,Half replaced,share,0.5,,false,current,false,Half of land,Test",
        "eat,USA,EAT-Lancet,guideline_diet,,eat_lancet,false,current,false,Ref,Test",
        "meals,USA,Federal meals,policy_lever,,federal,TRUE,eat_lancet,false,L,Test",
    ],
    "policy_levers": [
        "id,name,meals_per_year,animal_protein_g_per_meal,shift_share,source,note",
        "federal,Federal meals,1000000,20,0.05,Test,",
    ],
    "guideline_diets": [
        "diet,food_group,g_per_day,source",
        "eat_lancet,Legumes,75,Willett et al. 2019",
        "eat_lancet,Red meat,14,Willett et al. 2019",
    ],
    "share_sweep": [
        "share,include_aquatic,mix,stop_livestock_exports",
        "0,true,current,false",
        "0.5,true,current,false",
        "1,False,eat_lancet,false",
    ],
    "substitute_mixes": [
        "mix,group,g_per_day,source,note",
        "eat_lancet,pulses,50,Willett et al. 2019,",
        "eat_lancet,soybeans,25,Willett et al. 2019,",
    ],
}


def write_tables(folder, **changes):
    """
    Writes the valid example tables, with some tables replaced.

    Arguments:
        folder (pathlib.Path): where to write the CSVs
        **changes (list[str]): table name to replacement lines

    Returns:
        pathlib.Path: the folder.
    """
    for name, lines in {**VALID, **changes}.items():
        (folder / f"{name}.csv").write_text("\n".join(lines) + "\n")
    return folder


def problems_for(folder, **changes):
    """
    Lists the problems the checks find after changing some tables.

    Arguments:
        folder (pathlib.Path): a temporary folder
        **changes (list[str]): table name to replacement lines

    Returns:
        list[str]: the problems found.
    """
    write_tables(folder, **changes)
    tables = {name: scenarios.read_table(name, folder) for name in scenarios.COLUMNS}
    return scenarios.find_scenario_problems(tables, {"USA", "DEU"})


def test_valid_tables_load_with_types(tmp_path):
    """
    Tests that valid tables load, with numbers and booleans converted.
    """
    tables = scenarios.load_scenarios(write_tables(tmp_path))
    rows = tables["scenarios"].set_index("id")
    assert rows.loc["half", "share"] == 0.5
    assert rows["share"].isna().sum() == 2
    assert list(rows["include_aquatic"]) == [False, False, True]
    assert tables["share_sweep"]["share"].tolist() == [0.0, 0.5, 1.0]
    assert tables["share_sweep"]["include_aquatic"].tolist() == [True, True, False]
    assert tables["policy_levers"]["shift_share"].iloc[0] == 0.05


def test_header_only_tables_are_valid(tmp_path):
    """
    Tests that tables with only a header row are allowed.
    """
    empty = {name: lines[:1] for name, lines in VALID.items()}
    assert problems_for(tmp_path, **empty) == []


def test_spaces_around_cells_are_ignored(tmp_path):
    """
    Tests that stray spaces from spreadsheet editing don't cause errors.
    """
    sweep = [
        "share , include_aquatic , mix , stop_livestock_exports",
        " 0.25 , true , current , false ",
    ]
    assert problems_for(tmp_path, share_sweep=sweep) == []


def test_missing_column_is_reported(tmp_path):
    """
    Tests that a deleted column is named in the message.
    """
    sweep = [
        "value,include_aquatic,mix,stop_livestock_exports",
        "0.5,true,current,false",
    ]
    assert problems_for(tmp_path, share_sweep=sweep) == [
        "share_sweep.csv: missing column share"
    ]


def test_bad_share_reports_spreadsheet_row(tmp_path):
    """
    Tests that an out-of-range share is located by spreadsheet row number.
    """
    rows = VALID["scenarios"][:1] + [
        "big,USA,Too big,share,1.5,,false,current,false,Wrong,Test",
    ]
    assert problems_for(tmp_path, scenarios=rows) == [
        "scenarios.csv row 2, column share: needs a number 0 to 1"
    ]


def test_unknown_reference_and_type_are_reported(tmp_path):
    """
    Tests that references to missing diets and unknown types are caught.
    """
    rows = VALID["scenarios"][:1] + [
        "a,USA,A,guideline_diet,,keto,false,current,false,Missing diet,Test",
        "b,USA,B,magic,,,false,current,false,Unknown type,Test",
    ]
    problems = problems_for(tmp_path, scenarios=rows)
    assert "scenarios.csv row 2, column reference: 'keto' not found" in problems[0]
    assert "scenarios.csv row 3, column type: 'magic' not in" in problems[1]


def test_all_problems_are_reported_together(tmp_path):
    """
    Tests that several problems in one file come back in one list.
    """
    rows = VALID["scenarios"][:1] + [
        "Bad Id,USA,,share,2,,maybe,current,false,No name,",
        "half,USA,Half,share,0.5,,false,current,false,Dup,Test",
        "half,USA,Half,share,0.5,,false,current,false,Dup,Test",
    ]
    problems = problems_for(tmp_path, scenarios=rows)
    assert "scenarios.csv row 2, column name: empty" in problems
    assert "scenarios.csv row 2, column source: empty" in problems
    assert any("'Bad Id' must be lowercase" in p for p in problems)
    assert "scenarios.csv row 4: duplicate id" in problems
    assert "scenarios.csv row 2, column include_aquatic: use true or false" in problems
    assert "scenarios.csv row 2, column share: needs a number 0 to 1" in problems


def test_policy_lever_numbers_are_checked(tmp_path):
    """
    Tests that lever numbers must be non-negative and the shift share a fraction.
    """
    levers = VALID["policy_levers"][:1] + [
        "federal,Federal meals,-5,abc,1.2,Test,",
    ]
    problems = problems_for(tmp_path, policy_levers=levers)
    assert len(problems) == 3
    assert all(p.startswith("policy_levers.csv row 2") for p in problems)


def test_duplicate_diet_food_group_and_sweep_share(tmp_path):
    """
    Tests the uniqueness checks of diets and the sweep.
    """
    diets = VALID["guideline_diets"] + ["eat_lancet,Legumes,80,Test"]
    sweep = [
        "share,include_aquatic,mix,stop_livestock_exports",
        "0.5,true,current,false",
        "0.5,true,current,false",
        "0.5,false,current,false",
    ]
    problems = problems_for(tmp_path, guideline_diets=diets, share_sweep=sweep)
    assert "guideline_diets.csv row 4: duplicate diet, food_group" in problems
    assert (
        "share_sweep.csv row 3: duplicate share, include_aquatic, mix, "
        "stop_livestock_exports" in problems
    )
    assert not any("share_sweep.csv row 4" in p for p in problems)


def test_bad_sweep_aquatic_flag_is_reported(tmp_path):
    """
    Tests that the sweep's include_aquatic column only accepts true or false.
    """
    sweep = [
        "share,include_aquatic,mix,stop_livestock_exports",
        "0.5,yes,current,false",
    ]
    assert problems_for(tmp_path, share_sweep=sweep) == [
        "share_sweep.csv row 2, column include_aquatic: use true or false"
    ]


def test_load_scenarios_raises_with_all_problems(tmp_path):
    """
    Tests that load_scenarios stops and lists the problems.
    """
    write_tables(
        tmp_path,
        share_sweep=[
            "share,include_aquatic,mix,stop_livestock_exports",
            "2,true,current,false",
        ],
    )
    with pytest.raises(ValueError, match="share_sweep.csv row 2, column share"):
        scenarios.load_scenarios(tmp_path)


def test_repo_scenarios_are_valid():
    """
    Tests that the real scenario CSVs pass all checks.
    """
    tables = scenarios.load_scenarios()
    sweep = tables["share_sweep"]
    assert sweep["share"].min() == 0 and sweep["share"].max() == 1
    assert len(sweep) == 404
    assert sweep.groupby("mix").size().to_dict() == {"current": 202, "eat_lancet": 202}
    percents = sorted(set((100 * sweep["share"]).round().astype(int)))
    assert percents == list(range(101))


def test_unknown_mix_and_bad_mix_group_are_reported(tmp_path):
    """
    Tests that a slider row naming no defined mix, a mix group outside the
    substitute mix, and a mix named "current" are reported.
    """
    sweep = [
        "share,include_aquatic,mix,stop_livestock_exports",
        "0.5,true,soy_heavy,false",
    ]
    mixes = [
        "mix,group,g_per_day,source,note",
        "eat_lancet,bovine_meat,10,Test,",
        "current,pulses,10,Test,",
    ]
    problems = problems_for(tmp_path, share_sweep=sweep, substitute_mixes=mixes)
    assert problems == [
        "substitute_mixes.csv row 2, column group: not a plant_protein group",
        "substitute_mixes.csv row 3, column mix: 'current' is reserved",
        "share_sweep.csv row 2, column mix: 'soy_heavy' is not a mix",
    ]


def test_unquoted_comma_stops_with_row_number(tmp_path):
    """
    Tests that a row with an unquoted comma (one cell too many) is named.
    """
    mixes = ["mix,group,g_per_day,source,note", "eat_lancet,pulses,50,Test,a, b"]
    write_tables(tmp_path, substitute_mixes=mixes)
    with pytest.raises(ValueError, match=r"substitute_mixes.csv rows \[2\]"):
        scenarios.read_table("substitute_mixes", tmp_path)


def test_model_runs_add_named_share_scenarios_once(tmp_path):
    """
    Tests that named share scenarios join the slider runs, guideline and
    policy rows do not, and a named share already on the slider is not
    repeated.
    """
    named = VALID["scenarios"] + [
        "again,USA,Half again,share,0.5,,true,current,false,Same as slider,Test"
    ]
    tables = scenarios.load_scenarios(write_tables(tmp_path, scenarios=named))
    runs = scenarios.model_runs(tables, "USA")
    assert len(runs) == 4
    assert runs.iloc[-1].to_dict() == {
        "share": 0.5,
        "include_aquatic": False,
        "mix": "current",
        "stop_livestock_exports": False,
    }


def test_unknown_country_is_reported(tmp_path):
    """
    Tests that a named scenario for a country without config is caught.
    """
    rows = VALID["scenarios"][:1] + [
        "fr,FRA,France half,share,0.5,,true,current,false,Half,Test",
    ]
    assert problems_for(tmp_path, scenarios=rows) == [
        "scenarios.csv row 2, column country: 'FRA' is not in countries.yaml"
    ]


def test_model_runs_and_named_scenarios_keep_one_country(tmp_path):
    """
    Tests that named scenarios of another country neither run nor list.
    """
    named = VALID["scenarios"] + [
        "de,DEU,German third,share,0.33,,true,current,false,A third,Test"
    ]
    write_tables(tmp_path, scenarios=named)
    tables = {name: scenarios.read_table(name, tmp_path) for name in scenarios.COLUMNS}
    tables = scenarios.convert_types(tables)
    assert 0.33 not in scenarios.model_runs(tables, "USA")["share"].tolist()
    assert 0.33 in scenarios.model_runs(tables, "DEU")["share"].tolist()
    assert list(scenarios.named_scenarios(tables, "DEU")["id"]) == ["de"]


def test_lever_share_is_protein_shifted_over_supply():
    """
    Tests 1000 meals x 20 g x 5 % = 1000 g against a supply of 1e6 g.
    """
    lever = {
        "meals_per_year": 1000,
        "animal_protein_g_per_meal": 20,
        "shift_share": 0.05,
    }
    assert scenarios.lever_share(lever, 1e6) == pytest.approx(0.001)


def test_resolve_levers_fills_lever_shares_by_fish_setting(tmp_path):
    """
    Tests that the lever scenario (fish replaced) uses the supply with fish,
    and that share and guideline rows keep their shares.
    """
    tables = scenarios.load_scenarios(write_tables(tmp_path))
    resolved = scenarios.resolve_levers(tables, {True: 1e9, False: 5e8})
    rows = resolved["scenarios"].set_index("id")
    # federal: 1e6 meals x 20 g x 0.05 = 1e6 g over 1e9 g
    assert rows.loc["meals", "share"] == pytest.approx(0.001)
    assert rows.loc["half", "share"] == 0.5
    assert pd.isna(rows.loc["eat", "share"])
    assert pd.isna(tables["scenarios"].set_index("id").loc["meals", "share"])


def test_lever_scenario_can_join_several_levers(tmp_path):
    """
    Tests that "a+b" adds both levers' shares and an unknown lever in the
    list is reported.
    """
    levers = VALID["policy_levers"] + ["schools,Schools,2000000,10,0.05,Test,"]
    named = VALID["scenarios"] + [
        "both,USA,Both,policy_lever,,federal+schools,true,current,false,All,Test",
    ]
    write_tables(tmp_path, scenarios=named, policy_levers=levers)
    tables = scenarios.load_scenarios(tmp_path)
    resolved = scenarios.resolve_levers(tables, {True: 1e9, False: 5e8})
    # 1e6 g (federal) + 2e6 x 10 x 0.05 = 1e6 g (schools), over 1e9 g
    assert resolved["scenarios"].set_index("id").loc["both", "share"] == (
        pytest.approx(0.002)
    )
    bad = VALID["scenarios"][:1] + [
        "x,USA,X,policy_lever,,federal+nope,true,current,false,X,Test",
    ]
    problems = problems_for(tmp_path, scenarios=bad, policy_levers=levers)
    assert problems == [
        "scenarios.csv row 2, column reference: 'nope' not found in policy_levers.csv"
    ]
