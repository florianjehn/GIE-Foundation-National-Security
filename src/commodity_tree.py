"""
Loads and checks the commodity tree in config/commodity_tree.csv: which crop
or livestock product each processed FAOSTAT item is made from.

The tree is edited by hand, so every row is checked and all problems are
reported at once, with spreadsheet row and column, before the model runs.
config/README.md documents the columns and link types.
"""

import pandas as pd

from src.config import CONFIG_DIR

TREE_PATH = CONFIG_DIR / "commodity_tree.csv"
COLUMNS = ["item_code", "item", "parent_code", "parent", "link", "source", "note"]
SINGLE_LINKS = {"product", "main_ingredient"}
LINKS = SINGLE_LINKS | {"alternative"}


def read_tree(path=TREE_PATH):
    """
    Reads the commodity tree CSV as text, with blank cells as empty strings.

    Arguments:
        path (pathlib.Path): the CSV file

    Returns:
        pandas.DataFrame: the tree, all cells stripped strings.
    """
    tree = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8")
    tree.columns = tree.columns.str.strip()
    return tree.apply(lambda column: column.str.strip())


def where(index, column):
    """
    Formats the location of a cell for error messages (spreadsheet row numbers).

    Arguments:
        index (int): zero-based data row index
        column (str): column name

    Returns:
        str: e.g. "commodity_tree.csv row 3, column link".
    """
    return f"commodity_tree.csv row {index + 2}, column {column}"


def check_cells(tree):
    """
    Lists empty required cells, non-integer codes and unknown link types.

    Arguments:
        tree (pandas.DataFrame): the tree as read by read_tree

    Returns:
        list[str]: one message per bad cell.
    """
    problems = []
    for i, row in tree.iterrows():
        for column in ["item_code", "parent_code"]:
            if not row[column].isdigit():
                problems.append(f"{where(i, column)}: '{row[column]}' is not a code")
        if row["link"] not in LINKS:
            problems.append(f"{where(i, 'link')}: use one of {sorted(LINKS)}")
        if row["source"] == "":
            problems.append(f"{where(i, 'source')}: empty")
        if row["item_code"] == row["parent_code"]:
            problems.append(f"{where(i, 'parent_code')}: item is its own parent")
    return problems


def check_links(tree):
    """
    Lists items whose rows disagree: an item has either one product or
    main_ingredient row, or two or more alternative rows.

    Arguments:
        tree (pandas.DataFrame): the tree with valid cells

    Returns:
        list[str]: one message per inconsistent item.
    """
    problems = []
    for code, rows in tree.groupby("item_code", sort=False):
        links = set(rows["link"])
        single = len(links & SINGLE_LINKS) > 0
        if single and len(rows) > 1:
            problems.append(f"item {code}: several rows need link 'alternative'")
        elif links == {"alternative"} and len(rows) < 2:
            problems.append(f"item {code}: 'alternative' needs two or more parents")
        if rows["parent_code"].duplicated().any():
            problems.append(f"item {code}: a parent is listed twice")
    return problems


def items_on_cycles(parents):
    """
    Finds the items that are their own ancestor or depend on one that is, by
    peeling off items whose parents are all resolved until none are left.

    Arguments:
        parents (dict[int, list[int]]): item code to parent codes

    Returns:
        list[int]: the unresolvable items, sorted; empty if there is no cycle.
    """
    pending = {item: set(ps) & set(parents) for item, ps in parents.items()}
    while True:
        ready = {item for item, ps in pending.items() if not ps}
        if not ready:
            return sorted(pending)
        pending = {
            item: ps - ready for item, ps in pending.items() if item not in ready
        }


def find_tree_problems(tree, known_items=None):
    """
    Runs every check on the commodity tree.

    Arguments:
        tree (pandas.DataFrame): the tree as read by read_tree
        known_items (set[int] | None): item codes with FAOSTAT production;
            if given, every code in the tree must be one of them

    Returns:
        list[str]: all problems found; empty if the tree is valid.
    """
    missing = [c for c in COLUMNS if c not in tree.columns]
    if missing:
        return [f"commodity_tree.csv: missing column {c}" for c in missing]
    problems = check_cells(tree)
    if problems:
        return problems
    problems += check_links(tree)
    if known_items is not None:
        for i, row in tree.iterrows():
            for column in ["item_code", "parent_code"]:
                if int(row[column]) not in known_items:
                    problems.append(f"{where(i, column)}: no FAOSTAT production")
    cycle = items_on_cycles(parents_of(tree))
    if cycle:
        problems.append(f"items {cycle} are on or depend on a cycle")
    return problems


def parents_of(tree):
    """
    Maps each processed item to its parent items.

    Arguments:
        tree (pandas.DataFrame): the tree (codes as text or integers)

    Returns:
        dict[int, list[int]]: item code to parent codes, in file order.
    """
    codes = tree[["item_code", "parent_code"]].astype(int)
    return codes.groupby("item_code", sort=False)["parent_code"].apply(list).to_dict()


def with_ancestors(items, parents):
    """
    Adds every ancestor to a set of items.

    Arguments:
        items (iterable[int]): item codes
        parents (dict[int, list[int]]): item code to parent codes

    Returns:
        set[int]: the items and all their ancestors.
    """
    found, stack = set(), list(items)
    while stack:
        item = stack.pop()
        if item not in found:
            found.add(item)
            stack.extend(parents.get(item, []))
    return found


def load_tree(known_items=None, path=TREE_PATH):
    """
    Loads the commodity tree and stops with every problem listed if it is
    invalid.

    Arguments:
        known_items (set[int] | None): item codes with FAOSTAT production
        path (pathlib.Path): the CSV file

    Returns:
        pandas.DataFrame: the tree with integer item and parent codes.
    """
    tree = read_tree(path)
    problems = find_tree_problems(tree, known_items)
    if problems:
        raise ValueError("Invalid commodity tree:\n" + "\n".join(problems))
    return tree.astype({"item_code": int, "parent_code": int})
