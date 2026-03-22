from __future__ import annotations

import re
from typing import Iterable
from typing import Literal

import matplotlib.pyplot as plt


SCIENTIFIC_COLORS = {
    "primary": "#1F4E79",
    "secondary": "#4C78A8",
    "accent": "#2A9D8F",
    "highlight": "#E76F51",
    "warning": "#B2182B",
    "neutral": "#6B7280",
    "light_grid": "#D1D5DB",
}

GROUP_PALETTE = [
    "#1F4E79",
    "#2A9D8F",
    "#E76F51",
    "#7B6D8D",
    "#BC6C25",
    "#3A86B8",
    "#6A994E",
    "#C96E12",
]


def sample_display_labels(values: Iterable[object], max_length: int = 26) -> dict[str, str]:
    originals = [str(value) for value in values]
    compacted = [_compact_sample_label(value) for value in originals]
    truncated = [_truncate_label(value, max_length=max_length) for value in compacted]
    counts: dict[str, int] = {}
    result: dict[str, str] = {}
    for original, label in zip(originals, truncated):
        counts[label] = counts.get(label, 0) + 1
        occurrence = counts[label]
        if occurrence == 1:
            result[original] = label
            continue
        suffix = f"~{occurrence}"
        trimmed = label
        if len(trimmed) + len(suffix) > max_length:
            trimmed = trimmed[: max(1, max_length - len(suffix))]
        result[original] = f"{trimmed}{suffix}"
    return result


def apply_publication_style(ax: plt.Axes, grid_axis: Literal["none", "x", "y", "both"] = "y") -> None:
    ax.set_facecolor("white")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(SCIENTIFIC_COLORS["neutral"])
    ax.spines["bottom"].set_color(SCIENTIFIC_COLORS["neutral"])
    ax.spines["left"].set_linewidth(0.8)
    ax.spines["bottom"].set_linewidth(0.8)
    ax.tick_params(colors="#1F2937", labelsize=9)
    ax.xaxis.label.set_fontsize(10)
    ax.yaxis.label.set_fontsize(10)
    ax.title.set_fontsize(11)
    ax.title.set_fontweight("semibold")
    ax.set_axisbelow(True)
    if grid_axis == "none":
        return
    if grid_axis in {"x", "y", "both"}:
        ax.grid(
            axis=grid_axis,
            color=SCIENTIFIC_COLORS["light_grid"],
            linestyle="--",
            linewidth=0.6,
            alpha=0.7,
        )


def finalize_figure(fig: plt.Figure) -> None:
    fig.patch.set_facecolor("white")
    fig.tight_layout()


def _compact_sample_label(value: str) -> str:
    text = str(value).strip()
    if "\\" in text or "/" in text:
        text = re.split(r"[\\/]", text)[-1]
    return text


def _truncate_label(value: str, max_length: int) -> str:
    if len(value) <= max_length:
        return value
    if max_length <= 1:
        return value[:max_length]
    return value[: max_length - 1] + "…"
