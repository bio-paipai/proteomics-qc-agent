from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .config import M01Config
from .schemas import AnalysisMatrixView, CanonicalProteinMatrix, PreprocessingPlan, PreprocessingResult
from .utils import mark_placeholder_metadata, metadata_has_values, metadata_is_placeholder


def load_meta(meta_path: str | Path) -> pd.DataFrame:
    meta = pd.read_csv(meta_path)
    index_column = "sample_id" if "sample_id" in meta.columns else meta.columns[0]
    meta = meta.set_index(index_column)
    if "group" not in meta.columns:
        meta["group"] = ""
    meta.index = meta.index.astype(str)
    if "sample_id" not in meta.columns:
        meta["sample_id"] = meta.index.astype(str)
    return mark_placeholder_metadata(meta, False)


def align_samples(canonical: CanonicalProteinMatrix, meta: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, str]]:
    missing = [sample for sample in meta.index.astype(str) if sample not in canonical.analysis_matrix.columns]
    if missing:
        raise ValueError(
            "Metadata contains samples that are missing from the quant matrix: " + ", ".join(missing)
        )
    ordered = meta.index.astype(str).tolist()
    aligned = canonical.analysis_matrix[ordered].copy()
    return aligned, {sample_id: sample_id for sample_id in ordered}


def apply_missing_tokens(matrix: pd.DataFrame, tokens: list[object]) -> pd.DataFrame:
    cleaned = matrix.copy()
    for token in tokens:
        cleaned = cleaned.replace(token, np.nan)
    return cleaned


def convert_to_log2(matrix: pd.DataFrame, intensity_type: str) -> pd.DataFrame:
    numeric = matrix.apply(pd.to_numeric, errors="coerce")
    scale = intensity_type.lower()
    if scale == "log2":
        return numeric
    if scale == "log10":
        return numeric * np.log2(10)
    positive = numeric.where(numeric > 0)
    return np.log2(positive)


def filter_proteins(matrix: pd.DataFrame, meta: pd.DataFrame, min_valid_fraction: float, mode: str) -> pd.DataFrame:
    if mode == "none" or min_valid_fraction <= 0:
        return matrix.copy()
    if mode == "global":
        return matrix.loc[matrix.notna().mean(axis=1) >= min_valid_fraction]
    keep_mask = pd.Series(False, index=matrix.index, dtype=bool)
    for _, group_meta in meta.groupby("group"):
        samples = [sample for sample in group_meta.index if sample in matrix.columns]
        if not samples:
            continue
        keep_mask |= matrix[samples].notna().mean(axis=1) >= min_valid_fraction
    return matrix.loc[keep_mask]


