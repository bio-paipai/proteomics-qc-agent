from __future__ import annotations

import json
from pathlib import Path

from proteomics_qc.mcp.server import run_qc_pipeline


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    cases = root / "data" / "software" / "cases"
    meta = root / "data" / "software" / "meta" / "sample_info_demo.csv"
    payload = run_qc_pipeline(
        input_path=str(cases / "DIA-NN" / "report.pg_matrix_ProtE.tsv"),
        meta_path=str(meta),
        input_mode="diann",
        output_dir=str(root / "output" / "agent_demo"),
    )
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
