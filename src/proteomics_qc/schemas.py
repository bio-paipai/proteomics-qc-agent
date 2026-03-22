from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd

from .utils import ensure_unique, normalize_sample_name


CANONICAL_PACKAGE_VERSION = 2
CANONICAL_ASSAY_FILE = "canonical_assay_matrix.csv"
CANONICAL_FEATURE_METADATA_FILE = "canonical_feature_metadata.csv"
CANONICAL_SAMPLE_METADATA_FILE = "canonical_sample_metadata.csv"
CANONICAL_PROVENANCE_FILE = "canonical_provenance.json"
CANONICAL_MANIFEST_FILE = "canonical_manifest.json"

FEATURE_METADATA_COLUMNS = [
    "feature_id",
    "source_identifier",
    "primary_accession",
    "gene_symbol",
    "description",
    "protein_group",
    "is_contaminant",
    "is_decoy",
    "is_reverse",
    "peptide_count",
    "unique_peptide_count",
    "razor_peptide_count",
    "psm_count",
    "q_value",
    "pep",
    "confidence_score",
    "source_row_index",
]

SAMPLE_METADATA_COLUMNS = ["sample_id", "source_sample_column", "group", "batch"]


def _bool_series(series: pd.Series) -> pd.Series:
    lowered = series.fillna("").astype(str).str.strip().str.lower()
    return lowered.isin({"true", "1", "yes", "y", "+", "contaminant", "decoy", "reverse"})


def _prepare_feature_metadata(matrix: pd.DataFrame, metadata: pd.DataFrame) -> pd.DataFrame:
    prepared = metadata.copy() if not metadata.empty else pd.DataFrame(index=matrix.index)
    if "feature_id" not in prepared.columns:
        prepared.insert(0, "feature_id", matrix.index.astype(str))
    prepared["feature_id"] = prepared["feature_id"].fillna("").astype(str)
    prepared.index = prepared["feature_id"]
    prepared = prepared.reindex(matrix.index)
    prepared["feature_id"] = prepared.index.astype(str)
    defaults: dict[str, Any] = {
        "source_identifier": "",
        "primary_accession": "",
        "gene_symbol": "",
        "description": "",
        "protein_group": "",
        "is_contaminant": False,
        "is_decoy": False,
        "is_reverse": False,
        "peptide_count": pd.NA,
        "unique_peptide_count": pd.NA,
        "razor_peptide_count": pd.NA,
        "psm_count": pd.NA,
        "q_value": pd.NA,
        "pep": pd.NA,
        "confidence_score": pd.NA,
        "source_row_index": pd.NA,
    }
    for column, default in defaults.items():
        if column not in prepared.columns:
            prepared[column] = default
    for flag in ("is_contaminant", "is_decoy", "is_reverse"):
        prepared[flag] = _bool_series(prepared[flag])
    ordered = FEATURE_METADATA_COLUMNS + [
        column for column in prepared.columns if column not in FEATURE_METADATA_COLUMNS
    ]
    return prepared[ordered]


def _prepare_sample_metadata(matrix: pd.DataFrame, metadata: pd.DataFrame) -> pd.DataFrame:
    if metadata.empty:
        prepared = pd.DataFrame(
            {
                "sample_id": matrix.columns,
                "source_sample_column": matrix.columns,
                "group": "",
                "batch": "",
            }
        )
    else:
        prepared = metadata.copy()
        if "sample_id" not in prepared.columns:
            prepared.insert(0, "sample_id", prepared.index.astype(str))
        if "source_sample_column" not in prepared.columns:
            prepared["source_sample_column"] = prepared["sample_id"]
    prepared["sample_id"] = prepared["sample_id"].fillna("").astype(str)
    prepared["source_sample_column"] = prepared["source_sample_column"].fillna("").astype(str)
    prepared.index = prepared["sample_id"]
    for column in SAMPLE_METADATA_COLUMNS:
        if column not in prepared.columns:
            prepared[column] = ""
    for sample in matrix.columns:
        if sample not in prepared.index:
            prepared.loc[sample, "sample_id"] = sample
            prepared.loc[sample, "source_sample_column"] = sample
            prepared.loc[sample, "group"] = ""
            prepared.loc[sample, "batch"] = ""
    ordered = SAMPLE_METADATA_COLUMNS + [
        column for column in prepared.columns if column not in SAMPLE_METADATA_COLUMNS
    ]
    return prepared.loc[matrix.columns, ordered]


