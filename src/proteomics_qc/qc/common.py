from __future__ import annotations

import matplotlib.pyplot as plt
import pandas as pd

from ..config import M01Config
from ..plot_helpers import GROUP_PALETTE, finalize_figure


def save_figure(fig: plt.Figure, output_base: str, config: M01Config) -> list[str]:
    paths: list[str] = []
    finalize_figure(fig)
    for fmt in config.figure_formats:
        path = f"{output_base}.{fmt}"
        fig.savefig(path, dpi=config.figure_dpi, bbox_inches="tight", facecolor="white")
        paths.append(path)
    plt.close(fig)
    return paths


def ordered_samples(sample_ids: list[str], meta: pd.DataFrame | None) -> list[str]:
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


def group_color_lookup(ordered_sample_ids: list[str], meta: pd.DataFrame | None) -> tuple[list[str], dict[str, str]]:
    if meta is None or meta.empty:
        return ["#5B8FF9"] * len(ordered_sample_ids), {}
    colored = meta.reset_index(drop=True).copy()
    if "sample_id" not in colored.columns:
        colored["sample_id"] = colored.index.astype(str)
    if "group" not in colored.columns:
        colored["group"] = ""
    colored["sample_id"] = colored["sample_id"].astype(str)
    colored = colored.set_index("sample_id")
    unique_groups = [
        group for group in dict.fromkeys(
            str(colored.loc[sample_id, "group"]) if sample_id in colored.index else ""
            for sample_id in ordered_sample_ids
        )
        if group
    ]
    color_map = {group: GROUP_PALETTE[idx % len(GROUP_PALETTE)] for idx, group in enumerate(unique_groups)}
    colors = [
        color_map.get(str(colored.loc[sample_id, "group"]) if sample_id in colored.index else "", "#5B8FF9")
        for sample_id in ordered_sample_ids
    ]
    return colors, color_map


def sample_metadata_frame(sample_ids: list[str], meta: pd.DataFrame | None) -> pd.DataFrame:
    frame = pd.DataFrame({"sample_id": sample_ids})
    if meta is None or meta.empty:
        frame["group"] = ""
        frame["batch"] = ""
        return frame
    metadata = meta.copy()
    if "sample_id" in metadata.columns:
        metadata = metadata.reset_index(drop=True)
    else:
        metadata = metadata.reset_index()
        metadata = metadata.rename(columns={metadata.columns[0]: "sample_id"})
    metadata = metadata.loc[:, ~metadata.columns.duplicated()]
    metadata["sample_id"] = metadata["sample_id"].astype(str)
    keep = ["sample_id"]
    for column in ["group", "batch"]:
        if column in metadata.columns:
            keep.append(column)
    merged = frame.merge(metadata[keep].drop_duplicates(subset=["sample_id"]), on="sample_id", how="left")
    for column in ["group", "batch"]:
        if column not in merged.columns:
            merged[column] = ""
        merged[column] = merged[column].fillna("").astype(str)
    return merged


def median_absolute_deviation(values: pd.Series) -> float:
    series = values.dropna().astype(float)
    if series.empty:
        return 0.0
    median = float(series.median())
    return float((series - median).abs().median())


def detect_flagged_samples(
    missing_fraction: pd.Series,
    sample_log2_medians: pd.Series,
    median_correlation: pd.Series,
) -> list[str]:
    flagged: set[str] = set()
    missing_threshold = max(0.5, float(missing_fraction.median()) + (3 * median_absolute_deviation(missing_fraction)))
    for sample_id, value in missing_fraction.items():
        if float(value) > missing_threshold:
            flagged.add(str(sample_id))
    intensity_center = float(sample_log2_medians.median()) if not sample_log2_medians.dropna().empty else 0.0
    intensity_mad = median_absolute_deviation(sample_log2_medians)
    if intensity_mad:
        for sample_id, value in sample_log2_medians.items():
            if abs(float(value) - intensity_center) > (3 * intensity_mad):
                flagged.add(str(sample_id))
    correlation_center = float(median_correlation.median()) if not median_correlation.dropna().empty else 1.0
    correlation_mad = median_absolute_deviation(median_correlation)
    if correlation_mad:
        for sample_id, value in median_correlation.items():
            if float(value) < (correlation_center - (3 * correlation_mad)):
                flagged.add(str(sample_id))
    return sorted(flagged)
