from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from ..config import M01Config
from ..schemas import AnalysisMatrixView, InitialQCReport, SoftwareKnowledgeProfile
from ..utils import metadata_has_values, metadata_is_placeholder
from .preview import (
    plot_initial_qc_correlation,
    plot_initial_qc_intensity_distribution,
    plot_initial_qc_missingness,
    plot_initial_qc_pca,
)


def _preview_numeric_matrix(analysis_view: AnalysisMatrixView) -> pd.DataFrame:
    matrix = analysis_view.expression_matrix.copy()
    missing_tokens = analysis_view.value_semantics.get("missing_value_tokens", [0, "0", "NA", "NaN", ""])
    matrix = matrix.replace(missing_tokens, pd.NA)
    numeric = matrix.apply(pd.to_numeric, errors="coerce")
    if not bool(analysis_view.value_semantics.get("is_logged", False)):
        numeric = numeric.where(numeric > 0)
        numeric = np.log2(numeric)
    return numeric


def _median_absolute_deviation(values: pd.Series) -> float:
    series = values.dropna().astype(float)
    if series.empty:
        return 0.0
    median = float(series.median())
    return float((series - median).abs().median())


def _median_pairwise_correlation(correlation_matrix: pd.DataFrame) -> pd.Series:
    medians: dict[str, float] = {}
    for sample in correlation_matrix.columns:
        off_diagonal = correlation_matrix.loc[sample].drop(labels=[sample], errors="ignore").dropna()
        medians[str(sample)] = float(off_diagonal.median()) if not off_diagonal.empty else 1.0
    return pd.Series(medians, dtype=float)


def _flagged_samples(
    missing_fraction: pd.Series,
    sample_log2_medians: pd.Series,
    median_correlation: pd.Series,
) -> list[str]:
    flagged: set[str] = set()
    missing_threshold = max(0.5, float(missing_fraction.median()) + (3 * _median_absolute_deviation(missing_fraction)))
    for sample, value in missing_fraction.items():
        if float(value) > missing_threshold:
            flagged.add(str(sample))
    intensity_center = float(sample_log2_medians.median()) if not sample_log2_medians.dropna().empty else 0.0
    intensity_mad = _median_absolute_deviation(sample_log2_medians)
    if intensity_mad:
        for sample, value in sample_log2_medians.items():
            if abs(float(value) - intensity_center) > (3 * intensity_mad):
                flagged.add(str(sample))
    correlation_center = float(median_correlation.median()) if not median_correlation.dropna().empty else 1.0
    correlation_mad = _median_absolute_deviation(median_correlation)
    if correlation_mad:
        for sample, value in median_correlation.items():
            if float(value) < (correlation_center - (3 * correlation_mad)):
                flagged.add(str(sample))
    return sorted(flagged)


def _pca_projection(log_matrix: pd.DataFrame) -> tuple[pd.DataFrame, tuple[float, float]] | None:
    retained = log_matrix.loc[log_matrix.notna().mean(axis=1) >= 0.5].copy()
    if retained.empty:
        return None
    imputed = retained.apply(lambda row: row.fillna(row.median(skipna=True)), axis=1)
    imputed = imputed.dropna(axis=0, how="any")
    if imputed.empty or imputed.shape[1] < 2:
        return None
    sample_by_feature = imputed.T.to_numpy(dtype=float)
    sample_by_feature = sample_by_feature - sample_by_feature.mean(axis=0, keepdims=True)
    if np.allclose(sample_by_feature, 0):
        pc_frame = pd.DataFrame({"sample_id": imputed.columns.tolist(), "PC1": 0.0, "PC2": 0.0})
        return pc_frame, (0.0, 0.0)
    u, singular_values, _ = np.linalg.svd(sample_by_feature, full_matrices=False)
    scores = u * singular_values
    explained = singular_values ** 2
    explained = explained / explained.sum() if explained.sum() else explained
    pc1 = scores[:, 0] if scores.shape[1] >= 1 else np.zeros(sample_by_feature.shape[0])
    pc2 = scores[:, 1] if scores.shape[1] >= 2 else np.zeros(sample_by_feature.shape[0])
    pc_frame = pd.DataFrame({"sample_id": imputed.columns.tolist(), "PC1": pc1, "PC2": pc2})
    explained_ratio = (
        float(explained[0]) if len(explained) >= 1 else 0.0,
        float(explained[1]) if len(explained) >= 2 else 0.0,
    )
    return pc_frame, explained_ratio


