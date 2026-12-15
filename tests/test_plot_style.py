"""Tests for src/plot_style.py."""

import matplotlib

matplotlib.use("Agg")

import matplotlib as mpl  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import to_hex  # noqa: E402

from src import plot_style  # noqa: E402


def test_use_style_sets_gie_tokens():
    """
    Tests that the style applies the stone background and the GIE color order.
    """
    plot_style.use_style()
    cycle = [c["color"].lower() for c in mpl.rcParams["axes.prop_cycle"]]
    assert to_hex(mpl.rcParams["axes.facecolor"]) == plot_style.STONE.lower()
    assert cycle == [c.lower() for c in plot_style.CATEGORICAL]


def test_use_style_white_background():
    """
    Tests that the print variant switches figure and axes to white.
    """
    plot_style.use_style(background="white")
    assert to_hex(mpl.rcParams["figure.facecolor"]) == "#ffffff"
    assert to_hex(mpl.rcParams["axes.facecolor"]) == "#ffffff"


def test_colormaps_run_from_first_to_last_token():
    """
    Tests that the registered colormaps start and end on the right tokens.
    """
    plot_style.register_colormaps()
    for name, colors in plot_style.COLORMAPS.items():
        cmap = mpl.colormaps[name]
        assert to_hex(cmap(0.0)) == colors[0].lower()
        assert to_hex(cmap(1.0)) == colors[-1].lower()


def test_style_has_no_box_ticks_or_vertical_grid():
    """
    Tests the GIE axis rules: no box, no tick marks, horizontal grid only.
    """
    plot_style.use_style()
    rc = mpl.rcParams
    assert not (rc["axes.spines.top"] or rc["axes.spines.right"])
    assert rc["xtick.major.size"] == 0 and rc["ytick.major.size"] == 0
    assert rc["axes.grid.axis"] == "y"


def test_has_font():
    """
    Tests that has_font finds a bundled font and rejects a made-up one.
    """
    assert plot_style.has_font("DejaVu Sans")
    assert not plot_style.has_font("No Such Font 123")


def test_save_figure_writes_png_and_svg(tmp_path):
    """
    Tests that save_figure writes both formats into a new folder.
    """
    fig, _ = plt.subplots()
    paths = plot_style.save_figure(fig, "demo", tmp_path / "out")
    plt.close(fig)
    assert [p.name for p in paths] == ["demo.png", "demo.svg"]
    assert all(p.stat().st_size > 0 for p in paths)
