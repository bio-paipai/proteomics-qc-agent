from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd

from ..config import M01Config
from ..plot_helpers import SCIENTIFIC_COLORS, apply_publication_style
from .common import save_figure


def compute_dynamic_range_stats(matrix: pd.DataFrame) -> dict:
    ranked = matrix.mean(axis=1, skipna=True).dropna().sort_values(ascending=False)
    dynamic_range = float(ranked.max() - ranked.min()) if not ranked.empty else 0.0
    return {
        "ranked_intensity": ranked,
        "dynamic_range_log2": dynamic_range,
        "dynamic_range_fold": int(round(2 ** dynamic_range)) if dynamic_range else 0,
        "total_proteins": int(ranked.shape[0]),
    }


def plot_dynamic_range(matrix: pd.DataFrame, config: M01Config, output_path: str) -> dict:
    stats = compute_dynamic_range_stats(matrix)
    ranked = pd.Series(stats["ranked_intensity"])
    fig, ax = plt.subplots(figsize=(8, 5))
    if not ranked.empty:
        ax.plot(range(1, len(ranked) + 1), ranked.values, color=SCIENTIFIC_COLORS["primary"], linewidth=1.8)
    ax.set_xlabel("Protein rank")
    ax.set_ylabel("Mean log2 intensity")
    ax.set_title("M01B Dynamic range")
    apply_publication_style(ax, grid_axis="y")
    save_figure(fig, output_path, config)
    return {
        "dynamic_range_log2": stats["dynamic_range_log2"],
        "dynamic_range_fold": stats["dynamic_range_fold"],
        "total_proteins": stats["total_proteins"],
    }
