from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class OutputRule:
    input_mode: str
    source_engine: str
    support_tier: str = "first-tier"
    description: str = ""
    file_hints: list[str] = field(default_factory=list)
    disallowed_suffixes: list[str] = field(default_factory=list)
    identifier_candidates: list[str] = field(default_factory=list)
    gene_candidates: list[str] = field(default_factory=list)
    accession_candidates: list[str] = field(default_factory=list)
    gene_symbol_candidates: list[str] = field(default_factory=list)
    description_candidates: list[str] = field(default_factory=list)
    protein_group_candidates: list[str] = field(default_factory=list)
    contaminant_flag_candidates: list[str] = field(default_factory=list)
    decoy_flag_candidates: list[str] = field(default_factory=list)
    reverse_flag_candidates: list[str] = field(default_factory=list)
    peptide_count_candidates: list[str] = field(default_factory=list)
    unique_peptide_count_candidates: list[str] = field(default_factory=list)
    razor_peptide_count_candidates: list[str] = field(default_factory=list)
    psm_count_candidates: list[str] = field(default_factory=list)
    q_value_candidates: list[str] = field(default_factory=list)
    pep_candidates: list[str] = field(default_factory=list)
    confidence_candidates: list[str] = field(default_factory=list)
    preferred_prefixes: list[str] = field(default_factory=list)
    value_label_hints: list[str] = field(default_factory=list)
    abundance_kind: str = "intensity"
    value_scale: str = "linear"
    value_normalization_state: str = "unknown"
    explicit_sample_columns: list[str] = field(default_factory=list)
    exclude_columns: list[str] = field(default_factory=list)
    required_columns: list[str] = field(default_factory=list)
    required_any_columns: list[str] = field(default_factory=list)
    allow_numeric_fallback: bool = True
    preprocess_filters: list[str] = field(default_factory=list)
    archive_member_hints: list[str] = field(default_factory=list)
    header_contains_all: list[str] = field(default_factory=list)
    skip_rows: int | None = None
    sheet_name: str | int | None = None
    min_reason_count: int = 2
    notes: list[str] = field(default_factory=list)
    examples: list[dict[str, Any]] = field(default_factory=list)
    enabled: bool = True

    def to_document(self) -> dict[str, Any]:
        payload = asdict(self)
        return {"version": 1, "rules": [payload]}


@dataclass
class LoadedRule:
    rule: OutputRule
    source: str
    path: str = ""
