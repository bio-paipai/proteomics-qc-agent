from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from ..config import M01Config
from ..schemas import AnalysisMatrixView, InitialQCReport, SoftwareKnowledgeProfile
from ..utils import metadata_has_values, metadata_is_placeholder
from .common import detect_flagged_samples
from .correlation import (
    compute_correlation_matrix,
    median_pairwise_correlation,
    plot_initial_qc_correlation,
    write_correlation_table,
)
from .identification import (
    build_identification_summary_table,
    plot_initial_qc_intensity_distribution,
    write_identification_summary_table,
)
from .missingness import compute_missingness, plot_initial_qc_missingness
from .pca import compute_pca_projection, plot_initial_qc_pca, write_pca_coordinates_table


def _preview_numeric_matrix(analysis_view: AnalysisMatrixView) -> pd.DataFrame:
    matrix = analysis_view.expression_matrix.copy()
    missing_tokens = analysis_view.value_semantics.get("missing_value_tokens", [0, "0", "NA", "NaN", ""])
    matrix = matrix.replace(missing_tokens, pd.NA)
    numeric = matrix.apply(pd.to_numeric, errors="coerce")
    if not bool(analysis_view.value_semantics.get("is_logged", False)):
        numeric = numeric.where(numeric > 0)
        numeric = np.log2(numeric)
    return numeric


def _render_initial_qc_figures(
    numeric: pd.DataFrame,
    missing_fraction: pd.Series,
    feature_missing_fraction: pd.Series,
    correlation_matrix: pd.DataFrame,
    pca_payload: tuple[pd.DataFrame, tuple[float, float]] | None,
    meta: pd.DataFrame | None,
    config: M01Config,
    output_dir: Path,
) -> tuple[dict[str, list[str]], list[str]]:
    figure_paths: dict[str, list[str]] = {}
    warnings: list[str] = []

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


def _write_initial_qc_tables(
    numeric: pd.DataFrame,
    missing_fraction: pd.Series,
    sample_medians: pd.Series,
    correlation_matrix: pd.DataFrame,
    median_correlation: pd.Series,
    pca_payload: tuple[pd.DataFrame, tuple[float, float]] | None,
    meta: pd.DataFrame | None,
    output_dir: Path,
) -> dict[str, str]:
    tables_dir = output_dir.parent / "tables"
    tables_dir.mkdir(parents=True, exist_ok=True)
    identification_summary = build_identification_summary_table(
        numeric=numeric,
        missing_fraction=missing_fraction,
        sample_medians=sample_medians,
        median_correlation=median_correlation,
        meta=meta,
    )
    return {
        "M00_pca_coordinates": write_pca_coordinates_table(pca_payload, meta, tables_dir),
        "M00_sample_correlation_matrix": write_correlation_table(correlation_matrix, tables_dir),
        "M00_sample_identification_counts": write_identification_summary_table(identification_summary, tables_dir),
    }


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
    missing_fraction, feature_missing_fraction = compute_missingness(numeric)
    sample_medians = numeric.median(axis=0, skipna=True)
    correlation_matrix = compute_correlation_matrix(numeric)
    median_correlation = median_pairwise_correlation(correlation_matrix)
    flagged_samples = detect_flagged_samples(missing_fraction, sample_medians, median_correlation)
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
    table_paths: dict[str, str] = {}
    if config is not None and output_dir is not None:
        pca_payload = compute_pca_projection(numeric)
        figure_paths, preview_warnings = _render_initial_qc_figures(
            numeric=numeric,
            missing_fraction=missing_fraction,
            feature_missing_fraction=feature_missing_fraction,
            correlation_matrix=correlation_matrix,
            pca_payload=pca_payload,
            meta=meta,
            config=config,
            output_dir=Path(output_dir),
        )
        table_paths = _write_initial_qc_tables(
            numeric=numeric,
            missing_fraction=missing_fraction,
            sample_medians=sample_medians,
            correlation_matrix=correlation_matrix,
            median_correlation=median_correlation,
            pca_payload=pca_payload,
            meta=meta,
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
                "median": float(feature_missing_fraction.median()) if not feature_missing_fraction.empty else 0.0,
                "q75": float(feature_missing_fraction.quantile(0.75)) if not feature_missing_fraction.empty else 0.0,
                "max": float(feature_missing_fraction.max()) if not feature_missing_fraction.empty else 0.0,
            },
        },
        distribution_summary={
            "sample_medians": {sample: float(value) for sample, value in sample_medians.items()},
            "global_min": float(numeric.min(skipna=True).min()) if not numeric.empty else 0.0,
            "global_max": float(numeric.max(skipna=True).max()) if not numeric.empty else 0.0,
        },
        flagged_samples=flagged_samples,
        figure_paths=figure_paths,
        table_paths=table_paths,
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
