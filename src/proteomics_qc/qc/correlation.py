from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from ..config import M01Config
from ..plot_helpers import apply_publication_style, sample_display_labels
from .common import ordered_samples, save_figure


def compute_correlation_matrix(numeric: pd.DataFrame) -> pd.DataFrame:
    correlation_matrix = numeric.corr(method="pearson")
    if correlation_matrix.empty and not numeric.empty:
        correlation_matrix = pd.DataFrame(
            np.eye(len(numeric.columns)),
            index=numeric.columns,
            columns=numeric.columns,
        )
    correlation_matrix = correlation_matrix.fillna(0.0)
    for sample_id in correlation_matrix.columns:
        correlation_matrix.loc[sample_id, sample_id] = 1.0
    return correlation_matrix


def median_pairwise_correlation(correlation_matrix: pd.DataFrame) -> pd.Series:
    medians: dict[str, float] = {}
    for sample_id in correlation_matrix.columns:
        off_diagonal = correlation_matrix.loc[sample_id].drop(labels=[sample_id], errors="ignore").dropna()
        medians[str(sample_id)] = float(off_diagonal.median()) if not off_diagonal.empty else 1.0
    return pd.Series(medians, dtype=float)


def plot_initial_qc_correlation(
    correlation_matrix: pd.DataFrame,
    meta: pd.DataFrame | None,
    config: M01Config,
    output_path: str,
) -> list[str]:
    ordered = ordered_samples(correlation_matrix.columns.tolist(), meta)
    display_map = sample_display_labels(ordered)
    ordered_matrix = correlation_matrix.loc[ordered, ordered]
    fig, ax = plt.subplots(figsize=(6.8, 5.8))
    image = ax.imshow(ordered_matrix.to_numpy(dtype=float), vmin=-1.0, vmax=1.0, cmap="RdBu_r")
    ax.set_xticks(range(len(ordered)))
    ax.set_xticklabels([display_map[sample_id] for sample_id in ordered], rotation=35, ha="right")
    ax.set_yticks(range(len(ordered)))
    ax.set_yticklabels([display_map[sample_id] for sample_id in ordered])
    ax.set_title("M00B Sample correlation")
    fig.colorbar(image, ax=ax, fraction=0.046, pad=0.04, label="Pearson r")
    apply_publication_style(ax, grid_axis="none")
    if len(ordered) <= 12:
        for row_idx, row_id in enumerate(ordered):
            for col_idx, col_id in enumerate(ordered):
                value = float(ordered_matrix.loc[row_id, col_id])
                text_color = "white" if abs(value) > 0.45 else "#1F2937"
                ax.text(col_idx, row_idx, f"{value:.2f}", ha="center", va="center", fontsize=7, color=text_color)
    return save_figure(fig, output_path, config)


def write_correlation_table(correlation_matrix: pd.DataFrame, tables_dir: Path) -> str:
    output_path = tables_dir / "M00_sample_correlation_matrix.csv"
    export = correlation_matrix.copy()
    export.index = export.index.astype(str)
    export.columns = export.columns.astype(str)
    export.to_csv(output_path, index_label="sample_id")
    return str(output_path)
