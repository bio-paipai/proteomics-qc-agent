from __future__ import annotations

import matplotlib.pyplot as plt

from ..config import M01Config
from ..plot_helpers import finalize_figure


def save_figure(fig: plt.Figure, output_base: str, config: M01Config) -> list[str]:
    paths: list[str] = []
    finalize_figure(fig)
    for fmt in config.figure_formats:
        path = f"{output_base}.{fmt}"
        fig.savefig(path, dpi=config.figure_dpi, bbox_inches="tight", facecolor="white")
        paths.append(path)
    plt.close(fig)
    return paths