@dataclass
class CanonicalProteinMatrix:
    assay_matrix: pd.DataFrame
    feature_metadata: pd.DataFrame
    intensity_type: str
    source_engine: str
    support_tier: str = "first-tier"
    field_mappings: dict[str, str] = field(default_factory=dict)
    sample_metadata: pd.DataFrame = field(default_factory=pd.DataFrame)
    provenance: dict[str, Any] = field(default_factory=dict)
    value_semantics: dict[str, Any] = field(default_factory=dict)
    analysis_defaults: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        matrix = self.assay_matrix.copy()
        matrix.index = matrix.index.astype(str)
        matrix.columns = [str(column) for column in matrix.columns]
        self.assay_matrix = matrix
        self.feature_metadata = _prepare_feature_metadata(matrix, self.feature_metadata)
        self.sample_metadata = _prepare_sample_metadata(matrix, self.sample_metadata)
        self.value_semantics = {
            "abundance_kind": "intensity",
            "scale": self.intensity_type,
            "is_logged": self.intensity_type.lower() in {"log2", "log10"},
            "is_normalized": False,
            "normalization_label": "",
            "missing_value_tokens": [0, "0", "NA", "NaN", ""],
            **self.value_semantics,
        }
        self.analysis_defaults = {
            "exclude_flags": ["is_decoy", "is_contaminant", "is_reverse"],
            **self.analysis_defaults,
        }
        self.provenance = {
            "input_path": "",
            "input_mode": "",
            "source_engine": self.source_engine,
            **self.provenance,
        }

    @property
    def matrix(self) -> pd.DataFrame:
        return self.assay_matrix

    @property
    def sample_columns(self) -> list[str]:
        return self.assay_matrix.columns.tolist()

    @property
    def feature_count(self) -> int:
        return int(self.assay_matrix.shape[0])

    @property
    def analysis_matrix(self) -> pd.DataFrame:
        return self.assay_matrix.loc[self.analysis_feature_mask()].copy()

    def analysis_feature_mask(self) -> pd.Series:
        mask = pd.Series(True, index=self.assay_matrix.index, dtype=bool)
        for flag in self.analysis_defaults.get("exclude_flags", []):
            if flag in self.feature_metadata.columns:
                mask &= ~_bool_series(self.feature_metadata[flag])
        return mask

    def analysis_exclusion_summary(self) -> dict[str, int]:
        summary = {
            flag: int(_bool_series(self.feature_metadata[flag]).sum())
            for flag in self.analysis_defaults.get("exclude_flags", [])
            if flag in self.feature_metadata.columns
        }
        summary["retained_feature_count"] = int(self.analysis_feature_mask().sum())
        return summary

    def to_legacy_dataframe(self, use_analysis_view: bool = False) -> pd.DataFrame:
        matrix = self.analysis_matrix if use_analysis_view else self.assay_matrix
        metadata = self.feature_metadata.loc[matrix.index]
        legacy = matrix.copy()
        legacy.insert(0, "gene_name", metadata["gene_symbol"].fillna("").astype(str).values)
        legacy.insert(0, "feature_id", matrix.index.astype(str))
        return legacy

    def to_dataframe(self, use_analysis_view: bool = False) -> pd.DataFrame:
        matrix = self.analysis_matrix if use_analysis_view else self.assay_matrix
        metadata = self.feature_metadata.loc[matrix.index]
        merged = matrix.copy()
        for column in reversed(metadata.columns.tolist()):
            merged.insert(0, column, metadata[column].values)
        return merged

    def attach_external_sample_metadata(self, metadata: pd.DataFrame) -> dict[str, str]:
        existing_by_normalized = {
            normalize_sample_name(sample_id): sample_id
            for sample_id in self.sample_metadata.index.astype(str)
        }
        rename_map: dict[str, str] = {}
        for sample_id in metadata.index.astype(str):
            normalized = normalize_sample_name(sample_id)
            if normalized not in existing_by_normalized:
                raise ValueError(
                    "Metadata contains samples that are missing from the quant matrix: " + sample_id
                )
            rename_map[existing_by_normalized[normalized]] = sample_id
        updated_columns = [rename_map.get(column, column) for column in self.assay_matrix.columns]
        ensure_unique(updated_columns, "sample columns after metadata alignment")
        self.assay_matrix.columns = updated_columns
        self.sample_metadata = self.sample_metadata.rename(index=rename_map)
        self.sample_metadata["sample_id"] = self.sample_metadata.index.astype(str)
        for column in metadata.columns:
            if column in self.sample_metadata.columns:
                self.sample_metadata[column] = self.sample_metadata[column].astype(object)
            self.sample_metadata.loc[metadata.index.astype(str), column] = metadata[column].values
        self.sample_metadata = _prepare_sample_metadata(self.assay_matrix, self.sample_metadata)
        self.provenance["sample_id_mapping"] = {
            source: target for source, target in rename_map.items() if source != target
        }
        return rename_map

    def package_manifest(self) -> dict[str, Any]:
        return {
            "canonical_package_version": CANONICAL_PACKAGE_VERSION,
            "package_type": "proteomics_qc.canonical",
            "source_engine": self.source_engine,
            "support_tier": self.support_tier,
            "field_mappings": self.field_mappings,
            "value_semantics": self.value_semantics,
            "analysis_defaults": self.analysis_defaults,
            "files": {
                "assay_matrix": CANONICAL_ASSAY_FILE,
                "feature_metadata": CANONICAL_FEATURE_METADATA_FILE,
                "sample_metadata": CANONICAL_SAMPLE_METADATA_FILE,
                "provenance": CANONICAL_PROVENANCE_FILE,
            },
        }

    def save_package(self, output_dir: str | Path) -> Path:
        target = Path(output_dir)
        target.mkdir(parents=True, exist_ok=True)
        self.assay_matrix.to_csv(target / CANONICAL_ASSAY_FILE, index_label="feature_id")
        self.feature_metadata.reset_index(drop=True).to_csv(
            target / CANONICAL_FEATURE_METADATA_FILE,
            index=False,
        )
        self.sample_metadata.reset_index(drop=True).to_csv(
            target / CANONICAL_SAMPLE_METADATA_FILE,
            index=False,
        )
        with (target / CANONICAL_PROVENANCE_FILE).open("w", encoding="utf-8") as handle:
            json.dump(self.provenance, handle, ensure_ascii=False, indent=2)
        manifest_path = target / CANONICAL_MANIFEST_FILE
        with manifest_path.open("w", encoding="utf-8") as handle:
            json.dump(self.package_manifest(), handle, ensure_ascii=False, indent=2)
        return manifest_path

    @classmethod
    def load_package(cls, path: str | Path) -> "CanonicalProteinMatrix":
        package = Path(path)
        manifest_path = package / CANONICAL_MANIFEST_FILE if package.is_dir() else package
        with manifest_path.open("r", encoding="utf-8") as handle:
            manifest = json.load(handle)
        base_dir = manifest_path.parent
        files = manifest["files"]
        assay = pd.read_csv(base_dir / files["assay_matrix"], index_col=0)
        feature_metadata = pd.read_csv(base_dir / files["feature_metadata"])
        sample_metadata = pd.read_csv(base_dir / files["sample_metadata"])
        with (base_dir / files["provenance"]).open("r", encoding="utf-8") as handle:
            provenance = json.load(handle)
        value_semantics = manifest.get("value_semantics", {})
        return cls(
            assay_matrix=assay,
            feature_metadata=feature_metadata,
            sample_metadata=sample_metadata,
            provenance=provenance,
            value_semantics=value_semantics,
            analysis_defaults=manifest.get("analysis_defaults", {}),
            intensity_type=str(value_semantics.get("scale", "linear")),
            source_engine=manifest.get("source_engine", provenance.get("source_engine", "canonical")),
            support_tier=manifest.get("support_tier", "first-tier"),
            field_mappings=manifest.get("field_mappings", {}),
        )


