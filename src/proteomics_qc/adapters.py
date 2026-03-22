from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from zipfile import BadZipFile

import pandas as pd

from .rules import LoadedRule, find_rule_by_mode, load_rule_registry, read_table_with_rule
from .schemas import CANONICAL_MANIFEST_FILE, CanonicalProteinMatrix, InspectionResult
from .utils import coerce_numeric_frame, ensure_unique, guess_sample_columns, pick_first, sanitize_sample_label


INSPECTION_EXCEPTIONS = (
    ValueError,
    OSError,
    UnicodeDecodeError,
    ImportError,
    BadZipFile,
    pd.errors.ParserError,
)


@dataclass
class MatchEvidence:
    reasons: list[str]

    def confidence(self) -> float:
        return min(0.99, 0.60 + 0.10 * len(self.reasons))


def _is_canonical_package(path: Path) -> bool:
    return path.name == CANONICAL_MANIFEST_FILE or (path.is_dir() and (path / CANONICAL_MANIFEST_FILE).exists())


def _flag_series(frame: pd.DataFrame, candidates: list[str]) -> pd.Series:
    column = pick_first(frame.columns, candidates)
    if column is None:
        return pd.Series(False, index=frame.index)
    lowered = frame[column].fillna("").astype(str).str.strip().str.lower()
    return lowered.isin({"true", "1", "yes", "y", "+", "contaminant", "decoy", "reverse"})


def _numeric_series(frame: pd.DataFrame, candidates: list[str]) -> pd.Series:
    column = pick_first(frame.columns, candidates)
    if column is None:
        return pd.Series(pd.NA, index=frame.index)
    return pd.to_numeric(frame[column], errors="coerce")


def _text_series(frame: pd.DataFrame, candidates: list[str], default: str = "") -> pd.Series:
    column = pick_first(frame.columns, candidates)
    if column is None:
        return pd.Series(default, index=frame.index, dtype=object)
    return frame[column].fillna(default).astype(str)


def _deduplicate_feature_ids(source_ids: pd.Series) -> pd.Series:
    feature_ids = source_ids.fillna("unassigned").astype(str).copy()
    duplicated = feature_ids.duplicated(keep=False)
    if duplicated.any():
        counts = feature_ids.groupby(feature_ids).cumcount()
        feature_ids = feature_ids + counts.astype(str).radd("__dup")
    return feature_ids


class BaseSearchResultAdapter(ABC):
    input_mode = "base"
    source_engine = "base"
    support_tier = "first-tier"

    @abstractmethod
    def inspect(self, path: str | Path) -> InspectionResult:
        raise NotImplementedError

    @abstractmethod
    def parse(self, input_path: str | Path) -> CanonicalProteinMatrix:
        raise NotImplementedError


class CanonicalPackageAdapter(BaseSearchResultAdapter):
    input_mode = "canonical"
    source_engine = "canonical"
    support_tier = "internal"

    def inspect(self, path: str | Path) -> InspectionResult:
        file_path = Path(path)
        if not _is_canonical_package(file_path):
            raise ValueError("Canonical input must be a package directory or canonical_manifest.json path.")
        canonical = CanonicalProteinMatrix.load_package(file_path)
        manifest = file_path / CANONICAL_MANIFEST_FILE if file_path.is_dir() else file_path
        return InspectionResult(
            input_mode="canonical",
            source_engine=canonical.source_engine,
            support_tier=canonical.support_tier,
            confidence=0.99,
            reasons=["canonical package manifest detected"],
            sample_columns=canonical.sample_columns,
            field_mappings=canonical.field_mappings,
            rule_source="package",
            rule_path=str(manifest),
            read_options={"canonical_package_version": 2},
            semantic_warnings=self._semantic_warnings(canonical),
        )

    def parse(self, input_path: str | Path) -> CanonicalProteinMatrix:
        file_path = Path(input_path)
        if not _is_canonical_package(file_path):
            raise ValueError("Canonical input must be a package directory or canonical_manifest.json path.")
        return CanonicalProteinMatrix.load_package(file_path)

    @staticmethod
    def _semantic_warnings(canonical: CanonicalProteinMatrix) -> list[str]:
        warnings: list[str] = []
        if canonical.value_semantics.get("is_normalized"):
            warnings.append("value already normalized")
        if canonical.value_semantics.get("is_logged"):
            warnings.append(f"value scale is {canonical.value_semantics.get('scale')}")
        if not canonical.feature_metadata["gene_symbol"].fillna("").astype(str).str.strip().any():
            warnings.append("gene symbol unavailable")
        excluded = canonical.analysis_exclusion_summary()
        if any(excluded.get(flag, 0) > 0 for flag in ("is_decoy", "is_contaminant", "is_reverse")):
            warnings.append("metadata preserved but excluded from analysis by default flags")
        return warnings


