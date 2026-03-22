from __future__ import annotations

from pathlib import Path

import pandas as pd

from ..recognition import classify_input
from ..utils import guess_sample_columns, read_table
from .models import WorkspaceManifest


REPORT_FILENAMES = {
    "analysis_report.json",
    "preprocessing_report.json",
    "M01_qc_report.json",
    "M00_initial_qc.json",
}

TABLE_SUFFIXES = {".csv", ".tsv", ".txt", ".xlsx", ".xls"}
SKIP_DIR_NAMES = {"__pycache__", ".git", ".pqc_session"}


def build_workspace_manifest(workspace_path: str | Path, meta_path: str | Path = "") -> WorkspaceManifest:
    root = Path(workspace_path).expanduser().resolve()
    warnings: list[str] = []
    input_candidates: list[dict[str, object]] = []
    metadata_candidates: list[str] = []
    existing_reports: list[str] = []

    if not root.exists():
        return WorkspaceManifest(
            workspace_path=str(root),
            warnings=[f"Workspace does not exist: {root}"],
            clarification_needed=True,
        )

    if root.is_file():
        input_candidates = [_score_input_candidate(root)]
        return WorkspaceManifest(
            workspace_path=str(root.parent),
            input_candidates=input_candidates,
            metadata_candidates=[],
            existing_reports=[],
            recommended_input_path=str(root),
            recommended_meta_path=str(meta_path) if meta_path else "",
            warnings=[],
        )

    for path in _iter_workspace_files(root):
        if path.name in REPORT_FILENAMES:
            existing_reports.append(str(path))
            continue
        if _is_metadata_candidate(path):
            metadata_candidates.append(str(path))
            continue
        if _looks_like_input_candidate(path):
            input_candidates.append(_score_input_candidate(path))

    input_candidates.sort(
        key=lambda item: (
            int(item["decision_rank"]),
            int(item["parser_rank"]),
            int(item["filename_rank"]),
            int(item["header_rank"]),
            float(item["confidence"]),
        ),
        reverse=True,
    )

    recommended_input_path = ""
    clarification_needed = False
    tied: list[str] = []
    if input_candidates:
        recommended_input_path = str(input_candidates[0]["path"])
        if len(input_candidates) > 1:
            top_key = _ranking_key(input_candidates[0])
            tied = [str(item["path"]) for item in input_candidates if _ranking_key(item) == top_key]
            if len(tied) > 1:
                clarification_needed = True
                recommended_input_path = ""
                warnings.append("Found multiple equally strong input candidates; user confirmation is required.")
    else:
        warnings.append("No proteomics result table was found in the workspace.")
        clarification_needed = True

    recommended_meta_path = str(meta_path) if meta_path else ""
    if not recommended_meta_path and len(metadata_candidates) == 1:
        recommended_meta_path = metadata_candidates[0]
    elif not recommended_meta_path and len(metadata_candidates) > 1:
        warnings.append("Found multiple metadata CSV files; user confirmation may be required.")

    return WorkspaceManifest(
        workspace_path=str(root),
        input_candidates=input_candidates,
        metadata_candidates=metadata_candidates,
        existing_reports=sorted(existing_reports),
        recommended_input_path=recommended_input_path,
        recommended_meta_path=recommended_meta_path,
        warnings=warnings,
        clarification_needed=clarification_needed,
        tied_input_candidates=tied,
    )


def _iter_workspace_files(root: Path) -> list[Path]:
    paths: list[Path] = []
    for path in root.rglob("*"):
        if any(part in SKIP_DIR_NAMES for part in path.parts):
            continue
        if path.is_file():
            paths.append(path)
    return paths


def _looks_like_input_candidate(path: Path) -> bool:
    if path.name == "canonical_manifest.json":
        return True
    return path.suffix.lower() in TABLE_SUFFIXES


def _is_metadata_candidate(path: Path) -> bool:
    if path.suffix.lower() != ".csv":
        return False
    try:
        frame = pd.read_csv(path, nrows=5)
    except Exception:
        return False
    columns = {str(column).strip().lower() for column in frame.columns}
    return {"sample_id", "group"}.issubset(columns)


def _score_input_candidate(path: Path) -> dict[str, object]:
    try:
        classification = classify_input(path).to_dict()
    except Exception:
        classification = {
            "predicted_software": "other",
            "recommended_input_mode": "",
            "decision": "unmatched",
            "parser_supported": False,
            "confidence": 0.0,
            "reasons": ["classification failed during workspace scan"],
            "sample_column_candidates": [],
        }
    filename_rank = _filename_rank(path)
    header_rank = _header_rank(path, classification.get("sample_column_candidates", []))
    decision_rank = {"matched": 3, "uncertain": 2, "unmatched": 0}.get(
        str(classification.get("decision", "unmatched")),
        0,
    )
    parser_rank = 2 if classification.get("parser_supported", False) else 0
    return {
        "path": str(path),
        "predicted_software": classification.get("predicted_software", "other"),
        "recommended_input_mode": classification.get("recommended_input_mode", ""),
        "decision": classification.get("decision", "unmatched"),
        "parser_supported": classification.get("parser_supported", False),
        "confidence": classification.get("confidence", 0.0),
        "reasons": classification.get("reasons", []),
        "sample_column_candidates": classification.get("sample_column_candidates", []),
        "decision_rank": decision_rank,
        "parser_rank": parser_rank,
        "filename_rank": filename_rank,
        "header_rank": header_rank,
    }


def _filename_rank(path: Path) -> int:
    lowered = path.name.lower()
    score = 0
    for token in ("report", "matrix", "protein", "pg", "diann", "spectronaut", "maxquant"):
        if token in lowered:
            score += 1
    return score


def _header_rank(path: Path, sample_column_candidates: list[str]) -> int:
    if sample_column_candidates:
        return min(3, len(sample_column_candidates))
    try:
        frame = read_table(path).head(10)
    except Exception:
        return 0
    guessed = guess_sample_columns(frame)
    return min(3, len(guessed))


def _ranking_key(candidate: dict[str, object]) -> tuple[int, int, int, int]:
    return (
        int(candidate["decision_rank"]),
        int(candidate["parser_rank"]),
        int(candidate["filename_rank"]),
        int(candidate["header_rank"]),
    )