@dataclass
class InspectionResult:
    input_mode: str
    source_engine: str
    support_tier: str
    confidence: float
    reasons: list[str]
    sample_columns: list[str]
    field_mappings: dict[str, str]
    rule_source: str = ""
    rule_path: str = ""
    read_options: dict[str, Any] = field(default_factory=dict)
    semantic_warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "input_mode": self.input_mode,
            "source_engine": self.source_engine,
            "support_tier": self.support_tier,
            "confidence": self.confidence,
            "reasons": self.reasons,
            "sample_columns": self.sample_columns,
            "field_mappings": self.field_mappings,
            "rule_source": self.rule_source,
            "rule_path": self.rule_path,
            "read_options": self.read_options,
            "semantic_warnings": self.semantic_warnings,
        }


@dataclass
class SoftwareKnowledgeProfile:
    software_id: str
    display_name: str
    knowledge_version: str
    software_version_scope: str = ""
    evidence_level: str = "curated_internal"
    last_reviewed: str = ""
    source_summary: str = ""
    sources: list[dict[str, str]] = field(default_factory=list)
    external_sources: list[dict[str, str]] = field(default_factory=list)
    preferred_expression_columns: list[str] = field(default_factory=list)
    fallback_expression_columns: list[str] = field(default_factory=list)
    recommended_feature_fields: list[str] = field(default_factory=list)
    recommended_flags_to_mark: list[str] = field(default_factory=list)
    recommended_flags_to_filter_by_default: list[str] = field(default_factory=list)
    recommended_transform: str = "auto"
    recommended_normalization_candidates: list[str] = field(default_factory=list)
    risk_notes: list[str] = field(default_factory=list)
    common_research_practice_notes: list[str] = field(default_factory=list)
    column_hints: dict[str, list[str]] = field(default_factory=dict)
    sample_prefixes: list[str] = field(default_factory=list)
    default_support_level: str = "recognized"
    default_study_design_hints: list[str] = field(default_factory=list)
    flag_reliability: dict[str, str] = field(default_factory=dict)
    normalization_caution: str = ""
    filtering_caution: str = ""
    supports_group_filtering: bool = True
    supports_batch_summary: bool = True
    targeted_mode_hint: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "software_id": self.software_id,
            "display_name": self.display_name,
            "knowledge_version": self.knowledge_version,
            "software_version_scope": self.software_version_scope,
            "evidence_level": self.evidence_level,
            "last_reviewed": self.last_reviewed,
            "source_summary": self.source_summary,
            "sources": self.sources,
            "external_sources": self.external_sources,
            "preferred_expression_columns": self.preferred_expression_columns,
            "fallback_expression_columns": self.fallback_expression_columns,
            "recommended_feature_fields": self.recommended_feature_fields,
            "recommended_flags_to_mark": self.recommended_flags_to_mark,
            "recommended_flags_to_filter_by_default": self.recommended_flags_to_filter_by_default,
            "recommended_transform": self.recommended_transform,
            "recommended_normalization_candidates": self.recommended_normalization_candidates,
            "risk_notes": self.risk_notes,
            "common_research_practice_notes": self.common_research_practice_notes,
            "column_hints": self.column_hints,
            "sample_prefixes": self.sample_prefixes,
            "default_support_level": self.default_support_level,
            "default_study_design_hints": self.default_study_design_hints,
            "flag_reliability": self.flag_reliability,
            "normalization_caution": self.normalization_caution,
            "filtering_caution": self.filtering_caution,
            "supports_group_filtering": self.supports_group_filtering,
            "supports_batch_summary": self.supports_batch_summary,
            "targeted_mode_hint": self.targeted_mode_hint,
        }


