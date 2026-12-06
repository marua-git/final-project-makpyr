"""One chart style for every figure (report, slides, dashboard): same colours, thin marks, quiet axes.

Colours: a colour-blind-checked categorical order (blue, orange, aqua, ...); one colour always
means the same thing in every figure (COLOR_OF). Titles state the finding; axes carry units.
"""

from __future__ import annotations

import matplotlib as mpl
import matplotlib.pyplot as plt

from paths import FIGURES

SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
SEQUENTIAL = "Blues"          # magnitude (heatmaps): one hue, light -> dark
DIVERGING = "RdBu_r"          # correlations: blue <-> red, grey-white midpoint
INK, INK_2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
THRESHOLD = "#dc3c3d"         # NFR threshold lines (status 'critical'), always labelled

# fixed colour per entity, so 'en' or 'with_history' is the same colour in every chart
COLOR_OF = {
    "en": SERIES[0], "ru": SERIES[1], "kz": SERIES[2],
    "tesseract": SERIES[0], "easyocr": SERIES[1],
    "qwen2.5vl:7b": SERIES[0], "qwen2.5vl:3b": SERIES[1],
    "no_history": SERIES[0], "with_history": SERIES[1],
    "auto": SERIES[0], "given": SERIES[1],
    "blur": SERIES[0], "dark": SERIES[1], "tilt": SERIES[2], "none": "#9c9c9c",
}

LABEL_RU = {
    "en": "англ.", "ru": "рус.", "kz": "каз.",
    "no_history": "без истории", "with_history": "с историей",
    "auto": "язык: авто", "given": "язык: задан",
    "none": "нет", "blur": "размытие", "dark": "темнота", "tilt": "наклон",
    "read_text": "прочитай", "what_is": "что это", "count": "сколько", "purpose": "для чего",
    "clean": "без шума",
}


def setup():
    mpl.rcParams.update({
        "figure.dpi": 110, "savefig.dpi": 200, "savefig.bbox": "tight",
        "font.size": 10, "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlelocation": "left",
        "axes.edgecolor": AXIS, "axes.labelcolor": INK_2, "xtick.color": INK_2, "ytick.color": INK_2,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.prop_cycle": mpl.cycler(color=SERIES), "lines.linewidth": 2,
        "legend.frameon": False, "text.color": INK,
    })


def save(fig, name: str):
    """Every figure goes to reports/figures/ as PNG (rule: figures only from code)."""
    FIGURES.mkdir(parents=True, exist_ok=True)
    path = FIGURES / f"{name}.png"
    fig.savefig(path)
    try:  # also show the figure under the cell when running inside Jupyter (no-op in plain Python)
        from IPython import get_ipython
        from IPython.display import display
        if get_ipython() is not None:
            display(fig)
    except ImportError:
        pass
    plt.close(fig)
    return path


def threshold_line(ax, x=None, y=None, text=""):
    """Labelled NFR threshold: colour never carries the meaning alone."""
    if x is not None:
        ax.axvline(x, color=THRESHOLD, lw=1.2, ls="--")
        ax.annotate(text, (x, 1), xycoords=("data", "axes fraction"), xytext=(4, -12),
                    textcoords="offset points", color=THRESHOLD, fontsize=9)
    if y is not None:
        ax.axhline(y, color=THRESHOLD, lw=1.2, ls="--")
        ax.annotate(text, (0, y), xycoords=("axes fraction", "data"), xytext=(4, 4),
                    textcoords="offset points", color=THRESHOLD, fontsize=9)