class RuleBasedSearchResultAdapter(BaseSearchResultAdapter):
    def __init__(self, loaded_rule: LoadedRule) -> None:
        self.loaded_rule = loaded_rule
        self.rule = loaded_rule.rule
        self.input_mode = self.rule.input_mode
        self.source_engine = self.rule.source_engine
        self.support_tier = self.rule.support_tier

    def _load(self, path: str | Path, nrows: int | None = None) -> tuple[pd.DataFrame, dict[str, object]]:
        return read_table_with_rule(path, rule=self.rule, nrows=nrows)

    def _gene_candidates(self) -> list[str]:
        return list(self.rule.gene_symbol_candidates or self.rule.gene_candidates)

    def _value_hints(self) -> list[str]:
        return list(dict.fromkeys([*self.rule.preferred_prefixes, *self.rule.value_label_hints]))

    def _sample_exclusions(self) -> list[str]:
        return [
            candidate
            for candidate in [
                *self.rule.exclude_columns,
                *self.rule.identifier_candidates,
                *self.rule.accession_candidates,
                *self._gene_candidates(),
                *self.rule.description_candidates,
                *self.rule.protein_group_candidates,
                *self.rule.contaminant_flag_candidates,
                *self.rule.decoy_flag_candidates,
                *self.rule.reverse_flag_candidates,
                *self.rule.peptide_count_candidates,
                *self.rule.unique_peptide_count_candidates,
                *self.rule.razor_peptide_count_candidates,
                *self.rule.psm_count_candidates,
                *self.rule.q_value_candidates,
                *self.rule.pep_candidates,
                *self.rule.confidence_candidates,
            ]
            if candidate
        ]

    def _resolve_sample_columns(self, frame: pd.DataFrame) -> list[str]:
        if self.rule.explicit_sample_columns:
            missing = [column for column in self.rule.explicit_sample_columns if column not in frame.columns]
            if missing:
                raise ValueError(
                    f"Rule {self.input_mode} expects sample columns that are missing: {missing}"
                )
            return list(self.rule.explicit_sample_columns)
        hints = self._value_hints()
        exclude = {column.lower() for column in self._sample_exclusions()}
        if hints:
            hinted = [
                str(column)
                for column in frame.columns
                if str(column).lower() not in exclude
                and any(str(column).lower().startswith(hint.lower()) for hint in hints)
            ]
            if hinted:
                return hinted
            if not self.rule.allow_numeric_fallback:
                return []
        if not self.rule.allow_numeric_fallback and not hints:
            return []
        return guess_sample_columns(frame, preferred_prefixes=hints, exclude_columns=self._sample_exclusions())

    def _match_evidence(self, path: Path, frame: pd.DataFrame) -> MatchEvidence:
        if path.suffix.lower() in {suffix.lower() for suffix in self.rule.disallowed_suffixes}:
            raise ValueError(f"suffix {path.suffix.lower()} is explicitly unsupported for {self.input_mode}")
        reasons: list[str] = []
        if any(hint in path.name.lower() for hint in self.rule.file_hints):
            reasons.append(f"filename looks like {self.source_engine} export")
        if self.rule.required_columns and all(column in frame.columns for column in self.rule.required_columns):
            reasons.append("found all required columns")
        if self.rule.required_any_columns and any(
            column in frame.columns for column in self.rule.required_any_columns
        ):
            reasons.append("found at least one optional required column")
        if any(column in frame.columns for column in self.rule.identifier_candidates):
            reasons.append("found identifier candidate column")
        if self._resolve_sample_columns(frame):
            reasons.append("found sample-like numeric columns")
        return MatchEvidence(reasons=reasons)

    def _value_semantics(self, path: Path, sample_columns: list[str]) -> dict[str, object]:
        lowered = [column.lower() for column in sample_columns]
        scale = self.rule.value_scale
        if any("log2" in column for column in lowered):
            scale = "log2"
        elif any("log10" in column for column in lowered):
            scale = "log10"
        normalized = self.rule.value_normalization_state == "normalized" or any(
            "normalized" in column for column in lowered
        )
        normalization_label = ""
        if any("normalized" in column for column in lowered):
            normalization_label = "vendor-reported"
        elif self.rule.value_normalization_state == "normalized":
            normalization_label = "rule-declared"
        return {
            "abundance_kind": self.rule.abundance_kind,
            "scale": scale,
            "is_logged": scale in {"log2", "log10"},
            "is_normalized": normalized,
            "normalization_label": normalization_label,
            "missing_value_tokens": [0, "0", "NA", "NaN", ""],
        }

    def _field_mappings(
        self,
        frame: pd.DataFrame,
        sample_columns: list[str],
    ) -> dict[str, str]:
        return {
            "identifier": pick_first(frame.columns, self.rule.identifier_candidates) or "",
            "accession": pick_first(frame.columns, self.rule.accession_candidates) or "",
            "gene_name": pick_first(frame.columns, self._gene_candidates()) or "",
            "gene_symbol": pick_first(frame.columns, self._gene_candidates()) or "",
            "description": pick_first(frame.columns, self.rule.description_candidates) or "",
            "protein_group": pick_first(frame.columns, self.rule.protein_group_candidates) or "",
            "sample_columns": ", ".join(sample_columns),
        }

    def _feature_metadata(
        self,
        frame: pd.DataFrame,
        feature_ids: pd.Series,
        source_identifier: pd.Series,
    ) -> pd.DataFrame:
        metadata = pd.DataFrame(index=feature_ids.astype(str))
        metadata["feature_id"] = feature_ids.astype(str).values
        metadata["source_identifier"] = source_identifier.fillna("").astype(str).values
        metadata["primary_accession"] = _text_series(frame, self.rule.accession_candidates).values
        metadata["gene_symbol"] = _text_series(frame, self._gene_candidates()).values
        metadata["description"] = _text_series(frame, self.rule.description_candidates).values
        metadata["protein_group"] = _text_series(
            frame,
            self.rule.protein_group_candidates,
            default=source_identifier.fillna("").astype(str).iloc[0] if not frame.empty else "",
        ).values
        if not metadata["protein_group"].astype(str).str.strip().any():
            metadata["protein_group"] = source_identifier.fillna("").astype(str).values
        if not metadata["primary_accession"].astype(str).str.strip().any():
            metadata["primary_accession"] = source_identifier.fillna("").astype(str).values
        metadata["is_contaminant"] = _flag_series(frame, self.rule.contaminant_flag_candidates).values
        metadata["is_decoy"] = _flag_series(frame, self.rule.decoy_flag_candidates).values
        metadata["is_reverse"] = _flag_series(frame, self.rule.reverse_flag_candidates).values
        metadata["peptide_count"] = _numeric_series(frame, self.rule.peptide_count_candidates).values
        metadata["unique_peptide_count"] = _numeric_series(
            frame, self.rule.unique_peptide_count_candidates
        ).values
        metadata["razor_peptide_count"] = _numeric_series(
            frame, self.rule.razor_peptide_count_candidates
        ).values
        metadata["psm_count"] = _numeric_series(frame, self.rule.psm_count_candidates).values
        metadata["q_value"] = _numeric_series(frame, self.rule.q_value_candidates).values
        metadata["pep"] = _numeric_series(frame, self.rule.pep_candidates).values
        metadata["confidence_score"] = _numeric_series(frame, self.rule.confidence_candidates).values
        metadata["source_row_index"] = pd.Series(range(1, len(frame) + 1), index=feature_ids.astype(str)).values
        return metadata

    def _sample_metadata(self, source_columns: list[str], sample_ids: list[str]) -> pd.DataFrame:
        metadata = pd.DataFrame(
            {
                "sample_id": sample_ids,
                "source_sample_column": source_columns,
                "group": "",
                "batch": "",
            }
        )
        metadata.index = metadata["sample_id"].astype(str)
        return metadata

    def _provenance(
        self,
        path: Path,
        read_meta: dict[str, object],
        source_columns: list[str],
        sample_ids: list[str],
    ) -> dict[str, object]:
        return {
            "input_path": str(path.resolve()) if path.exists() else str(path),
            "input_mode": self.input_mode,
            "source_engine": self.source_engine,
            "rule_source": self.loaded_rule.source,
            "rule_path": self.loaded_rule.path,
            "read_options": {key: value for key, value in read_meta.items() if value not in {"", None}},
            "archive_member": str(read_meta.get("archive_member", "")),
            "sheet_name": read_meta.get("sheet_name"),
            "sample_column_mapping": dict(zip(sample_ids, source_columns)),
            "row_filter_suggestions": list(self.rule.preprocess_filters),
        }

    def _semantic_warnings(self, canonical: CanonicalProteinMatrix) -> list[str]:
        warnings: list[str] = []
        if canonical.value_semantics.get("is_normalized"):
            warnings.append("value already normalized")
        if canonical.value_semantics.get("is_logged"):
            warnings.append(f"value scale is {canonical.value_semantics.get('scale')}")
        if not canonical.feature_metadata["gene_symbol"].fillna("").astype(str).str.strip().any():
            warnings.append("gene symbol unavailable")
        excluded = canonical.analysis_exclusion_summary()
        if any(excluded.get(flag, 0) > 0 for flag in ("is_decoy", "is_contaminant", "is_reverse")):
            warnings.append("metadata preserved but excluded from analysis by default flags")
        return warnings

    def _build_canonical(
        self,
        path: Path,
        frame: pd.DataFrame,
        read_meta: dict[str, object],
    ) -> CanonicalProteinMatrix:
        identifier_column = pick_first(frame.columns, self.rule.identifier_candidates)
        if identifier_column is None:
            raise ValueError(
                f"Unable to find identifier column for {self.source_engine}. Tried: {self.rule.identifier_candidates}"
            )
        source_ids = frame[identifier_column].fillna("unassigned").astype(str)
        feature_ids = _deduplicate_feature_ids(source_ids)
        source_columns = self._resolve_sample_columns(frame)
        if not source_columns:
            raise ValueError(f"No sample intensity columns detected for {self.source_engine}.")
        sample_ids = [sanitize_sample_label(column, extra_prefixes=self._value_hints()) for column in source_columns]
        ensure_unique(sample_ids, "sample columns after sanitization")
        assay = coerce_numeric_frame(frame[source_columns].copy())
        assay.columns = sample_ids
        assay.index = feature_ids.astype(str)
        value_semantics = self._value_semantics(path, source_columns)
        return CanonicalProteinMatrix(
            assay_matrix=assay,
            feature_metadata=self._feature_metadata(frame, feature_ids, source_ids),
            sample_metadata=self._sample_metadata(source_columns, sample_ids),
            provenance=self._provenance(path, read_meta, source_columns, sample_ids),
            value_semantics=value_semantics,
            analysis_defaults={"exclude_flags": ["is_decoy", "is_contaminant", "is_reverse"]},
            intensity_type=str(value_semantics.get("scale", "linear")),
            source_engine=self.source_engine,
            support_tier=self.support_tier,
            field_mappings=self._field_mappings(frame, source_columns),
        )

    def inspect(self, path: str | Path) -> InspectionResult:
        file_path = Path(path)
        frame, read_meta = self._load(file_path, nrows=50)
        evidence = self._match_evidence(file_path, frame)
        if len(evidence.reasons) < max(1, int(self.rule.min_reason_count or 2)):
            raise ValueError(f"{self.source_engine} rule does not match input: {file_path}")
        canonical = self._build_canonical(file_path, frame, read_meta)
        return InspectionResult(
            input_mode=self.input_mode,
            source_engine=self.source_engine,
            support_tier=self.support_tier,
            confidence=evidence.confidence(),
            reasons=evidence.reasons + ([self.rule.description] if self.rule.description else []),
            sample_columns=canonical.sample_columns,
            field_mappings=canonical.field_mappings,
            rule_source=self.loaded_rule.source,
            rule_path=self.loaded_rule.path,
            read_options={key: value for key, value in read_meta.items() if value not in {"", None}},
            semantic_warnings=self._semantic_warnings(canonical),
        )

    def parse(self, input_path: str | Path) -> CanonicalProteinMatrix:
        file_path = Path(input_path)
        frame, read_meta = self._load(file_path, nrows=None)
        return self._build_canonical(file_path, frame, read_meta)