def _render_initial_qc_figures(
    numeric: pd.DataFrame,
    missing_fraction: pd.Series,
    correlation_matrix: pd.DataFrame,
    meta: pd.DataFrame | None,
    config: M01Config,
    output_dir: Path,
) -> tuple[dict[str, list[str]], list[str]]:
    figure_paths: dict[str, list[str]] = {}
    warnings: list[str] = []

    pca_payload = _pca_projection(numeric)
    if pca_payload is None:
        warnings.append("Initial QC PCA preview was skipped because there were too few informative observations.")
        figure_paths["M00A_pca_preview"] = []
    else:
        pca_frame, explained_ratio = pca_payload
        figure_paths["M00A_pca_preview"] = plot_initial_qc_pca(
            pca_frame,
            explained_ratio,
            meta,
            config,
            output_path=str(output_dir / "M00A_pca_preview"),
        )

    if correlation_matrix.empty:
        warnings.append("Initial QC sample-correlation preview was skipped because the matrix was empty.")
        figure_paths["M00B_sample_correlation"] = []
    else:
        figure_paths["M00B_sample_correlation"] = plot_initial_qc_correlation(
            correlation_matrix,
            meta,
            config,
            output_path=str(output_dir / "M00B_sample_correlation"),
        )

    feature_missing_fraction = numeric.isna().mean(axis=1)
    figure_paths["M00C_missingness_overview"] = plot_initial_qc_missingness(
        missing_fraction,
        feature_missing_fraction,
        meta,
        config,
        output_path=str(output_dir / "M00C_missingness_overview"),
    )
    figure_paths["M00D_intensity_distribution"] = plot_initial_qc_intensity_distribution(
        numeric,
        meta,
        config,
        output_path=str(output_dir / "M00D_intensity_distribution"),
    )
    return figure_paths, warnings


def run_initial_qc(
    analysis_view: AnalysisMatrixView,
    knowledge_profile: SoftwareKnowledgeProfile,
    meta: pd.DataFrame | None = None,
    config: M01Config | None = None,
    output_dir: str | Path | None = None,
) -> InitialQCReport:
    numeric = _preview_numeric_matrix(analysis_view)
    user_metadata_available = bool(meta is not None and not meta.empty and not metadata_is_placeholder(meta))
    group_metadata_available = user_metadata_available and metadata_has_values(meta, "group")
    missing_fraction = numeric.isna().mean(axis=0)
    sample_medians = numeric.median(axis=0, skipna=True)
    correlation_matrix = numeric.corr(method="pearson")
    if correlation_matrix.empty and not numeric.empty:
        correlation_matrix = pd.DataFrame(
            np.eye(len(numeric.columns)),
            index=numeric.columns,
            columns=numeric.columns,
        )
    correlation_matrix = correlation_matrix.fillna(0.0)
    for sample in correlation_matrix.columns:
        correlation_matrix.loc[sample, sample] = 1.0
    median_correlation = _median_pairwise_correlation(correlation_matrix)
    flagged_samples = _flagged_samples(missing_fraction, sample_medians, median_correlation)
    warnings: list[str] = []
    if float(missing_fraction.max()) > 0.5:
        warnings.append("At least one sample has more than 50% missing values before preprocessing.")
    if knowledge_profile.risk_notes:
        warnings.extend(knowledge_profile.risk_notes)
    if not user_metadata_available:
        warnings.append("No sample metadata provided; only unlabeled QC and unsupervised exploration are available.")
    elif not group_metadata_available:
        warnings.append("Sample metadata has no group column; group-aware filtering cannot be applied.")
    if flagged_samples:
        warnings.append("Potential sample outliers detected in initial QC: " + ", ".join(flagged_samples))
    figure_paths: dict[str, list[str]] = {}
    if config is not None and output_dir is not None:
        figure_paths, preview_warnings = _render_initial_qc_figures(
            numeric=numeric,
            missing_fraction=missing_fraction,
            correlation_matrix=correlation_matrix,
            meta=meta,
            config=config,
            output_dir=Path(output_dir),
        )
        warnings.extend(preview_warnings)
    return InitialQCReport(
        software_id=analysis_view.software_id,
        source_engine=analysis_view.source_engine,
        input_summary={
            "feature_count": int(numeric.shape[0]),
            "sample_count": int(numeric.shape[1]),
            "sample_columns": numeric.columns.tolist(),
            "metadata_available": user_metadata_available,
        },
        missingness_summary={
            "sample_missing_fraction": {sample: float(value) for sample, value in missing_fraction.items()},
            "median_missing_fraction": float(missing_fraction.median()) if not missing_fraction.empty else 0.0,
            "feature_missing_fraction_distribution": {
                "median": float(numeric.isna().mean(axis=1).median()) if not numeric.empty else 0.0,
                "q75": float(numeric.isna().mean(axis=1).quantile(0.75)) if not numeric.empty else 0.0,
                "max": float(numeric.isna().mean(axis=1).max()) if not numeric.empty else 0.0,
            },
        },
        distribution_summary={
            "sample_medians": {sample: float(value) for sample, value in sample_medians.items()},
            "global_min": float(numeric.min(skipna=True).min()) if not numeric.empty else 0.0,
            "global_max": float(numeric.max(skipna=True).max()) if not numeric.empty else 0.0,
        },
        flagged_samples=flagged_samples,
        figure_paths=figure_paths,
        warnings=warnings,
        knowledge_summary={
            "knowledge_version": knowledge_profile.knowledge_version,
            "display_name": knowledge_profile.display_name,
            "software_version_scope": knowledge_profile.software_version_scope,
            "evidence_level": knowledge_profile.evidence_level,
            "last_reviewed": knowledge_profile.last_reviewed,
            "source_summary": knowledge_profile.source_summary,
            "sources": knowledge_profile.sources,
            "external_sources": knowledge_profile.external_sources,
            "common_research_practice_notes": knowledge_profile.common_research_practice_notes,
            "recommended_flags_to_filter_by_default": knowledge_profile.recommended_flags_to_filter_by_default,
        },
    )
