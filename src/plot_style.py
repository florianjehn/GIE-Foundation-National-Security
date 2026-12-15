"""GIE Foundation chart style: colour tokens, colormaps and figure export."""

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.colors import LinearSegmentedColormap

from src.config import FIGURES, REPO_ROOT

STYLE_FILE = REPO_ROOT / "style" / "gie.mplstyle"

STONE = "#F4F4F3"
WHITE = "#FFFFFF"
TEAL = "#329190"
DEEP_TEAL = "#1F6463"
CHARCOAL = "#4F4F4F"
BLACK = "#000000"
MUTED = "#6B6B69"
HAIRLINE = "#D6D6D3"
TERRACOTTA = "#A8533B"
PALE_TEAL = "#A9D3D2"
TRAVERTINE = "#C9B99A"
CONTEXT_GREY = "#BDBDBA"

CATEGORICAL = [TEAL, TERRACOTTA, CHARCOAL, PALE_TEAL, TRAVERTINE]
SEQUENTIAL = [STONE, PALE_TEAL, TEAL, DEEP_TEAL]
DIVERGING = [TERRACOTTA, STONE, TEAL]
COLORMAPS = {"gie_sequential": SEQUENTIAL, "gie_diverging": DIVERGING}


def use_style(background="stone"):
    """
    Applies the GIE chart style and registers the GIE colormaps.

    Arguments:
        background (str): "stone" for slides and web, "white" for print

    Returns:
        None
    """
    plt.style.use(STYLE_FILE)
    if background == "white":
        mpl.rcParams["figure.facecolor"] = WHITE
        mpl.rcParams["axes.facecolor"] = WHITE
    register_colormaps()
    if not has_font("Roboto"):
        print("Roboto is not installed: falling back to Arial/Helvetica.")


def register_colormaps():
    """
    Registers the GIE sequential and diverging colormaps with matplotlib.

    Returns:
        None
    """
    for name, colors in COLORMAPS.items():
        if name not in mpl.colormaps:
            cmap = LinearSegmentedColormap.from_list(name, colors)
            mpl.colormaps.register(cmap)


def has_font(family):
    """
    Tells whether matplotlib can find a font family.

    Arguments:
        family (str): the font family name, e.g. "Roboto"

    Returns:
        bool: True if the family is installed.
    """
    return any(font.name == family for font in font_manager.fontManager.ttflist)


def save_figure(fig, name, folder=FIGURES):
    """
    Saves a figure as PNG (300 dpi) and SVG.

    Arguments:
        fig (matplotlib.figure.Figure): the figure to save
        name (str): file name without extension
        folder (pathlib.Path): output folder, created if missing

    Returns:
        list[pathlib.Path]: the paths written.
    """
    folder.mkdir(parents=True, exist_ok=True)
    paths = [folder / f"{name}.png", folder / f"{name}.svg"]
    for path in paths:
        fig.savefig(path)
    return paths
