from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D

from ..config import M01Config
from ..plot_helpers import apply_publication_style, sample_display_labels
from .common import group_color_lookup, ordered_samples, sample_metadata_frame, save_figure


def compute_pca_projection(log_matrix: pd.DataFrame) -> tuple[pd.DataFrame, tuple[float, float]] | None:
    retained = log_matrix.loc[log_matrix.notna().mean(axis=1) >= 0.5].copy()
    if retained.empty:
        return None
    imputed = retained.apply(lambda row: row.fillna(row.median(skipna=True)), axis=1)
    imputed = imputed.dropna(axis=0, how="any")
    if imputed.empty or imputed.shape[1] < 2:
        return None
    sample_by_feature = imputed.T.to_numpy(dtype=float)
    sample_by_feature = sample_by_feature - sample_by_feature.mean(axis=0, keepdims=True)
    if np.allclose(sample_by_feature, 0):
        pc_frame = pd.DataFrame({"sample_id": imputed.columns.tolist(), "PC1": 0.0, "PC2": 0.0})
        return pc_frame, (0.0, 0.0)
    u, singular_values, _ = np.linalg.svd(sample_by_feature, full_matrices=False)
    scores = u * singular_values
    explained = singular_values ** 2
    explained = explained / explained.sum() if explained.sum() else explained
    pc_frame = pd.DataFrame(
        {
            "sample_id": imputed.columns.tolist(),
            "PC1": scores[:, 0] if scores.shape[1] >= 1 else np.zeros(sample_by_feature.shape[0]),
            "PC2": scores[:, 1] if scores.shape[1] >= 2 else np.zeros(sample_by_feature.shape[0]),
        }
    )
    return pc_frame, (
        float(explained[0]) if len(explained) >= 1 else 0.0,
        float(explained[1]) if len(explained) >= 2 else 0.0,
    )


def plot_initial_qc_pca(
    pca_frame: pd.DataFrame,
    explained_variance_ratio: tuple[float, float],
    meta: pd.DataFrame | None,
    config: M01Config,
    output_path: str,
) -> list[str]:
    ordered = ordered_samples(pca_frame["sample_id"].tolist(), meta)
    colors, color_map = group_color_lookup(ordered, meta)
    display_map = sample_display_labels(ordered)
    ordered_frame = pca_frame.set_index("sample_id").loc[ordered].reset_index()
    fig, ax = plt.subplots(figsize=(7.5, 5.5))
    ax.scatter(
        ordered_frame["PC1"],
        ordered_frame["PC2"],
        c=colors,
        s=70,
        edgecolors="black",
        linewidths=0.4,
        alpha=0.9,
    )
    for _, row in ordered_frame.iterrows():
        ax.text(
            row["PC1"],
            row["PC2"],
            display_map[str(row["sample_id"])],
            fontsize=8,
            ha="left",
            va="bottom",
            color="#1F2937",
        )
    if color_map:
        handles = [
            Line2D([0], [0], marker="o", color="w", label=group, markerfacecolor=color, markersize=8)
            for group, color in color_map.items()
        ]
        ax.legend(handles=handles, title="Group", loc="best")
    ax.set_xlabel(f"PC1 ({explained_variance_ratio[0] * 100:.1f}% var)")
    ax.set_ylabel(f"PC2 ({explained_variance_ratio[1] * 100:.1f}% var)")
    ax.set_title("M00A PCA preview")
    apply_publication_style(ax, grid_axis="both")
    return save_figure(fig, output_path, config)


def write_pca_coordinates_table(
    pca_payload: tuple[pd.DataFrame, tuple[float, float]] | None,
    meta: pd.DataFrame | None,
    tables_dir: Path,
) -> str:
    if pca_payload is None:
        return ""
    pca_frame, explained_ratio = pca_payload
    export = sample_metadata_frame(pca_frame["sample_id"].astype(str).tolist(), meta).merge(
        pca_frame,
        on="sample_id",
        how="left",
    )
    export["pc1_explained_variance_ratio"] = float(explained_ratio[0])
    export["pc2_explained_variance_ratio"] = float(explained_ratio[1])
    output_path = tables_dir / "M00_pca_coordinates.csv"
    export.to_csv(output_path, index=False)
    return str(output_path)
