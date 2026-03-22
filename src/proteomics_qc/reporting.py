from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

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

def save_preprocessing_report(
    output_dir: Path,
    payload: dict,
    filename: str = "M01_preprocessing_report.json",
) -> None:
    reports_dir = output_dir / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    write_json(reports_dir / filename, payload)
