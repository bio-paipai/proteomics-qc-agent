from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from ..config import M01Config
from ..plot_helpers import SCIENTIFIC_COLORS, apply_publication_style
from .common import save_figure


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
    save_figure(fig, output_path, config)
    return {
        "mean_curve": stats["mean_curve"],
        "sd_curve": stats["sd_curve"],
        "final_cumulative": stats["final_cumulative"],
        "saturation_index": stats["saturation_index"],
    }