@dataclass
class SoftwareRawBundle:
    software_id: str
    display_name: str
    source_engine: str
    input_path: str
    assay_candidates: pd.DataFrame
    expression_column_candidates: list[str]
    feature_metadata: pd.DataFrame
    sample_metadata: pd.DataFrame
    value_semantics: dict[str, Any] = field(default_factory=dict)
    provenance: dict[str, Any] = field(default_factory=dict)
    extraction_warnings: list[str] = field(default_factory=list)
    source_table_columns: list[str] = field(default_factory=list)
    knowledge_version: str = ""
    support_level: str = "recognized"

    def __post_init__(self) -> None:
        matrix = self.assay_candidates.copy()
        matrix.index = matrix.index.astype(str)
        matrix.columns = [str(column) for column in matrix.columns]
        self.assay_candidates = matrix
        self.expression_column_candidates = [str(column) for column in self.expression_column_candidates]
        self.feature_metadata = _prepare_feature_metadata(matrix, self.feature_metadata)
        self.sample_metadata = _prepare_sample_metadata(matrix, self.sample_metadata)
        self.value_semantics = {
            "abundance_kind": "intensity",
            "scale": "linear",
            "is_logged": False,
            "is_normalized": False,
            "normalization_label": "",
            "missing_value_tokens": [0, "0", "NA", "NaN", ""],
            **self.value_semantics,
        }
        self.source_table_columns = [str(column) for column in self.source_table_columns]
        self.provenance = {
            "input_path": self.input_path,
            "source_engine": self.source_engine,
            "software_id": self.software_id,
            **self.provenance,
        }

    @property
    def sample_columns(self) -> list[str]:
        return self.assay_candidates.columns.tolist()

    @property
    def feature_count(self) -> int:
        return int(self.assay_candidates.shape[0])

    def to_dict(self) -> dict[str, Any]:
        return {
            "software_id": self.software_id,
            "display_name": self.display_name,
            "source_engine": self.source_engine,
            "input_path": self.input_path,
            "feature_count": self.feature_count,
            "sample_count": int(self.assay_candidates.shape[1]),
            "expression_column_candidates": self.expression_column_candidates,
            "feature_metadata_columns": self.feature_metadata.columns.tolist(),
            "sample_columns": self.sample_columns,
            "source_table_columns": self.source_table_columns,
            "value_semantics": self.value_semantics,
            "provenance": self.provenance,
            "extraction_warnings": self.extraction_warnings,
            "knowledge_version": self.knowledge_version,
            "support_level": self.support_level,
        }


