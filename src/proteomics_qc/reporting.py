from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from .utils import write_json


def utc_timestamp() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def generate_qc_interpretation(report: Any) -> str:
    id_stats = report.identification_stats
    overlap = report.overlap
    warnings = report.qc_warnings
    lines = [
        f"Input engine: {report.input_engine}.",
        f"Median identifications per sample: {id_stats.get('median_per_sample', 0)}.",
        f"Dynamic range: {report.dynamic_range.get('dynamic_range_log2', 0):.2f} log2 units.",
        f"Core proteins across groups: {overlap.get('core_proteins', 0)} "
        f"({overlap.get('core_fraction', 0):.1%} of shared coverage).",
    ]
    if report.normalization_summary.get("applied") not in {"", "none"}:
        lines.append(f"Normalization applied: {report.normalization_summary.get('applied')}.")
    if warnings:
        lines.append("Warnings: " + " ".join(warnings))
    else:
        lines.append("QC passed without major warnings.")
    return " ".join(lines)


def save_tables(output_dir: Path, identification_stats: dict, overlap_stats: dict, batch_stats: pd.DataFrame) -> None:
    tables_dir = output_dir / "tables"
    tables_dir.mkdir(parents=True, exist_ok=True)
    id_frame = pd.DataFrame(
        {
            "sample_id": list(identification_stats["per_sample"].keys()),
            "identification_count": list(identification_stats["per_sample"].values()),
        }
    )
    id_frame.to_csv(tables_dir / "M01_identification_stats.csv", index=False)
    overlap_frame = pd.DataFrame(overlap_stats["pairwise_jaccard"].items(), columns=["comparison", "jaccard"])
    overlap_frame.to_csv(tables_dir / "M01_group_overlap_stats.csv", index=False)
    if not batch_stats.empty:
        batch_stats.to_csv(tables_dir / "M01_batch_qc_stats.csv", index=False)


def save_preprocessing_report(
    output_dir: Path,
    payload: dict,
    filename: str = "M01_preprocessing_report.json",
) -> None:
    reports_dir = output_dir / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    write_json(reports_dir / filename, payload)
