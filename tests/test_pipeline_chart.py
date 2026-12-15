"""Keeps the flow chart in docs/pipeline.md in step with the code."""

import re

from src.config import REPO_ROOT

CHART = REPO_ROOT / "docs" / "pipeline.md"
STATUSES = {"built", "progress", "todo"}
NON_MODULE_PATHS = {"site": REPO_ROOT / "site" / "index.html"}


def read_mermaid_block():
    """
    Reads the Mermaid code block from docs/pipeline.md.

    Returns:
        str: the chart source between the mermaid fences.
    """
    text = CHART.read_text(encoding="utf-8")
    match = re.search(r"```mermaid\n(.*?)```", text, re.DOTALL)
    assert match, "docs/pipeline.md has no mermaid block"
    return match.group(1)


def read_status_classes(chart):
    """
    Collects the node ids assigned to each status class.

    Arguments:
        chart (str): the Mermaid source

    Returns:
        dict[str, str]: node id to status, for status classes only.
    """
    status = {}
    for ids, name in re.findall(r"^\s*class\s+([\w,]+)\s+(\w+)\s*$", chart, re.M):
        if name in STATUSES:
            status.update({node: name for node in ids.split(",")})
    return status


def read_defined_nodes(chart):
    """
    Collects the ids of all nodes the chart defines with a label.

    Arguments:
        chart (str): the Mermaid source

    Returns:
        set[str]: the node ids.
    """
    return set(re.findall(r"^\s*(\w+)[\[\(/]", chart, re.M))


def module_path(node):
    """
    Maps a chart node to the file whose existence marks it as started.

    Arguments:
        node (str): the node id

    Returns:
        pathlib.Path: the file path.
    """
    return NON_MODULE_PATHS.get(node, REPO_ROOT / "src" / f"{node}.py")


def source_modules():
    """
    Lists the Python modules in src/.

    Returns:
        set[str]: module names without extension.
    """
    return {p.stem for p in (REPO_ROOT / "src").glob("*.py") if p.stem != "__init__"}


def test_every_status_node_is_defined():
    """
    Tests that each node with a status is drawn in the chart.
    """
    chart = read_mermaid_block()
    missing = set(read_status_classes(chart)) - read_defined_nodes(chart)
    assert not missing, f"status set for undrawn nodes: {sorted(missing)}"


def test_every_module_is_in_the_chart():
    """
    Tests that every module in src/ has a status in the chart.
    """
    status = read_status_classes(read_mermaid_block())
    missing = source_modules() - set(status)
    assert not missing, f"add these modules to docs/pipeline.md: {sorted(missing)}"


def test_status_matches_files():
    """
    Tests that built/in-progress nodes exist and to-do nodes do not.
    """
    wrong = []
    for node, status in read_status_classes(read_mermaid_block()).items():
        exists = module_path(node).exists()
        if exists != (status != "todo"):
            wrong.append(f"{node} is '{status}' but exists={exists}")
    assert not wrong, "update docs/pipeline.md:\n" + "\n".join(wrong)