@dataclass
class AnalysisMatrixView:
    software_id: str
    display_name: str
    source_engine: str
    expression_matrix: pd.DataFrame
    feature_metadata: pd.DataFrame
    sample_metadata: pd.DataFrame
    selected_expression_columns: list[str]
    value_semantics: dict[str, Any] = field(default_factory=dict)
    recommended_preprocessing_profile: dict[str, Any] = field(default_factory=dict)
    derivation_report: dict[str, Any] = field(default_factory=dict)
    provenance: dict[str, Any] = field(default_factory=dict)
    knowledge_version: str = ""

    def __post_init__(self) -> None:
        matrix = self.expression_matrix.copy()
        matrix.index = matrix.index.astype(str)
        matrix.columns = [str(column) for column in matrix.columns]
        self.expression_matrix = matrix
        self.selected_expression_columns = [str(column) for column in self.selected_expression_columns]
        self.feature_metadata = _prepare_feature_metadata(matrix, self.feature_metadata)
        self.sample_metadata = _prepare_sample_metadata(matrix, self.sample_metadata)
        self.value_semantics = {
            "abundance_kind": "intensity",
            "scale": "linear",
            "is_logged": False,
            "is_normalized": False,
            "normalization_label": "",
            "missing_value_tokens": [0, "0", "NA", "NaN", ""],
            **self.value_semantics,
        }
        self.provenance = {
            "software_id": self.software_id,
            "source_engine": self.source_engine,
            **self.provenance,
        }

    @property
    def sample_columns(self) -> list[str]:
        return self.expression_matrix.columns.tolist()

    def to_canonical(self) -> CanonicalProteinMatrix:
        return CanonicalProteinMatrix(
            assay_matrix=self.expression_matrix.copy(),
            feature_metadata=self.feature_metadata.copy(),
            sample_metadata=self.sample_metadata.copy(),
            provenance=self.provenance.copy(),
            value_semantics=self.value_semantics.copy(),
            analysis_defaults={
                "exclude_flags": self.recommended_preprocessing_profile.get(
                    "recommended_filter_flags",
                    ["is_decoy", "is_contaminant", "is_reverse"],
                )
            },
            intensity_type=str(self.value_semantics.get("scale", "linear")),
            source_engine=self.source_engine,
            field_mappings=self.derivation_report.get("field_mappings", {}),
            support_tier="first-tier" if self.software_id == "diann" else "recognized",
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "software_id": self.software_id,
            "display_name": self.display_name,
            "source_engine": self.source_engine,
            "feature_count": int(self.expression_matrix.shape[0]),
            "sample_count": int(self.expression_matrix.shape[1]),
            "selected_expression_columns": self.selected_expression_columns,
            "sample_columns": self.sample_columns,
            "recommended_preprocessing_profile": self.recommended_preprocessing_profile,
            "derivation_report": self.derivation_report,
            "knowledge_version": self.knowledge_version,
            "value_semantics": self.value_semantics,
        }


