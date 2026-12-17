"""Tests for src/commodity_tree.py and config/commodity_tree.csv."""

import pytest

from src import commodity_tree as ct

HEADER = "item_code,item,parent_code,parent,link,source,note"
VALID = [
    HEADER,
    "49,Malt,44,Barley,product,FAO 2000 (TCF),",
    "51,Beer,49,Malt,product,FAOSTAT item name,",
    "162,Raw sugar,156,Sugar cane,alternative,FAO 2000 (TCF),",
    "162,Raw sugar,157,Sugar beet,alternative,FAO 2000 (TCF),",
    "22,Pastry,16,Flour,main_ingredient,ASSUMPTION,",
]


def problems_for(tmp_path, lines, known=None):
    """
    Writes a tree CSV and lists the problems the checks find.

    Arguments:
        tmp_path (pathlib.Path): a temporary folder
        lines (list[str]): the CSV lines
        known (set[int] | None): item codes with production

    Returns:
        list[str]: the problems found.
    """
    path = tmp_path / "commodity_tree.csv"
    path.write_text("\n".join(lines) + "\n")
    return ct.find_tree_problems(ct.read_tree(path), known)


def test_valid_tree_loads_with_parents(tmp_path):
    """
    Tests that a valid tree loads and maps items to their parents.
    """
    path = tmp_path / "commodity_tree.csv"
    path.write_text("\n".join(VALID) + "\n")
    parents = ct.parents_of(ct.load_tree(path=path))
    assert parents == {49: [44], 51: [49], 162: [156, 157], 22: [16]}


def test_bad_cells_report_spreadsheet_row(tmp_path):
    """
    Tests that a bad link, a non-code and a missing source are located.
    """
    lines = [HEADER, "49,Malt,4x,Barley,made_from,,"]
    problems = problems_for(tmp_path, lines)
    assert "commodity_tree.csv row 2, column parent_code: '4x' is not a code" in (
        problems
    )
    assert any("row 2, column link" in p for p in problems)
    assert "commodity_tree.csv row 2, column source: empty" in problems


def test_link_rules_per_item(tmp_path):
    """
    Tests that a product needs exactly one row and alternatives at least two.
    """
    lines = [
        HEADER,
        "49,Malt,44,Barley,product,S,",
        "49,Malt,15,Wheat,product,S,",
        "162,Raw sugar,156,Sugar cane,alternative,S,",
    ]
    problems = problems_for(tmp_path, lines)
    assert "item 49: several rows need link 'alternative'" in problems
    assert "item 162: 'alternative' needs two or more parents" in problems


def test_cycles_and_unknown_codes_are_reported(tmp_path):
    """
    Tests that a loop and a code without production are both found.
    """
    lines = [HEADER, "1,A,2,B,product,S,", "2,B,1,A,product,S,"]
    problems = problems_for(tmp_path, lines, known={1})
    assert "items [1, 2] are on or depend on a cycle" in problems
    assert "commodity_tree.csv row 2, column parent_code: no FAOSTAT production" in (
        problems
    )


def test_items_on_cycles_ignores_shared_parents():
    """
    Tests that two items sharing a parent are not mistaken for a cycle.
    """
    assert ct.items_on_cycles({2: [1], 3: [1], 4: [2, 3]}) == []
    assert ct.items_on_cycles({2: [3], 3: [2], 4: [2]}) == [2, 3, 4]


def test_with_ancestors_collects_whole_chain():
    """
    Tests that beer pulls in malt and barley.
    """
    assert ct.with_ancestors([51], {51: [49], 49: [44]}) == {51, 49, 44}


def test_repo_tree_is_valid():
    """
    Tests that the real commodity tree passes all checks.
    """
    tree = ct.load_tree()
    assert len(tree) > 300
    with pytest.raises(KeyError):
        ct.parents_of(tree)[15]
