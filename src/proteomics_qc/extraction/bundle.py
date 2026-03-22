from __future__ import annotations

import io
from pathlib import Path
from typing import Any
from zipfile import ZipFile

import pandas as pd

from .._rules.loader import guess_header_row
from ..knowledge import load_knowledge_profile
from ..recognition.preview import choose_archive_member, choose_directory_member
from ..schemas import CanonicalProteinMatrix, SoftwareKnowledgeProfile, SoftwareRawBundle
from ..utils import coerce_numeric_frame, ensure_unique, infer_separator, pick_first


def _read_table(path: Path) -> tuple[pd.DataFrame, dict[str, Any]]:
    suffix = path.suffix.lower()
    meta: dict[str, Any] = {
        "archive_member": "",
        "directory_member": "",
        "sheet_name": None,
        "header_row": None,
    }
    if path.is_dir():
        member = choose_directory_member(path)
        with member.open("r", encoding="utf-8", errors="replace") as handle:
            text = handle.read()
        meta["directory_member"] = member.name
        meta["header_row"] = guess_header_row(text)
        frame = pd.read_csv(
            io.StringIO(text),
            sep=infer_separator(member),
            low_memory=False,
            skiprows=meta["header_row"],
        )
        return frame, meta
    if suffix in {".xlsx", ".xls"}:
        frame = pd.read_excel(path)
        meta["sheet_name"] = 0
        return frame, meta
    if suffix == ".zip":
        member = choose_archive_member(path)
        with ZipFile(path) as archive:
            with archive.open(member) as handle:
                text = handle.read().decode("utf-8", errors="replace")
        meta["archive_member"] = member
        meta["header_row"] = guess_header_row(text)
        frame = pd.read_csv(
            io.StringIO(text),
            sep=infer_separator(Path(member)),
            low_memory=False,
            skiprows=meta["header_row"],
        )
        return frame, meta
    if suffix in {".csv", ".tsv", ".txt"}:
        with path.open("r", encoding="utf-8", errors="replace") as handle:
            text = handle.read()
        meta["header_row"] = guess_header_row(text)
        frame = pd.read_csv(
            io.StringIO(text),
            sep=infer_separator(path),
            low_memory=False,
            skiprows=meta["header_row"],
        )
        return frame, meta
    frame = pd.read_csv(path, sep=None, engine="python", low_memory=False)
    return frame, meta


def _text_series(frame: pd.DataFrame, candidates: list[str], default: str = "") -> pd.Series:
    column = pick_first(frame.columns, candidates)
    if column is None:
        return pd.Series(default, index=frame.index, dtype=object)
    return frame[column].fillna(default).astype(str)


def _numeric_series(frame: pd.DataFrame, candidates: list[str]) -> pd.Series:
    column = pick_first(frame.columns, candidates)
    if column is None:
        return pd.Series(pd.NA, index=frame.index)
    return pd.to_numeric(frame[column], errors="coerce")


def _flag_series(frame: pd.DataFrame, candidates: list[str]) -> pd.Series:
    column = pick_first(frame.columns, candidates)
    if column is None:
        return pd.Series(False, index=frame.index)
    lowered = frame[column].fillna("").astype(str).str.strip().str.lower()
    return lowered.isin({"true", "1", "yes", "y", "+", "contaminant", "decoy", "reverse"})


def _deduplicate_feature_ids(series: pd.Series) -> pd.Series:
    values = series.fillna("unassigned").astype(str).copy()
    if not values.duplicated(keep=False).any():
        return values
    counts = values.groupby(values).cumcount()
    return values + counts.astype(str).radd("__dup")


def _column_hints(profile: SoftwareKnowledgeProfile, key: str) -> list[str]:
    return [str(item) for item in profile.column_hints.get(key, [])]


def _sample_exclusions(profile: SoftwareKnowledgeProfile) -> set[str]:
    excluded: set[str] = set()
    for key, values in profile.column_hints.items():
        if key == "sample_id_candidates":
            excluded.update(str(value).lower() for value in values)
            continue
        excluded.update(str(value).lower() for value in values)
    return excluded


def _columns_matching_token(
    frame: pd.DataFrame,
    token: str,
    exclude: set[str],
) -> list[str]:
    lowered_token = token.lower()
    matches: list[str] = []
    for column in frame.columns:
        label = str(column)
        lowered = label.lower()
        if lowered in exclude:
            continue
        if lowered.startswith(lowered_token):
            matches.append(label)
    return matches


def _select_expression_columns(frame: pd.DataFrame, profile: SoftwareKnowledgeProfile) -> list[str]:
    exclude = _sample_exclusions(profile)
    for token in profile.preferred_expression_columns:
        selected = _columns_matching_token(frame, token, exclude)
        if selected:
            return selected
    for token in profile.fallback_expression_columns:
        selected = _columns_matching_token(frame, token, exclude)
        if selected:
            return selected
    if profile.sample_prefixes:
        for prefix in profile.sample_prefixes:
            selected = []
            lowered_prefix = prefix.lower()
            for column in frame.columns:
                label = str(column)
                lowered = label.lower()
                if lowered in exclude:
                    continue
                if lowered.startswith(lowered_prefix):
                    selected.append(label)
            if selected:
                return selected
    numeric_like = frame.drop(columns=[column for column in frame.columns if str(column).lower() in exclude], errors="ignore")
    numeric_frame = coerce_numeric_frame(numeric_like.copy())
    return [str(column) for column in numeric_frame.columns if numeric_frame[column].notna().any()]


