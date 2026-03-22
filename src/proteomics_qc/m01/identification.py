from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd

from ..config import M01Config
from ..plot_helpers import GROUP_PALETTE, SCIENTIFIC_COLORS, apply_publication_style, sample_display_labels
from .common import save_figure


def compute_identification_stats(
    matrix: pd.DataFrame,
    meta: pd.DataFrame,
    outlier_threshold: float = 0.70,
) -> dict:
    per_sample = matrix.notna().sum(axis=0)
    median_value = float(per_sample.median()) if not per_sample.empty else 0.0
    mean_value = float(per_sample.mean()) if not per_sample.empty else 0.0
    outliers = per_sample[per_sample < (median_value * outlier_threshold)].index.tolist()
    per_group: dict[str, dict] = {}
    for group, sub_meta in meta.groupby("group"):
        samples = [sample for sample in sub_meta.index if sample in per_sample.index]
        values = per_sample[samples]
        per_group[str(group)] = {
            "mean": float(values.mean()) if not values.empty else 0.0,
            "std": float(values.std()) if len(values) > 1 else 0.0,
            "n": int(len(values)),
        }
    cv = float(per_sample.std() / mean_value) if mean_value else 0.0
    return {
        "per_sample": {key: int(value) for key, value in per_sample.to_dict().items()},
        "median_per_sample": int(round(median_value)),
        "min_per_sample": int(per_sample.min()) if not per_sample.empty else 0,
        "max_per_sample": int(per_sample.max()) if not per_sample.empty else 0,
        "cv_between_samples": cv,
        "outlier_samples": outliers,
        "per_group": per_group,
        "total_proteins_after_filter": int(matrix.shape[0]),
    }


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
    return save_figure(fig, output_path, config)