@dataclass
class InitialQCReport:
    software_id: str
    source_engine: str
    input_summary: dict[str, Any]
    missingness_summary: dict[str, Any]
    distribution_summary: dict[str, Any]
    flagged_samples: list[str]
    figure_paths: dict[str, list[str]]
    table_paths: dict[str, str]
    warnings: list[str]
    knowledge_summary: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "software_id": self.software_id,
            "source_engine": self.source_engine,
            "input_summary": self.input_summary,
            "missingness_summary": self.missingness_summary,
            "distribution_summary": self.distribution_summary,
            "flagged_samples": self.flagged_samples,
            "figure_paths": self.figure_paths,
            "table_paths": self.table_paths,
            "warnings": self.warnings,
            "knowledge_summary": self.knowledge_summary,
        }


@dataclass
class StudyDesignProfile:
    study_design: str
    metadata_available: bool
    group_metadata_available: bool
    batch_metadata_available: bool
    sample_count: int
    replicate_summary: dict[str, int]
    rationale: list[str] = field(default_factory=list)
    software_hints: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "study_design": self.study_design,
            "metadata_available": self.metadata_available,
            "group_metadata_available": self.group_metadata_available,
            "batch_metadata_available": self.batch_metadata_available,
            "sample_count": self.sample_count,
            "replicate_summary": self.replicate_summary,
            "rationale": self.rationale,
            "software_hints": self.software_hints,
        }


@dataclass
class PreprocessingDecision:
    study_design: StudyDesignProfile
    input_semantics: dict[str, Any]
    safe_auto_steps: list[dict[str, Any]] = field(default_factory=list)
    recommended_steps: list[dict[str, Any]] = field(default_factory=list)
    blocked_steps: list[dict[str, Any]] = field(default_factory=list)
    wizard_questions: list[dict[str, Any]] = field(default_factory=list)
    default_plan: dict[str, Any] = field(default_factory=dict)
    rationale: list[str] = field(default_factory=list)
    scientific_rationale: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "study_design": self.study_design.to_dict(),
            "input_semantics": self.input_semantics,
            "safe_auto_steps": self.safe_auto_steps,
            "recommended_steps": self.recommended_steps,
            "blocked_steps": self.blocked_steps,
            "wizard_questions": self.wizard_questions,
            "default_plan": self.default_plan,
            "rationale": self.rationale,
            "scientific_rationale": self.scientific_rationale,
        }


