from __future__ import annotations

import itertools

import numpy as np
import pandas as pd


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


def compute_dynamic_range_stats(matrix: pd.DataFrame) -> dict:
    ranked = matrix.mean(axis=1, skipna=True).dropna().sort_values(ascending=False)
    dynamic_range = float(ranked.max() - ranked.min()) if not ranked.empty else 0.0
    return {
        "ranked_intensity": ranked,
        "dynamic_range_log2": dynamic_range,
        "dynamic_range_fold": int(round(2 ** dynamic_range)) if dynamic_range else 0,
        "total_proteins": int(ranked.shape[0]),
    }


def compute_cumulative_stats(matrix: pd.DataFrame, n_permutations: int = 100) -> dict:
    detected = matrix.notna().astype(int)
    if detected.empty:
        return {
            "mean_curve": [],
            "sd_curve": [],
            "final_cumulative": 0,
            "saturation_index": 0.0,
        }
    curves: list[np.ndarray] = []
    columns = detected.columns.tolist()
    for seed in range(max(1, n_permutations)):
        rng = np.random.default_rng(seed)
        order = columns.copy()
        rng.shuffle(order)
        cumulative: list[int] = []
        seen = np.zeros(detected.shape[0], dtype=bool)
        for sample in order:
            seen |= detected[sample].to_numpy(dtype=bool)
            cumulative.append(int(seen.sum()))
        curves.append(np.array(cumulative))
    stacked = np.vstack(curves)
    mean_curve = stacked.mean(axis=0)
    sd_curve = stacked.std(axis=0)
    final_cumulative = int(round(mean_curve[-1])) if len(mean_curve) else 0
    if len(mean_curve) > 1 and final_cumulative:
        last_increment = mean_curve[-1] - mean_curve[-2]
        saturation = float(last_increment / final_cumulative)
    else:
        saturation = 0.0
    return {
        "mean_curve": mean_curve.tolist(),
        "sd_curve": sd_curve.tolist(),
        "final_cumulative": final_cumulative,
        "saturation_index": saturation,
    }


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