def median_normalize(matrix: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    medians = matrix.median(axis=0, skipna=True)
    target = float(medians.median())
    shifts = medians - target
    return matrix.subtract(shifts, axis=1), {
        "applied": "median",
        "target_median": target,
        "sample_shifts": {sample: float(shift) for sample, shift in shifts.items()},
    }


def quantile_normalize(matrix: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    ranked_columns = []
    for column in matrix.columns:
        values = matrix[column].dropna().sort_values().to_numpy()
        padded = np.full(matrix.shape[0], np.nan)
        padded[: len(values)] = values
        ranked_columns.append(padded)
    rank_matrix = np.vstack(ranked_columns).T
    mean_distribution = np.nanmean(rank_matrix, axis=1)
    normalized = pd.DataFrame(index=matrix.index, columns=matrix.columns, dtype=float)
    for column in matrix.columns:
        present = matrix[column].dropna().sort_values().index.tolist()
        normalized.loc[present, column] = mean_distribution[: len(present)]
    return normalized, {
        "applied": "quantile",
        "reference_distribution_length": int(len(mean_distribution)),
    }


def normalize_matrix(matrix: pd.DataFrame, method: str) -> tuple[pd.DataFrame, dict]:
    if method == "none":
        return matrix.copy(), {"applied": "none", "changed": False}
    if method == "median":
        normalized, summary = median_normalize(matrix)
    elif method == "quantile":
        normalized, summary = quantile_normalize(matrix)
    else:
        raise ValueError(f"Unsupported normalization method: {method}")
    summary["changed"] = True
    return normalized, summary


def build_batch_stats(before_matrix: pd.DataFrame, after_matrix: pd.DataFrame, meta: pd.DataFrame, mode: str) -> tuple[pd.DataFrame, dict]:
    has_batch_metadata = not metadata_is_placeholder(meta) and metadata_has_values(meta, "batch")
    summary: dict[str, Any] = {
        "mode": mode,
        "has_batch_column": has_batch_metadata,
        "batches": [],
        "warnings": [],
    }
    if mode == "none":
        summary["warnings"].append("Batch detection disabled by configuration.")
        return pd.DataFrame(), summary
    if not has_batch_metadata:
        summary["warnings"].append("Batch metadata unavailable; formal batch QC skipped.")
        return pd.DataFrame(), summary
    per_sample = pd.DataFrame(
        {
            "sample_id": before_matrix.columns,
            "id_count": before_matrix.notna().sum(axis=0).values,
            "missing_fraction": before_matrix.isna().mean(axis=0).values,
            "median_before": before_matrix.median(axis=0, skipna=True).values,
            "median_after": after_matrix.median(axis=0, skipna=True).values,
        }
    ).set_index("sample_id")
    rows: list[dict] = []
    summary["batches"] = sorted(
        batch
        for batch in meta["batch"].fillna("").astype(str).str.strip().unique().tolist()
        if batch
    )
    for batch, batch_meta in meta.groupby("batch"):
        samples = [sample for sample in batch_meta.index if sample in per_sample.index]
        if not samples:
            continue
        subset = per_sample.loc[samples]
        rows.append(
            {
                "batch": str(batch),
                "n_samples": int(len(samples)),
                "median_identifications": float(subset["id_count"].median()),
                "median_missing_fraction": float(subset["missing_fraction"].median()),
                "median_before": float(subset["median_before"].median()),
                "median_after": float(subset["median_after"].median()),
            }
        )
    batch_stats = pd.DataFrame(rows)
    if not batch_stats.empty:
        id_span = batch_stats["median_identifications"].max() - batch_stats["median_identifications"].min()
        miss_span = batch_stats["median_missing_fraction"].max() - batch_stats["median_missing_fraction"].min()
        before_span = batch_stats["median_before"].max() - batch_stats["median_before"].min()
        median_ids = max(float(batch_stats["median_identifications"].median()), 1e-9)
        if id_span / median_ids > 0.15:
            summary["warnings"].append("Between-batch identification coverage differs by more than 15%.")
        if miss_span > 0.10:
            summary["warnings"].append("Between-batch missing fraction differs by more than 10 percentage points.")
        if before_span > 1.0:
            summary["warnings"].append("Pre-normalization batch median intensity shift exceeds 1.0 log2.")
    return batch_stats, summary


def run_preprocessing(
    canonical: CanonicalProteinMatrix,
    meta: pd.DataFrame,
    plan: PreprocessingPlan,
    config: M01Config,
) -> PreprocessingResult:
    aligned_raw, sample_mapping = align_samples(canonical, meta)
    missing_tokens = canonical.value_semantics.get("missing_value_tokens", config.missing_value_tokens)
    aligned_raw = apply_missing_tokens(aligned_raw, missing_tokens)
    working_matrix = convert_to_log2(aligned_raw, canonical.intensity_type)
    exclusion_summary = canonical.analysis_exclusion_summary()
    effective_steps = list(plan.effective_steps)
    skipped_steps = list(plan.skipped_steps_with_reason)

    if not plan.run_preprocessing:
        filtered = working_matrix.copy()
        normalized = filtered.copy()
        normalization_summary = {"applied": "none", "changed": False}
        skipped_steps.append({"step": "preprocessing", "reason": "Preprocessing execution was disabled in the resolved plan."})
    else:
        filtered = filter_proteins(
            working_matrix,
            meta,
            min_valid_fraction=plan.min_valid_fraction,
            mode=plan.detection_filter_mode,
        )
        if canonical.value_semantics.get("is_normalized") and plan.normalization != "none":
            normalized = filtered.copy()
            normalization_summary = {
                "applied": "input-preserved",
                "requested": plan.normalization,
                "changed": False,
                "reason": "Input values are already normalized; skipping re-normalization by default.",
            }
            skipped_steps.append({"step": "normalization", "reason": normalization_summary["reason"]})
        else:
            normalized, normalization_summary = normalize_matrix(filtered, plan.normalization)

    normalization_summary["before_median_cv"] = float(
        working_matrix.median(axis=0, skipna=True).std()
        / max(working_matrix.median(axis=0, skipna=True).mean(), 1e-9)
    )
    normalization_summary["after_median_cv"] = float(
        normalized.median(axis=0, skipna=True).std()
        / max(normalized.median(axis=0, skipna=True).mean(), 1e-9)
    )

    batch_stats, batch_summary = build_batch_stats(
        before_matrix=working_matrix,
        after_matrix=normalized,
        meta=meta,
        mode=plan.batch_detection,
    )
    preprocessing_summary = {
        "run_preprocessing": plan.run_preprocessing,
        "missing_value_tokens": missing_tokens,
        "value_semantics": canonical.value_semantics,
        "study_design": plan.study_design,
        "filter_mode": plan.detection_filter_mode,
        "min_valid_fraction": plan.min_valid_fraction,
        "excluded_feature_count_by_reason": {
            key: value
            for key, value in exclusion_summary.items()
            if key != "retained_feature_count"
        },
        "retained_feature_count": exclusion_summary["retained_feature_count"],
        "proteins_before_filter": int(working_matrix.shape[0]),
        "proteins_after_filter": int(filtered.shape[0]),
        "working_intensity_type": "log2",
    }
    return PreprocessingResult(
        working_matrix=working_matrix,
        preprocessed_matrix=normalized,
        analysis_matrix=normalized,
        preprocessing_summary=preprocessing_summary,
        normalization_summary=normalization_summary,
        batch_detection_summary=batch_summary,
        batch_stats=batch_stats,
        sample_mapping=sample_mapping,
        effective_steps=effective_steps,
        skipped_steps=skipped_steps,
    )


def run_preprocessing_view(
    analysis_view: AnalysisMatrixView,
    meta: pd.DataFrame,
    plan: PreprocessingPlan,
    config: M01Config,
) -> PreprocessingResult:
    canonical = analysis_view.to_canonical()
    canonical.analysis_defaults["exclude_flags"] = plan.filter_flags
    return run_preprocessing(canonical, meta, plan, config)