def _feature_metadata(frame: pd.DataFrame, profile: SoftwareKnowledgeProfile, feature_ids: pd.Series, source_ids: pd.Series) -> pd.DataFrame:
    metadata = pd.DataFrame(index=feature_ids.astype(str))
    metadata["feature_id"] = feature_ids.astype(str).values
    metadata["source_identifier"] = source_ids.fillna("").astype(str).values
    metadata["primary_accession"] = _text_series(frame, _column_hints(profile, "accession_candidates")).values
    metadata["gene_symbol"] = _text_series(frame, _column_hints(profile, "gene_symbol_candidates")).values
    metadata["description"] = _text_series(frame, _column_hints(profile, "description_candidates")).values
    metadata["protein_group"] = _text_series(
        frame,
        _column_hints(profile, "protein_group_candidates"),
        default="",
    ).values
    metadata["is_contaminant"] = _flag_series(frame, _column_hints(profile, "contaminant_flag_candidates")).values
    metadata["is_decoy"] = _flag_series(frame, _column_hints(profile, "decoy_flag_candidates")).values
    metadata["is_reverse"] = _flag_series(frame, _column_hints(profile, "reverse_flag_candidates")).values
    metadata["peptide_count"] = _numeric_series(frame, _column_hints(profile, "peptide_count_candidates")).values
    metadata["unique_peptide_count"] = _numeric_series(
        frame, _column_hints(profile, "unique_peptide_count_candidates")
    ).values
    metadata["razor_peptide_count"] = _numeric_series(
        frame, _column_hints(profile, "razor_peptide_count_candidates")
    ).values
    metadata["psm_count"] = _numeric_series(frame, _column_hints(profile, "psm_count_candidates")).values
    metadata["q_value"] = _numeric_series(frame, _column_hints(profile, "q_value_candidates")).values
    metadata["pep"] = _numeric_series(frame, _column_hints(profile, "pep_candidates")).values
    metadata["confidence_score"] = _numeric_series(frame, _column_hints(profile, "confidence_candidates")).values
    metadata["source_row_index"] = range(1, len(frame) + 1)
    if not metadata["protein_group"].astype(str).str.strip().any():
        metadata["protein_group"] = source_ids.fillna("").astype(str).values
    if not metadata["primary_accession"].astype(str).str.strip().any():
        metadata["primary_accession"] = source_ids.fillna("").astype(str).values
    return metadata


def _infer_value_semantics(expression_columns: list[str]) -> dict[str, Any]:
    lowered = [column.lower() for column in expression_columns]
    scale = "linear"
    if any("log2" in column for column in lowered):
        scale = "log2"
    elif any("log10" in column for column in lowered):
        scale = "log10"
    is_normalized = any("normalized" in column for column in lowered)
    return {
        "abundance_kind": "intensity",
        "scale": scale,
        "is_logged": scale in {"log2", "log10"},
        "is_normalized": is_normalized,
        "normalization_label": "vendor-reported" if is_normalized else "",
        "missing_value_tokens": [0, "0", "NA", "NaN", ""],
    }


def _wide_bundle(path: Path, frame: pd.DataFrame, profile: SoftwareKnowledgeProfile, read_meta: dict[str, Any]) -> SoftwareRawBundle:
    identifier_column = pick_first(frame.columns, _column_hints(profile, "identifier_candidates"))
    if identifier_column is None:
        identifier_column = str(frame.columns[0])
    source_ids = frame[identifier_column].fillna("unassigned").astype(str)
    feature_ids = _deduplicate_feature_ids(source_ids)
    expression_columns = _select_expression_columns(frame, profile)
    if not expression_columns:
        raise ValueError(f"No expression columns detected for {profile.display_name}.")
    assay = coerce_numeric_frame(frame[expression_columns].copy())
    assay.index = feature_ids.astype(str)
    ensure_unique(expression_columns, "raw expression columns")
    sample_metadata = pd.DataFrame(
        {
            "sample_id": expression_columns,
            "source_sample_column": expression_columns,
            "group": "",
            "batch": "",
        }
    )
    sample_metadata.index = sample_metadata["sample_id"]
    warnings: list[str] = []
    if not _text_series(frame, _column_hints(profile, "gene_symbol_candidates")).astype(str).str.strip().any():
        warnings.append("gene symbol unavailable")
    return SoftwareRawBundle(
        software_id=profile.software_id,
        display_name=profile.display_name,
        source_engine=profile.software_id,
        input_path=str(path),
        assay_candidates=assay,
        expression_column_candidates=expression_columns,
        feature_metadata=_feature_metadata(frame, profile, feature_ids, source_ids),
        sample_metadata=sample_metadata,
        value_semantics=_infer_value_semantics(expression_columns),
        provenance={
            "input_path": str(path.resolve()) if path.exists() else str(path),
            "read_options": read_meta,
            "knowledge_version": profile.knowledge_version,
            "selected_identifier_column": identifier_column,
        },
        extraction_warnings=warnings,
        source_table_columns=[str(column) for column in frame.columns],
        knowledge_version=profile.knowledge_version,
        support_level=profile.default_support_level,
    )


