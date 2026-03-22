from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd

from ..config import M01Config
from ..plot_helpers import SCIENTIFIC_COLORS, apply_publication_style, sample_display_labels
from .common import group_color_lookup, ordered_samples, save_figure


def compute_missingness(numeric: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    return numeric.isna().mean(axis=0), numeric.isna().mean(axis=1)


def plot_initial_qc_missingness(
    sample_missing_fraction: pd.Series,
    feature_missing_fraction: pd.Series,
    meta: pd.DataFrame | None,
    config: M01Config,
    output_path: str,
) -> list[str]:
    ordered = ordered_samples(sample_missing_fraction.index.astype(str).tolist(), meta)
    display_map = sample_display_labels(ordered)
    sample_missing = sample_missing_fraction.loc[ordered]
    colors, _ = group_color_lookup(ordered, meta)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.8))
    axes[0].bar(sample_missing.index, sample_missing.values, color=colors, edgecolor="white", linewidth=0.8)
    axes[0].set_xticks(range(len(sample_missing.index)))
    axes[0].set_xticklabels([display_map[sample_id] for sample_id in sample_missing.index], rotation=35, ha="right")
    axes[0].set_ylabel("Missing fraction")
    axes[0].set_title("Sample missingness")
    apply_publication_style(axes[0], grid_axis="y")
    axes[1].hist(
        feature_missing_fraction.dropna().to_numpy(dtype=float),
        bins=20,
        color=SCIENTIFIC_COLORS["secondary"],
        edgecolor="white",
        linewidth=0.8,
    )
    axes[1].set_xlabel("Feature missing fraction")
    axes[1].set_ylabel("Count")
    axes[1].set_title("Feature missingness distribution")
    apply_publication_style(axes[1], grid_axis="y")
    fig.suptitle("M00C Missingness overview")
    return save_figure(fig, output_path, config)
