from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.lines import Line2D

from ..config import M01Config
from ..plot_helpers import (
    GROUP_PALETTE,
    SCIENTIFIC_COLORS,
    apply_publication_style,
    finalize_figure,
    sample_display_labels,
)


def _save(fig: plt.Figure, output_base: str, config: M01Config) -> list[str]:
    paths: list[str] = []
    finalize_figure(fig)
    for fmt in config.figure_formats:
        path = f"{output_base}.{fmt}"
        fig.savefig(path, dpi=config.figure_dpi, bbox_inches="tight", facecolor="white")
        paths.append(path)
    plt.close(fig)
    return paths


def _ordered_samples(sample_ids: list[str], meta: pd.DataFrame | None) -> list[str]:
    if meta is None or meta.empty:
        return sorted(sample_ids)
    ordered_meta = meta.reset_index(drop=True).copy()
    if "sample_id" not in ordered_meta.columns:
        ordered_meta["sample_id"] = ordered_meta.index.astype(str)
    ordered_meta["sample_id"] = ordered_meta["sample_id"].astype(str)
    ordered_meta = ordered_meta[ordered_meta["sample_id"].isin(sample_ids)]
    if "group" not in ordered_meta.columns:
        ordered_meta["group"] = ""
    ordered_meta = ordered_meta.sort_values(["group", "sample_id"])
    ordered = ordered_meta["sample_id"].tolist()
    remaining = [sample for sample in sample_ids if sample not in ordered]
    return ordered + sorted(remaining)


def _group_color_lookup(ordered_samples: list[str], meta: pd.DataFrame | None) -> tuple[list[str], dict[str, str]]:
    if meta is None or meta.empty:
        return ["#5B8FF9"] * len(ordered_samples), {}
    colored = meta.reset_index(drop=True).copy()
    if "sample_id" not in colored.columns:
        colored["sample_id"] = colored.index.astype(str)
    if "group" not in colored.columns:
        colored["group"] = ""
    colored["sample_id"] = colored["sample_id"].astype(str)
    colored = colored.set_index("sample_id")
    palette = [
        *GROUP_PALETTE,
    ]
    groups = [str(colored.loc[sample, "group"]) if sample in colored.index else "" for sample in ordered_samples]
    unique_groups = [group for group in dict.fromkeys(groups) if group]
    color_map = {group: palette[idx % len(palette)] for idx, group in enumerate(unique_groups)}
    colors = [color_map.get(group, "#5B8FF9") for group in groups]
    return colors, color_map


def plot_initial_qc_pca(
    pca_frame: pd.DataFrame,
    explained_variance_ratio: tuple[float, float],
    meta: pd.DataFrame | None,
    config: M01Config,
    output_path: str,
) -> list[str]:
    ordered = _ordered_samples(pca_frame["sample_id"].tolist(), meta)
    colors, color_map = _group_color_lookup(ordered, meta)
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
    return _save(fig, output_path, config)


def plot_initial_qc_correlation(
    correlation_matrix: pd.DataFrame,
    meta: pd.DataFrame | None,
    config: M01Config,
    output_path: str,
) -> list[str]:
    ordered = _ordered_samples(correlation_matrix.columns.tolist(), meta)
    display_map = sample_display_labels(ordered)
    ordered_matrix = correlation_matrix.loc[ordered, ordered]
    fig, ax = plt.subplots(figsize=(6.8, 5.8))
    image = ax.imshow(ordered_matrix.to_numpy(dtype=float), vmin=-1.0, vmax=1.0, cmap="RdBu_r")
    ax.set_xticks(range(len(ordered)))
    ax.set_xticklabels([display_map[sample] for sample in ordered], rotation=35, ha="right")
    ax.set_yticks(range(len(ordered)))
    ax.set_yticklabels([display_map[sample] for sample in ordered])
    ax.set_title("M00B Sample correlation")
    fig.colorbar(image, ax=ax, fraction=0.046, pad=0.04, label="Pearson r")
    apply_publication_style(ax, grid_axis="none")
    if len(ordered) <= 12:
        for i, row in enumerate(ordered):
            for j, column in enumerate(ordered):
                value = float(ordered_matrix.loc[row, column])
                text_color = "white" if abs(value) > 0.45 else "#1F2937"
                ax.text(j, i, f"{value:.2f}", ha="center", va="center", fontsize=7, color=text_color)
    return _save(fig, output_path, config)


def plot_initial_qc_missingness(
    sample_missing_fraction: pd.Series,
    feature_missing_fraction: pd.Series,
    meta: pd.DataFrame | None,
    config: M01Config,
    output_path: str,
) -> list[str]:
    ordered = _ordered_samples(sample_missing_fraction.index.astype(str).tolist(), meta)
    display_map = sample_display_labels(ordered)
    sample_missing = sample_missing_fraction.loc[ordered]
    colors, _ = _group_color_lookup(ordered, meta)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.8))
    axes[0].bar(sample_missing.index, sample_missing.values, color=colors, edgecolor="white", linewidth=0.8)
    axes[0].set_xticks(range(len(sample_missing.index)))
    axes[0].set_xticklabels([display_map[sample] for sample in sample_missing.index], rotation=35, ha="right")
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
    return _save(fig, output_path, config)


def plot_initial_qc_intensity_distribution(
    numeric_matrix: pd.DataFrame,
    meta: pd.DataFrame | None,
    config: M01Config,
    output_path: str,
) -> list[str]:
    ordered = _ordered_samples(numeric_matrix.columns.astype(str).tolist(), meta)
    display_map = sample_display_labels(ordered)
    colors, _ = _group_color_lookup(ordered, meta)
    box_data = [numeric_matrix[sample].dropna().to_numpy(dtype=float) for sample in ordered]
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
    ax.set_xticklabels([display_map[sample] for sample in ordered], rotation=35, ha="right")
    ax.set_ylabel("Log2 intensity")
    ax.set_title("M00D Intensity distribution")
    apply_publication_style(ax, grid_axis="y")
    return _save(fig, output_path, config)