def _skyline_bundle(path: Path, frame: pd.DataFrame, profile: SoftwareKnowledgeProfile, read_meta: dict[str, Any]) -> SoftwareRawBundle:
    protein_column = pick_first(frame.columns, _column_hints(profile, "identifier_candidates")) or str(frame.columns[0])
    sample_column = pick_first(frame.columns, _column_hints(profile, "sample_id_candidates")) or "Replicate"
    area_column = None
    for token in profile.preferred_expression_columns + profile.fallback_expression_columns:
        area_column = pick_first(frame.columns, [column for column in frame.columns if token.lower() in str(column).lower()])
        if area_column:
            break
    if area_column is None:
        numeric_columns = [column for column in frame.columns if pd.to_numeric(frame[column], errors="coerce").notna().any()]
        if not numeric_columns:
            raise ValueError("No numeric area-like columns detected for Skyline export.")
        area_column = str(numeric_columns[0])
    working = frame[[protein_column, sample_column, area_column]].copy()
    working.columns = ["protein", "sample", "abundance"]
    working["sample"] = working["sample"].fillna("unknown").astype(str)
    pivot = (
        pd.pivot_table(
            working,
            index="protein",
            columns="sample",
            values="abundance",
            aggfunc="mean",
        )
        .sort_index(axis=1)
    )
    pivot.index = _deduplicate_feature_ids(pd.Series(pivot.index.astype(str), index=pivot.index)).tolist()
    sample_metadata = pd.DataFrame(
        {
            "sample_id": pivot.columns.astype(str),
            "source_sample_column": pivot.columns.astype(str),
            "group": "",
            "batch": "",
        }
    )
    sample_metadata.index = sample_metadata["sample_id"]
    feature_metadata = pd.DataFrame(index=pivot.index.astype(str))
    feature_metadata["feature_id"] = pivot.index.astype(str)
    feature_metadata["source_identifier"] = pivot.index.astype(str)
    feature_metadata["primary_accession"] = pivot.index.astype(str)
    feature_metadata["gene_symbol"] = ""
    feature_metadata["description"] = ""
    feature_metadata["protein_group"] = pivot.index.astype(str)
    feature_metadata["source_row_index"] = range(1, len(feature_metadata) + 1)
    return SoftwareRawBundle(
        software_id=profile.software_id,
        display_name=profile.display_name,
        source_engine=profile.software_id,
        input_path=str(path),
        assay_candidates=coerce_numeric_frame(pivot.copy()),
        expression_column_candidates=pivot.columns.astype(str).tolist(),
        feature_metadata=feature_metadata,
        sample_metadata=sample_metadata,
        value_semantics=_infer_value_semantics(pivot.columns.astype(str).tolist()),
        provenance={
            "input_path": str(path.resolve()) if path.exists() else str(path),
            "read_options": read_meta,
            "knowledge_version": profile.knowledge_version,
            "selected_identifier_column": protein_column,
            "selected_sample_column": sample_column,
            "selected_abundance_column": area_column,
            "derived_by": "skyline_pivot",
        },
        extraction_warnings=["Skyline long-form export was pivoted by replicate into an analysis-ready matrix."],
        source_table_columns=[str(column) for column in frame.columns],
        knowledge_version=profile.knowledge_version,
        support_level=profile.default_support_level,
    )


def extract_raw_bundle(
    input_path: str | Path,
    software_id: str,
    knowledge_profile: SoftwareKnowledgeProfile | None = None,
) -> SoftwareRawBundle:
    path = Path(input_path)
    if software_id == "canonical":
        canonical = CanonicalProteinMatrix.load_package(path)
        profile = knowledge_profile or load_knowledge_profile(canonical.source_engine)
        return SoftwareRawBundle(
            software_id=canonical.source_engine,
            display_name=profile.display_name,
            source_engine=canonical.source_engine,
            input_path=str(path),
            assay_candidates=canonical.assay_matrix.copy(),
            expression_column_candidates=canonical.sample_columns,
            feature_metadata=canonical.feature_metadata.copy(),
            sample_metadata=canonical.sample_metadata.copy(),
            value_semantics=canonical.value_semantics.copy(),
            provenance=canonical.provenance.copy(),
            extraction_warnings=[],
            source_table_columns=canonical.to_dataframe().columns.tolist(),
            knowledge_version=profile.knowledge_version,
            support_level="first-tier",
        )
    profile = knowledge_profile or load_knowledge_profile(software_id)
    frame, read_meta = _read_table(path)
    if software_id == "skyline":
        return _skyline_bundle(path, frame, profile, read_meta)
    return _wide_bundle(path, frame, profile, read_meta)
