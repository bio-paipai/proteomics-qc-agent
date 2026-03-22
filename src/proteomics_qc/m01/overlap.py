from __future__ import annotations

import itertools

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd

from ..config import M01Config
from ..plot_helpers import GROUP_PALETTE, SCIENTIFIC_COLORS, apply_publication_style
from .common import save_figure


def _pairwise_jaccard(group_sets: dict[str, set[str]]) -> dict[str, float]:
    results: dict[str, float] = {}
    for left, right in itertools.combinations(group_sets.keys(), 2):
        union = len(group_sets[left] | group_sets[right])
        intersection = len(group_sets[left] & group_sets[right])
        results[f"{left}_vs_{right}"] = round(intersection / union, 4) if union else 0.0
    return results


def compute_overlap_stats(
    matrix: pd.DataFrame,
    meta: pd.DataFrame,
    min_valid_fraction: float = 0.70,
) -> dict:
    group_sets: dict[str, set[str]] = {}
    for group, sub_meta in meta.groupby("group"):
        samples = [sample for sample in sub_meta.index if sample in matrix.columns]
        valid_fraction = matrix[samples].notna().mean(axis=1)
        group_sets[str(group)] = set(matrix.index[valid_fraction >= min_valid_fraction].tolist())
    if group_sets:
        core = set.intersection(*group_sets.values())
        union = set.union(*group_sets.values())
    else:
        core = set()
        union = set()
    group_specific: dict[str, int] = {}
    for group, values in group_sets.items():
        others = set().union(*[group_sets[key] for key in group_sets if key != group]) if len(group_sets) > 1 else set()
        group_specific[group] = len(values - others)
    intersections: list[dict[str, int | str]] = []
    groups = list(group_sets.keys())
    for r in range(1, min(3, len(groups)) + 1):
        for combo in itertools.combinations(groups, r):
            shared = set.intersection(*[group_sets[group] for group in combo])
            if shared:
                intersections.append({"label": "&".join(combo), "size": len(shared)})
    intersections.sort(key=lambda item: int(item["size"]), reverse=True)
    return {
        "group_sets": group_sets,
        "core_proteins": len(core),
        "core_fraction": len(core) / max(len(union), 1),
        "group_specific": group_specific,
        "pairwise_jaccard": _pairwise_jaccard(group_sets),
        "top_intersections": intersections[:10],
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
    axes[0].bar(
        group_sizes.keys(),
        group_sizes.values(),
        color=GROUP_PALETTE[: len(group_sizes)],
        edgecolor="white",
        linewidth=0.8,
    )
    axes[0].set_title("Group coverage")
    axes[0].tick_params(axis="x", rotation=25)
    apply_publication_style(axes[0], grid_axis="y")
    if not intersection_df.empty:
        plot_df = intersection_df.sort_values("size", ascending=True)
        axes[1].barh(
            plot_df["label"],
            plot_df["size"],
            color=SCIENTIFIC_COLORS["accent"],
            edgecolor="white",
            linewidth=0.8,
        )
    axes[1].set_title("Top overlaps")
    axes[1].set_xlabel("Proteins")
    apply_publication_style(axes[1], grid_axis="x")
    fig.suptitle("M01D Overlap summary")
    save_figure(fig, output_path, config)
    return {
        "plot_type": "venn" if len(groups) <= 3 else "upset",
        "core_proteins": overlap_stats["core_proteins"],
        "core_fraction": overlap_stats["core_fraction"],
        "group_specific": overlap_stats["group_specific"],
        "pairwise_jaccard": overlap_stats["pairwise_jaccard"],
    }
