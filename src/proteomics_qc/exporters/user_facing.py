from __future__ import annotations

from pathlib import Path

import pandas as pd


def _ordered_columns(frame: pd.DataFrame, preferred: list[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for column in preferred:
        if column in frame.columns and column not in seen:
            ordered.append(column)
            seen.add(column)
    for column in frame.columns:
        if column not in seen:
            ordered.append(column)
            seen.add(column)
    return ordered


def _minimized_sample_metadata(sample_metadata: pd.DataFrame) -> pd.DataFrame:
    metadata = sample_metadata.copy()
    preferred = ["sample_id", "source_sample_column", "group", "batch"]
    ordered = [column for column in preferred if column in metadata.columns]
    if not ordered:
        return metadata.reset_index(drop=True)
    remaining = [
        column
        for column in metadata.columns
        if column not in ordered and not metadata[column].isna().all()
    ]
    return metadata[ordered + remaining].reset_index(drop=True)


def _default_analysis_table(
    feature_metadata: pd.DataFrame,
    analysis_matrix: pd.DataFrame,
) -> pd.DataFrame:
    metadata = feature_metadata.copy()
    if "feature_id" not in metadata.columns:
        metadata.insert(0, "feature_id", metadata.index.astype(str))
    matrix = analysis_matrix.copy()
    matrix.index = matrix.index.astype(str)
    merged = metadata.set_index("feature_id").join(matrix, how="inner")
    merged.insert(0, "feature_id", merged.index.astype(str))
    return merged.reset_index(drop=True)


def _diann_analysis_table(
    feature_metadata: pd.DataFrame,
    analysis_matrix: pd.DataFrame,
) -> pd.DataFrame:
    metadata = feature_metadata.copy()
    metadata.index = metadata.index.astype(str)
    if "feature_id" not in metadata.columns:
        metadata.insert(0, "feature_id", metadata.index.astype(str))
    keep = [
        "feature_id",
        "protein_group",
        "primary_accession",
        "gene_symbol",
        "description",
        "q_value",
    ]
    trimmed = metadata[_ordered_columns(metadata, keep)].copy()
    # Drop high-noise technical fields from the default DIA-NN view unless they carry real values.
    noisy = {
        "source_identifier",
        "is_contaminant",
        "is_decoy",
        "is_reverse",
        "peptide_count",
        "unique_peptide_count",
        "razor_peptide_count",
        "psm_count",
        "pep",
        "confidence_score",
        "source_row_index",
    }
    drop_columns = [
        column
        for column in trimmed.columns
        if column in noisy or trimmed[column].isna().all()
    ]
    trimmed = trimmed.drop(columns=drop_columns, errors="ignore")
    merged = trimmed.set_index("feature_id").join(analysis_matrix.copy(), how="inner")
    merged.insert(0, "feature_id", merged.index.astype(str))
    return merged.reset_index(drop=True)


def export_user_facing_results(
    software_id: str,
    analysis_matrix: pd.DataFrame,
    feature_metadata: pd.DataFrame,
    sample_metadata: pd.DataFrame,
    output_dir: str | Path,
) -> dict[str, str]:
    results_dir = Path(output_dir)
    results_dir.mkdir(parents=True, exist_ok=True)
    minimal_sample_metadata = _minimized_sample_metadata(sample_metadata)
    sample_metadata_path = results_dir / "sample_metadata.csv"
    minimal_sample_metadata.to_csv(sample_metadata_path, index=False)

    if software_id == "diann":
        analysis_table_path = results_dir / "diann_analysis_table.csv"
        _diann_analysis_table(feature_metadata, analysis_matrix).to_csv(analysis_table_path, index=False)
        return {
            "analysis_table_path": str(analysis_table_path),
            "sample_metadata_path": str(sample_metadata_path),
        }

    analysis_matrix_path = results_dir / "analysis_matrix.csv"
    feature_metadata_path = results_dir / "feature_metadata.csv"
    _default_analysis_table(feature_metadata, analysis_matrix).to_csv(analysis_matrix_path, index=False)
    feature_metadata.reset_index(drop=True).to_csv(feature_metadata_path, index=False)
    return {
        "analysis_matrix_path": str(analysis_matrix_path),
        "feature_metadata_path": str(feature_metadata_path),
        "sample_metadata_path": str(sample_metadata_path),
    }
