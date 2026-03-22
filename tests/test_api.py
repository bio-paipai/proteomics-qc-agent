from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from proteomics_qc.config import M01Config
from proteomics_qc.core import QualitativeAnalysis


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "assets"


class ApiTests(unittest.TestCase):
    def test_from_raw_and_from_canonical_match_input_engine(self) -> None:
        raw = QualitativeAnalysis.from_raw(
            FIXTURES / "diann_report.pg_matrix.tsv",
            FIXTURES / "sample_info.csv",
            config=M01Config(output_dir=str(ROOT / "tmp" / "raw")),
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            raw.canonical.save_package(Path(tmpdir))
            canonical = QualitativeAnalysis.from_canonical(
                Path(tmpdir),
                FIXTURES / "sample_info.csv",
                config=M01Config(output_dir=str(ROOT / "tmp" / "canonical")),
            )
        self.assertEqual(raw.canonical.source_engine, "diann")
        self.assertEqual(canonical.canonical.source_engine, "diann")
        self.assertEqual(raw.matrix_filtered.shape[1], canonical.matrix_filtered.shape[1])
        self.assertEqual(raw.matrix_filtered.shape[0], canonical.matrix_filtered.shape[0])

    def test_run_all_generates_reports(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            analysis = QualitativeAnalysis.from_raw(
                FIXTURES / "diann_report.pg_matrix.tsv",
                FIXTURES / "sample_info.csv",
                config=M01Config(output_dir=tmpdir),
            )
            report = analysis.run_all()
            self.assertTrue((Path(tmpdir) / "reports" / "analysis_report.json").exists())
            self.assertTrue((Path(tmpdir) / "results" / "diann_analysis_table.csv").exists())
            self.assertTrue((Path(tmpdir) / "figures" / "M00A_pca_preview.png").exists())
            self.assertTrue((Path(tmpdir) / "figures" / "M00D_intensity_distribution.png").exists())
            self.assertTrue((Path(tmpdir) / "tables" / "M00_pca_coordinates.csv").exists())
            self.assertTrue((Path(tmpdir) / "tables" / "M00_sample_correlation_matrix.csv").exists())
            self.assertTrue((Path(tmpdir) / "tables" / "M00_sample_identification_counts.csv").exists())
            self.assertFalse((Path(tmpdir) / "figures" / "M01_preprocessing_qc_compare.png").exists())
            self.assertTrue(report.input_summary["total_samples"] == 4)
            self.assertIn("identification_stats", report.to_dict())
            self.assertIn("preprocessing_decision", report.to_dict())
            self.assertIn("effective_plan", report.to_dict())

    def test_from_raw_without_metadata_still_builds_initial_qc(self) -> None:
        analysis = QualitativeAnalysis.from_raw(
            FIXTURES / "diann_report.pg_matrix.tsv",
            None,
            config=M01Config(output_dir=str(ROOT / "tmp" / "raw-nometa")),
        )
        self.assertEqual(analysis.initial_qc.input_summary["sample_count"], 4)
        self.assertTrue(analysis.initial_qc.warnings)
        self.assertFalse(analysis.initial_qc.input_summary["metadata_available"])
        self.assertFalse(analysis.preprocessing.batch_detection_summary["has_batch_column"])
        self.assertEqual(analysis.preprocessing_plan.study_design, "exploratory_unlabeled")

    def test_from_raw_defaults_to_auto_detection_for_supported_non_diann_inputs(self) -> None:
        analysis = QualitativeAnalysis.from_raw(
            FIXTURES / "maxquant_proteinGroups.txt",
            None,
            config=M01Config(output_dir=str(ROOT / "tmp" / "raw-maxquant")),
        )
        self.assertEqual(analysis.canonical.source_engine, "maxquant")
        self.assertEqual(analysis.knowledge_profile.software_id, "maxquant")

    def test_from_raw_accepts_directory_export_input(self) -> None:
        with tempfile.TemporaryDirectory() as export_dir, tempfile.TemporaryDirectory() as out_dir:
            export_path = Path(export_dir)
            shutil.copyfile(FIXTURES / "diann_report.pg_matrix.tsv", export_path / "report.pg_matrix.tsv")
            shutil.copyfile(FIXTURES / "diann_report.pg_matrix.tsv", export_path / "report.gg_matrix.tsv")
            analysis = QualitativeAnalysis.from_raw(
                export_path,
                None,
                config=M01Config(output_dir=out_dir),
            )
        self.assertEqual(analysis.canonical.source_engine, "diann")
        self.assertEqual(analysis.classification["predicted_software"], "diann")

    def test_preprocess_only_generates_intermediate_matrices(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            analysis = QualitativeAnalysis.from_raw(
                FIXTURES / "diann_report.pg_matrix.tsv",
                FIXTURES / "sample_info.csv",
                config=M01Config(output_dir=tmpdir, input_mode="diann"),
            )
            result = analysis.run_preprocess_only()
            self.assertEqual(result["input_engine"], "diann")
            self.assertEqual(result["canonical_package_path"], "")
            self.assertTrue((Path(tmpdir) / "results" / "diann_analysis_table.csv").exists())
            self.assertTrue((Path(tmpdir) / "reports" / "preprocessing_report.json").exists())
            self.assertTrue((Path(tmpdir) / "figures" / "M00B_sample_correlation.png").exists())
            self.assertTrue((Path(tmpdir) / "figures" / "M00C_missingness_overview.png").exists())
            self.assertTrue((Path(tmpdir) / "figures" / "M00D_intensity_distribution.png").exists())
            self.assertTrue((Path(tmpdir) / "tables" / "M00_pca_coordinates.csv").exists())
            self.assertTrue((Path(tmpdir) / "tables" / "M00_sample_correlation_matrix.csv").exists())
            self.assertTrue((Path(tmpdir) / "tables" / "M00_sample_identification_counts.csv").exists())
            self.assertFalse((Path(tmpdir) / "figures" / "M01_preprocessing_qc_compare.png").exists())
            self.assertIn("preprocessing_decision", result)
            self.assertIn("effective_plan", result)

    def test_diann_default_output_merges_matrix_and_core_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            analysis = QualitativeAnalysis.from_raw(
                FIXTURES / "diann_report.pg_matrix.tsv",
                FIXTURES / "sample_info.csv",
                config=M01Config(output_dir=tmpdir),
            )
            analysis.run_preprocess_only()
            merged = Path(tmpdir) / "results" / "diann_analysis_table.csv"
            payload = pd.read_csv(merged, nrows=1)
            self.assertIn("feature_id", payload.columns)
            self.assertIn("primary_accession", payload.columns)
            self.assertIn("gene_symbol", payload.columns)
            self.assertIn("description", payload.columns)
            self.assertNotIn("feature_metadata.csv", {path.name for path in (Path(tmpdir) / "results").iterdir()})
            self.assertNotIn("source_identifier", payload.columns)
            self.assertNotIn("confidence_score", payload.columns)

    def test_audit_mode_keeps_detailed_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            analysis = QualitativeAnalysis.from_raw(
                FIXTURES / "diann_report.pg_matrix.tsv",
                FIXTURES / "sample_info.csv",
                config=M01Config(output_dir=tmpdir, output_mode="audit"),
            )
            result = analysis.run_preprocess_only()
            self.assertTrue((Path(tmpdir) / "intermediate" / "canonical_package" / "canonical_manifest.json").exists())
            self.assertTrue((Path(tmpdir) / "intermediate" / "M01_preprocessed_matrix.csv").exists())
            self.assertTrue((Path(tmpdir) / "figures" / "M01_preprocessing_qc_compare.png").exists())
            self.assertTrue(result["canonical_package_path"])


if __name__ == "__main__":
    unittest.main()
