from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd

from .config import M01Config
from .plot_helpers import (
    GROUP_PALETTE,
    SCIENTIFIC_COLORS,
    apply_publication_style,
    finalize_figure,
    sample_display_labels,
)
from .stats import compute_cumulative_stats, compute_dynamic_range_stats


def _save(fig: plt.Figure, output_base: str, config: M01Config) -> list[str]:
    paths: list[str] = []
    finalize_figure(fig)
    for fmt in config.figure_formats:
        path = f"{output_base}.{fmt}"
        fig.savefig(path, dpi=config.figure_dpi, bbox_inches="tight", facecolor="white")
        paths.append(path)
    plt.close(fig)
    return paths


def plot_identification_barplot(
    id_counts: pd.Series,
    meta: pd.DataFrame,
    stats: dict,
    config: M01Config,
    output_path: str,
) -> list[str]:
    if "sample_id" in meta.columns:
        order_df = meta.reset_index(drop=True).copy()
        order_df["sample_id"] = order_df["sample_id"].astype(str)
    else:
        order_df = meta.reset_index().rename(columns={meta.index.name or "index": "sample_id"})
    order_df["id_count"] = order_df["sample_id"].map(id_counts.to_dict())
    if "group" not in order_df.columns:
        order_df["group"] = ""
    order_df = order_df.sort_values(["group", "sample_id"])
    color_map = {
        group: GROUP_PALETTE[idx % len(GROUP_PALETTE)]
        for idx, group in enumerate([group for group in order_df["group"].astype(str).unique().tolist() if group])
    }
    bar_colors = [color_map.get(str(group), SCIENTIFIC_COLORS["secondary"]) for group in order_df["group"]]
    display_map = sample_display_labels(order_df["sample_id"].tolist())
    fig, ax = plt.subplots(figsize=(10, 4.8))
    bars = ax.bar(order_df["sample_id"], order_df["id_count"], color=bar_colors, edgecolor="white", linewidth=0.8)
    median_value = stats.get("median_per_sample", 0)
    ax.axhline(median_value, linestyle="--", color=SCIENTIFIC_COLORS["neutral"], linewidth=1.2)
    ax.set_ylabel("Identified proteins")
    ax.set_title("M01A Identification counts per sample")
    ax.set_xticks(range(len(order_df)))
    ax.set_xticklabels([display_map[sample] for sample in order_df["sample_id"]], rotation=35, ha="right")
    apply_publication_style(ax, grid_axis="y")
    if len(order_df) <= 20:
        for bar, value in zip(bars, order_df["id_count"]):
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                value,
                str(int(value)),
                ha="center",
                va="bottom",
                fontsize=8,
                color="#1F2937",
            )
    return _save(fig, output_path, config)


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
    _save(fig, output_path, config)
    return {
        "dynamic_range_log2": stats["dynamic_range_log2"],
        "dynamic_range_fold": stats["dynamic_range_fold"],
        "total_proteins": stats["total_proteins"],
    }


def plot_cumulative_identification(
    matrix: pd.DataFrame,
    config: M01Config,
    output_path: str,
) -> dict:
    stats = compute_cumulative_stats(matrix, n_permutations=config.n_permutations)
    x = list(range(1, len(stats["mean_curve"]) + 1))
    fig, ax = plt.subplots(figsize=(8, 5))
    if x:
        mean_curve = pd.Series(stats["mean_curve"])
        sd_curve = pd.Series(stats["sd_curve"])
        ax.plot(x, mean_curve, color=SCIENTIFIC_COLORS["primary"], linewidth=1.8)
        ax.fill_between(
            x,
            mean_curve - sd_curve,
            mean_curve + sd_curve,
            color=SCIENTIFIC_COLORS["secondary"],
            alpha=0.2,
        )
    ax.set_xlabel("Number of samples")
    ax.set_ylabel("Cumulative proteins")
    ax.set_title("M01C Cumulative identification")
    apply_publication_style(ax, grid_axis="y")
    _save(fig, output_path, config)
    return {
        "mean_curve": stats["mean_curve"],
        "sd_curve": stats["sd_curve"],
        "final_cumulative": stats["final_cumulative"],
        "saturation_index": stats["saturation_index"],
    }


def plot_venn_upset(
    overlap_stats: dict,
    config: M01Config,
    output_path: str,
) -> dict:
    groups = list(overlap_stats["group_sets"].keys())
    group_sizes = {group: len(values) for group, values in overlap_stats["group_sets"].items()}
    intersection_df = pd.DataFrame(overlap_stats["top_intersections"])
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.8))
    axes[0].bar(group_sizes.keys(), group_sizes.values(), color=GROUP_PALETTE[: len(group_sizes)], edgecolor="white", linewidth=0.8)
    axes[0].set_title("Group coverage")
    axes[0].tick_params(axis="x", rotation=25)
    apply_publication_style(axes[0], grid_axis="y")
    if not intersection_df.empty:
        plot_df = intersection_df.sort_values("size", ascending=True)
        axes[1].barh(plot_df["label"], plot_df["size"], color=SCIENTIFIC_COLORS["accent"], edgecolor="white", linewidth=0.8)
    axes[1].set_title("Top overlaps")
    axes[1].set_xlabel("Proteins")
    apply_publication_style(axes[1], grid_axis="x")
    fig.suptitle("M01D Overlap summary")
    _save(fig, output_path, config)
    return {
        "plot_type": "venn" if len(groups) <= 3 else "upset",
        "core_proteins": overlap_stats["core_proteins"],
        "core_fraction": overlap_stats["core_fraction"],
        "group_specific": overlap_stats["group_specific"],
        "pairwise_jaccard": overlap_stats["pairwise_jaccard"],
    }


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
    axes[0].scatter(before_medians, after_medians, color=SCIENTIFIC_COLORS["accent"], s=55, edgecolors="black", linewidths=0.4)
    if not before_medians.empty:
        min_value = min(before_medians.min(), after_medians.min())
        max_value = max(before_medians.max(), after_medians.max())
        axes[0].plot([min_value, max_value], [min_value, max_value], linestyle="--", color=SCIENTIFIC_COLORS["neutral"], linewidth=1.0)
    axes[0].set_xlabel("Before normalization")
    axes[0].set_ylabel("After normalization")
    axes[0].set_title("Sample median shift")
    apply_publication_style(axes[0], grid_axis="both")
    positions = range(len(before_medians.index))
    axes[1].bar(positions, before_matrix.notna().sum(axis=0), color=SCIENTIFIC_COLORS["secondary"], label="Before", edgecolor="white", linewidth=0.8)
    axes[1].bar(positions, after_matrix.notna().sum(axis=0), color=SCIENTIFIC_COLORS["primary"], alpha=0.75, label="After", edgecolor="white", linewidth=0.8)
    axes[1].set_xticks(list(positions))
    axes[1].set_xticklabels([display_map[sample] for sample in before_medians.index], rotation=35, ha="right")
    axes[1].legend()
    axes[1].set_title("Identifications per sample")
    apply_publication_style(axes[1], grid_axis="y")
    return _save(fig, output_path, config)