@dataclass
class ResolvedPreprocessingPlan:
    filter_flags: list[str]
    min_valid_fraction: float
    detection_filter_mode: str
    normalization: str
    batch_detection: str
    run_preprocessing: bool = True
    log_transform_strategy: str = "auto"
    study_design: str = "exploratory_unlabeled"
    user_choices: dict[str, Any] = field(default_factory=dict)
    effective_steps: list[dict[str, Any]] = field(default_factory=list)
    skipped_steps_with_reason: list[dict[str, Any]] = field(default_factory=list)
    scientific_rationale: list[str] = field(default_factory=list)
    source: str = "knowledge_default"
    notes: list[str] = field(default_factory=list)
    knowledge_version: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "filter_flags": self.filter_flags,
            "min_valid_fraction": self.min_valid_fraction,
            "detection_filter_mode": self.detection_filter_mode,
            "normalization": self.normalization,
            "batch_detection": self.batch_detection,
            "run_preprocessing": self.run_preprocessing,
            "log_transform_strategy": self.log_transform_strategy,
            "study_design": self.study_design,
            "user_choices": self.user_choices,
            "effective_steps": self.effective_steps,
            "skipped_steps_with_reason": self.skipped_steps_with_reason,
            "scientific_rationale": self.scientific_rationale,
            "source": self.source,
            "notes": self.notes,
            "knowledge_version": self.knowledge_version,
        }


PreprocessingPlan = ResolvedPreprocessingPlan


@dataclass
class PreprocessingResult:
    working_matrix: pd.DataFrame
    preprocessed_matrix: pd.DataFrame
    analysis_matrix: pd.DataFrame
    preprocessing_summary: dict[str, Any]
    normalization_summary: dict[str, Any]
    batch_detection_summary: dict[str, Any]
    batch_stats: pd.DataFrame
    sample_mapping: dict[str, str]
    effective_steps: list[dict[str, Any]] = field(default_factory=list)
    skipped_steps: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class QCReport:
    """Legacy final report model kept for backward compatibility only."""

    input_engine: str
    input_summary: dict[str, Any]
    preprocessing_summary: dict[str, Any]
    normalization_summary: dict[str, Any]
    batch_detection_summary: dict[str, Any]
    identification_stats: dict[str, Any]
    dynamic_range: dict[str, Any]
    cumulative: dict[str, Any]
    overlap: dict[str, Any]
    llm_interpretation: str
    timestamp: str

    @property
    def qc_warnings(self) -> list[str]:
        warnings: list[str] = []
        if self.identification_stats.get("cv_between_samples", 0) > 0.20:
            warnings.append("Identification count CV is above 20%; check batch effects.")
        if self.identification_stats.get("outlier_samples"):
            warnings.append(
                "Low-coverage outliers detected: "
                + ", ".join(self.identification_stats["outlier_samples"])
            )
        warnings.extend(self.batch_detection_summary.get("warnings", []))
        return warnings

    @property
    def qc_errors(self) -> list[str]:
        if self.identification_stats.get("median_per_sample", 0) < 100:
            return ["Median identification count is too low for reliable downstream analysis."]
        return []

    @property
    def qc_passed(self) -> bool:
        return not self.qc_errors

    def to_dict(self) -> dict[str, Any]:
        return {
            "module": "M01",
            "timestamp": self.timestamp,
            "input_engine": self.input_engine,
            "input_summary": self.input_summary,
            "preprocessing_summary": self.preprocessing_summary,
            "normalization_summary": self.normalization_summary,
            "batch_detection_summary": self.batch_detection_summary,
            "identification_stats": self.identification_stats,
            "dynamic_range": self.dynamic_range,
            "cumulative": self.cumulative,
            "overlap": self.overlap,
            "qc_flags": {
                "passed": self.qc_passed,
                "warnings": self.qc_warnings,
                "errors": self.qc_errors,
            },
            "llm_interpretation": self.llm_interpretation,
        }

    def save(self, path: Path) -> None:
        with path.open("w", encoding="utf-8") as handle:
            json.dump(self.to_dict(), handle, ensure_ascii=False, indent=2)


