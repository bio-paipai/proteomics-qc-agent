from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from proteomics_qc.adapters import parse_input
from proteomics_qc.config import M01Config
from proteomics_qc.core import QualitativeAnalysis


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "assets"


class PreprocessingTests(unittest.TestCase):
    def test_missing_tokens_are_converted_to_nan(self) -> None:
        analysis = QualitativeAnalysis.from_raw(
            FIXTURES / "diann_report.pg_matrix.tsv",
            FIXTURES / "sample_info.csv",
            config=M01Config(output_dir=str(ROOT / "tmp" / "missing")),
        )
        self.assertTrue(analysis.working_matrix.isna().any().any())

    def test_global_filtering_keeps_expected_rows(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            canonical = parse_input(FIXTURES / "diann_report.pg_matrix.tsv", input_mode="diann")
            canonical.save_package(tmpdir)
            analysis = QualitativeAnalysis.from_canonical(
                tmpdir,
                FIXTURES / "sample_info.csv",
                config=M01Config(
                    output_dir=str(ROOT / "tmp" / "filter"),
                    detection_filter_mode="global",
                    min_valid_fraction=0.75,
                ),
            )
            self.assertLessEqual(analysis.matrix_filtered.shape[0], analysis.working_matrix.shape[0])

    def test_quantile_normalization_is_supported(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            canonical = parse_input(FIXTURES / "diann_report.pg_matrix.tsv", input_mode="diann")
            canonical.save_package(tmpdir)
            analysis = QualitativeAnalysis.from_canonical(
                tmpdir,
                FIXTURES / "sample_info.csv",
                config=M01Config(
                    output_dir=str(ROOT / "tmp" / "quantile"),
                    normalization="quantile",
                ),
            )
            self.assertEqual(analysis.preprocessing.normalization_summary["applied"], "quantile")

    def test_batch_detection_reports_batches(self) -> None:
        analysis = QualitativeAnalysis.from_raw(
            FIXTURES / "diann_report.pg_matrix.tsv",
            FIXTURES / "sample_info.csv",
            config=M01Config(output_dir=str(ROOT / "tmp" / "batch")),
        )
        self.assertTrue(analysis.preprocessing.batch_detection_summary["has_batch_column"])
        self.assertEqual(len(analysis.preprocessing.batch_detection_summary["batches"]), 2)

    def test_already_normalized_input_is_not_renormalized_by_default(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            canonical = parse_input(FIXTURES / "diann_report.pg_matrix.tsv", input_mode="diann")
            canonical.value_semantics["is_normalized"] = True
            canonical.value_semantics["normalization_label"] = "upstream-package"
            canonical.save_package(tmpdir)
            analysis = QualitativeAnalysis.from_canonical(
                tmpdir,
                FIXTURES / "sample_info.csv",
                config=M01Config(output_dir=str(ROOT / "tmp" / "normalized"), input_mode="canonical"),
            )
            self.assertEqual(analysis.preprocessing_plan.normalization, "none")
            self.assertEqual(analysis.preprocessing.normalization_summary["applied"], "none")
            self.assertTrue(
                any(step["step"] == "normalization" for step in analysis.preprocessing.skipped_steps)
            )


if __name__ == "__main__":
    unittest.main()
