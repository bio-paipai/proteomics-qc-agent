from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from ..config import M01Config
from ..plot_helpers import SCIENTIFIC_COLORS, apply_publication_style, sample_display_labels
from .common import group_color_lookup, ordered_samples, sample_metadata_frame, save_figure


def build_identification_summary_table(
    numeric: pd.DataFrame,
    missing_fraction: pd.Series,
    sample_medians: pd.Series,
    median_correlation: pd.Series,
    meta: pd.DataFrame | None,
) -> pd.DataFrame:
    sample_ids = list(numeric.columns.astype(str))
    summary = sample_metadata_frame(sample_ids, meta)
    summary["identified_features"] = [int(numeric[sample_id].notna().sum()) for sample_id in sample_ids]
    summary["missing_fraction"] = [float(missing_fraction.get(sample_id, 0.0)) for sample_id in sample_ids]
    summary["median_log2_intensity"] = [float(sample_medians.get(sample_id, np.nan)) for sample_id in sample_ids]
    summary["median_pairwise_correlation"] = [
        float(median_correlation.get(sample_id, np.nan)) for sample_id in sample_ids
    ]
    return summary


def write_identification_summary_table(summary: pd.DataFrame, tables_dir: Path) -> str:
    output_path = tables_dir / "M00_sample_identification_counts.csv"
    summary.to_csv(output_path, index=False)
    return str(output_path)


def plot_initial_qc_intensity_distribution(
    numeric_matrix: pd.DataFrame,
    meta: pd.DataFrame | None,
    config: M01Config,
    output_path: str,
) -> list[str]:
    ordered = ordered_samples(numeric_matrix.columns.astype(str).tolist(), meta)
    display_map = sample_display_labels(ordered)
    colors, _ = group_color_lookup(ordered, meta)
    box_data = [numeric_matrix[sample_id].dropna().to_numpy(dtype=float) for sample_id in ordered]
    fig, ax = plt.subplots(figsize=(10.5, 5.0))
    boxplot = ax.boxplot(
        box_data,
        patch_artist=True,
        widths=0.6,
        medianprops={"color": "#111827", "linewidth": 1.2},
        whiskerprops={"color": "#6B7280", "linewidth": 0.9},
        capprops={"color": "#6B7280", "linewidth": 0.9},
        flierprops={
            "marker": "o",
            "markerfacecolor": SCIENTIFIC_COLORS["neutral"],
            "markeredgecolor": SCIENTIFIC_COLORS["neutral"],
            "markersize": 2.5,
            "alpha": 0.35,
        },
    )
    for patch, color in zip(boxplot["boxes"], colors):
        patch.set_facecolor(color)
        patch.set_alpha(0.85)
        patch.set_edgecolor("white")
        patch.set_linewidth(0.9)
    ax.set_xticks(range(1, len(ordered) + 1))
    ax.set_xticklabels([display_map[sample_id] for sample_id in ordered], rotation=35, ha="right")
    ax.set_ylabel("Log2 intensity")
    ax.set_title("M00D Intensity distribution")
    apply_publication_style(ax, grid_axis="y")
    return save_figure(fig, output_path, config)