@dataclass
class FinalAnalysisReport:
    """Current final report model for the recognition/knowledge-driven pipeline."""

    input_engine: str
    software_id: str
    knowledge_profile: dict[str, Any]
    initial_qc: dict[str, Any]
    study_design: dict[str, Any]
    input_semantics: dict[str, Any]
    preprocessing_decision: dict[str, Any]
    user_choices: dict[str, Any]
    effective_plan: dict[str, Any]
    preprocessing_plan: dict[str, Any]
    effective_steps: list[dict[str, Any]]
    skipped_steps: list[dict[str, Any]]
    scientific_rationale: list[str]
    input_summary: dict[str, Any]
    preprocessing_summary: dict[str, Any]
    normalization_summary: dict[str, Any]
    batch_detection_summary: dict[str, Any]
    identification_stats: dict[str, Any]
    dynamic_range: dict[str, Any]
    cumulative: dict[str, Any]
    overlap: dict[str, Any]
    llm_interpretation: str
    timestamp: str

    @property
    def qc_warnings(self) -> list[str]:
        warnings: list[str] = []
        if self.identification_stats.get("cv_between_samples", 0) > 0.20:
            warnings.append("Identification count CV is above 20%; check batch effects.")
        if self.identification_stats.get("outlier_samples"):
            warnings.append(
                "Low-coverage outliers detected: "
                + ", ".join(self.identification_stats["outlier_samples"])
            )
        warnings.extend(self.batch_detection_summary.get("warnings", []))
        warnings.extend(self.initial_qc.get("warnings", []))
        return warnings

    @property
    def qc_errors(self) -> list[str]:
        if self.identification_stats.get("median_per_sample", 0) < 100:
            return ["Median identification count is too low for reliable downstream analysis."]
        return []

    @property
    def qc_passed(self) -> bool:
        return not self.qc_errors

    def to_dict(self) -> dict[str, Any]:
        return {
            "module": "M01",
            "timestamp": self.timestamp,
            "input_engine": self.input_engine,
            "software_id": self.software_id,
            "knowledge_profile": self.knowledge_profile,
            "initial_qc": self.initial_qc,
            "study_design": self.study_design,
            "input_semantics": self.input_semantics,
            "preprocessing_decision": self.preprocessing_decision,
            "user_choices": self.user_choices,
            "effective_plan": self.effective_plan,
            "preprocessing_plan": self.preprocessing_plan,
            "effective_steps": self.effective_steps,
            "skipped_steps": self.skipped_steps,
            "scientific_rationale": self.scientific_rationale,
            "input_summary": self.input_summary,
            "preprocessing_summary": self.preprocessing_summary,
            "normalization_summary": self.normalization_summary,
            "batch_detection_summary": self.batch_detection_summary,
            "identification_stats": self.identification_stats,
            "dynamic_range": self.dynamic_range,
            "cumulative": self.cumulative,
            "overlap": self.overlap,
            "qc_flags": {
                "passed": self.qc_passed,
                "warnings": self.qc_warnings,
                "errors": self.qc_errors,
            },
            "llm_interpretation": self.llm_interpretation,
        }

    def save(self, path: Path) -> None:
        with path.open("w", encoding="utf-8") as handle:
            json.dump(self.to_dict(), handle, ensure_ascii=False, indent=2)
