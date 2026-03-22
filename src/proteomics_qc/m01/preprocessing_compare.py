from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd

from ..config import M01Config
from ..plot_helpers import SCIENTIFIC_COLORS, apply_publication_style, sample_display_labels
from .common import save_figure


def plot_preprocessing_qc_compare(
    before_matrix: pd.DataFrame,
    after_matrix: pd.DataFrame,
    config: M01Config,
    output_path: str,
) -> list[str]:
    before_medians = before_matrix.median(axis=0, skipna=True)
    after_medians = after_matrix.median(axis=0, skipna=True)
    display_map = sample_display_labels(before_medians.index.tolist())
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.5))
    axes[0].scatter(
        before_medians,
        after_medians,
        color=SCIENTIFIC_COLORS["accent"],
        s=55,
        edgecolors="black",
        linewidths=0.4,
    )
    if not before_medians.empty:
        min_value = min(before_medians.min(), after_medians.min())
        max_value = max(before_medians.max(), after_medians.max())
        axes[0].plot(
            [min_value, max_value],
            [min_value, max_value],
            linestyle="--",
            color=SCIENTIFIC_COLORS["neutral"],
            linewidth=1.0,
        )
    axes[0].set_xlabel("Before normalization")
    axes[0].set_ylabel("After normalization")
    axes[0].set_title("Sample median shift")
    apply_publication_style(axes[0], grid_axis="both")
    positions = range(len(before_medians.index))
    axes[1].bar(
        positions,
        before_matrix.notna().sum(axis=0),
        color=SCIENTIFIC_COLORS["secondary"],
        label="Before",
        edgecolor="white",
        linewidth=0.8,
    )
    axes[1].bar(
        positions,
        after_matrix.notna().sum(axis=0),
        color=SCIENTIFIC_COLORS["primary"],
        alpha=0.75,
        label="After",
        edgecolor="white",
        linewidth=0.8,
    )
    axes[1].set_xticks(list(positions))
    axes[1].set_xticklabels([display_map[sample] for sample in before_medians.index], rotation=35, ha="right")
    axes[1].legend()
    axes[1].set_title("Identifications per sample")
    apply_publication_style(axes[1], grid_axis="y")
    return save_figure(fig, output_path, config)
