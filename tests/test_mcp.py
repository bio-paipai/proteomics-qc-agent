from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from proteomics_qc.adapters import parse_input
from proteomics_qc.mcp.server import (
    count_identifications,
    cumulative_identification_curve,
    dynamic_range_plot,
    run_qc_pipeline,
    venn_upset_plot,
)


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "assets"


class McpTests(unittest.TestCase):
    def test_run_qc_pipeline(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            payload = run_qc_pipeline(
                input_path=str(FIXTURES / "diann_report.pg_matrix.tsv"),
                meta_path=str(FIXTURES / "sample_info.csv"),
                input_mode="diann",
                output_dir=tmpdir,
            )
            self.assertIn("qc_flags", payload)
            self.assertTrue((Path(tmpdir) / "reports" / "analysis_report.json").exists())

    def test_subtools_return_expected_shapes(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            canonical = parse_input(FIXTURES / "diann_report.pg_matrix.tsv", input_mode="diann")
            canonical.save_package(tmpdir)
            kwargs = {
                "input_path": tmpdir,
                "meta_path": str(FIXTURES / "sample_info.csv"),
                "input_mode": "canonical",
                "output_dir": str(Path(tmpdir) / "output"),
            }
            self.assertIn("median_per_sample", count_identifications(**kwargs))
            self.assertIn("dynamic_range_log2", dynamic_range_plot(**kwargs))
            self.assertIn("final_cumulative", cumulative_identification_curve(**kwargs))
            self.assertIn("core_proteins", venn_upset_plot(**kwargs))


if __name__ == "__main__":
    unittest.main()
