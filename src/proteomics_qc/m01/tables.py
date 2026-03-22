from __future__ import annotations

from pathlib import Path

import pandas as pd


def save_m01_tables(output_dir: Path, identification_stats: dict, overlap_stats: dict, batch_stats: pd.DataFrame) -> None:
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