def build_adapters(
    extra_rule_dirs: list[str | Path] | None = None,
    base_dir: str | Path | None = None,
) -> list[BaseSearchResultAdapter]:
    registry = load_rule_registry(extra_rule_dirs=extra_rule_dirs, base_dir=base_dir)
    return [RuleBasedSearchResultAdapter(loaded_rule) for loaded_rule in registry.values()]


def get_adapter_for_mode(
    input_mode: str,
    extra_rule_dirs: list[str | Path] | None = None,
    base_dir: str | Path | None = None,
) -> BaseSearchResultAdapter:
    if input_mode == "canonical":
        return CanonicalPackageAdapter()
    return RuleBasedSearchResultAdapter(
        find_rule_by_mode(input_mode, extra_rule_dirs=extra_rule_dirs, base_dir=base_dir)
    )


def inspect_input(
    input_path: str | Path,
    input_mode: str = "auto",
    rule_dirs: list[str | Path] | None = None,
    base_dir: str | Path | None = None,
) -> InspectionResult:
    file_path = Path(input_path)
    if input_mode != "auto":
        return get_adapter_for_mode(input_mode, extra_rule_dirs=rule_dirs, base_dir=base_dir).inspect(file_path)
    if _is_canonical_package(file_path):
        return CanonicalPackageAdapter().inspect(file_path)
    matches: list[InspectionResult] = []
    for adapter in build_adapters(extra_rule_dirs=rule_dirs, base_dir=base_dir):
        try:
            matches.append(adapter.inspect(file_path))
        except INSPECTION_EXCEPTIONS:
            continue
    if not matches:
        raise ValueError(
            "Unable to recognize input file. Add a user rule under ./data/software/rules/user, "
            "or use `pqc inspect-input --interactive` to draft one."
        )
    matches.sort(key=lambda item: item.confidence, reverse=True)
    return matches[0]


def parse_input(
    input_path: str | Path,
    input_mode: str = "auto",
    rule_dirs: list[str | Path] | None = None,
    base_dir: str | Path | None = None,
) -> CanonicalProteinMatrix:
    file_path = Path(input_path)
    if input_mode == "auto":
        if _is_canonical_package(file_path):
            return CanonicalPackageAdapter().parse(file_path)
        inspection = inspect_input(file_path, input_mode="auto", rule_dirs=rule_dirs, base_dir=base_dir)
        return get_adapter_for_mode(
            inspection.input_mode,
            extra_rule_dirs=rule_dirs,
            base_dir=base_dir,
        ).parse(file_path)
    return get_adapter_for_mode(input_mode, extra_rule_dirs=rule_dirs, base_dir=base_dir).parse(file_path)
