from __future__ import annotations

from pathlib import Path


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    cases = root / "data" / "software" / "cases"
    meta = root / "data" / "software" / "meta" / "sample_info_demo.csv"
    print("Example MCP input:")
    print(
        {
            "tool": "run_qc_pipeline",
            "input_path": str(cases / "DIA-NN" / "report.pg_matrix_ProtE.tsv"),
            "meta_path": str(meta),
            "input_mode": "diann",
            "output_dir": str(root / "output" / "mcp_example"),
        }
    )


if __name__ == "__main__":
    main()
