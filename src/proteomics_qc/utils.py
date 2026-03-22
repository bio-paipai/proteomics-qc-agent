from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd


KNOWN_METADATA_COLUMNS = {
    "feature_id",
    "source_identifier",
    "primary_accession",
    "protein",
    "protein.group",
    "protein.group.id",
    "protein ids",
    "protein id",
    "protein_ids",
    "accession",
    "description",
    "gene",
    "genes",
    "gene names",
    "gene symbol",
    "gene_name",
    "gene_symbol",
    "proteinname",
    "protein group",
    "protein_group",
    "majority protein ids",
    "reverse",
    "potential contaminant",
    "contaminant",
    "is_contaminant",
    "decoy",
    "is_decoy",
    "is_reverse",
    "q.value",
    "q-value",
    "q_value",
    "pep",
    "score",
    "confidence",
    "confidence_score",
    "peptides",
    "peptide_count",
    "unique peptides",
    "unique_peptide_count",
    "razor + unique peptides",
    "razor_peptide_count",
    "psms",
    "psm_count",
    "source_row_index",
}

PLACEHOLDER_METADATA_ATTR = "proteomics_qc_placeholder_metadata"


def infer_separator(path: Path) -> str:
    if path.suffix.lower() in {".tsv", ".txt"}:
        return "\t"
    return ","


def read_table(path: str | Path) -> pd.DataFrame:
    file_path = Path(path)
    suffix = file_path.suffix.lower()
    if suffix in {".csv", ".tsv", ".txt"}:
        return pd.read_csv(file_path, sep=infer_separator(file_path), low_memory=False)
    if suffix in {".xlsx", ".xls"}:
        try:
            return pd.read_excel(file_path)
        except ImportError as exc:
            raise RuntimeError(
                "Excel input requires an engine such as openpyxl. Export the file to TSV/CSV "
                "or install the optional Excel dependency."
            ) from exc
    return pd.read_csv(file_path, sep=None, engine="python", low_memory=False)


def normalize_sample_name(value: object) -> str:
    text = str(value).strip().lower()
    text = re.sub(r"^(lfq intensity|intensity|abundance|abundances|normalized abundance|area)\s*[:_]?\s*", "", text)
    text = re.sub(r"[^a-z0-9]+", "_", text)
    return text.strip("_")


def sanitize_sample_label(value: object, extra_prefixes: Iterable[str] | None = None) -> str:
    text = str(value).strip()
    prefixes = [
        "LFQ intensity ",
        "Intensity ",
        "Abundance: ",
        "Abundances (Normalized): ",
        "Abundances: ",
        "Normalized Abundance: ",
        "Area ",
        "Quantity ",
    ]
    for prefix in extra_prefixes or []:
        cleaned = str(prefix).strip()
        if cleaned:
            prefixes.append(f"{cleaned} ")
            prefixes.append(f"{cleaned}: ")
    for prefix in prefixes:
        if text.startswith(prefix):
            return text[len(prefix) :].strip()
    return text


def coerce_numeric_frame(df: pd.DataFrame) -> pd.DataFrame:
    numeric = df.copy()
    for column in numeric.columns:
        numeric[column] = pd.to_numeric(numeric[column], errors="coerce")
    return numeric


def is_numeric_like(series: pd.Series) -> bool:
    converted = pd.to_numeric(series, errors="coerce")
    return converted.notna().sum() > 0


def pick_first(columns: Iterable[str], candidates: Iterable[str]) -> str | None:
    lookup = {str(column).lower(): column for column in columns}
    for candidate in candidates:
        if not candidate:
            continue
        lowered = str(candidate).lower()
        if lowered in lookup:
            return str(lookup[lowered])
    return None


def guess_sample_columns(
    df: pd.DataFrame,
    preferred_prefixes: list[str] | None = None,
    exclude_columns: Iterable[str] | None = None,
) -> list[str]:
    exclude = {str(column).lower() for column in (exclude_columns or [])}
    prefixes = [prefix.lower() for prefix in (preferred_prefixes or [])]
    columns = [str(column) for column in df.columns]
    matched: list[str] = []
    for column in columns:
        lowered = column.lower()
        if lowered in exclude or lowered in KNOWN_METADATA_COLUMNS:
            continue
        if prefixes and any(lowered.startswith(prefix) for prefix in prefixes):
            matched.append(column)
    if matched:
        return matched
    numeric_candidates: list[str] = []
    for column in columns:
        lowered = column.lower()
        if lowered in exclude or lowered in KNOWN_METADATA_COLUMNS:
            continue
        if is_numeric_like(df[column]):
            numeric_candidates.append(column)
    return numeric_candidates


def ensure_unique(values: Iterable[str], context: str) -> None:
    seen: set[str] = set()
    duplicates: set[str] = set()
    for value in values:
        if value in seen:
            duplicates.add(value)
        seen.add(value)
    if duplicates:
        raise ValueError(f"Duplicate {context}: {sorted(duplicates)}")


def mark_placeholder_metadata(meta: pd.DataFrame, is_placeholder: bool) -> pd.DataFrame:
    meta.attrs[PLACEHOLDER_METADATA_ATTR] = is_placeholder
    return meta


def metadata_is_placeholder(meta: pd.DataFrame | None) -> bool:
    if meta is None:
        return False
    return bool(meta.attrs.get(PLACEHOLDER_METADATA_ATTR, False))


def metadata_has_values(meta: pd.DataFrame | None, column: str) -> bool:
    if meta is None or meta.empty or column not in meta.columns:
        return False
    values = meta[column].fillna("").astype(str).str.strip()
    return bool(values.ne("").any())


def write_json(path: Path, payload: dict) -> None:
    with path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)


def json_safe_dict(payload: dict) -> dict:
    safe: dict = {}
    for key, value in payload.items():
        if isinstance(value, (np.integer, np.int64)):
            safe[key] = int(value)
        elif isinstance(value, (np.floating, np.float64)):
            safe[key] = float(value)
        elif isinstance(value, pd.Series):
            safe[key] = value.to_dict()
        elif isinstance(value, list):
            safe[key] = [
                json_safe_dict(item) if isinstance(item, dict) else item
                for item in value
            ]
        elif isinstance(value, dict):
            safe[key] = json_safe_dict(value)
        else:
            safe[key] = value
    return safe
