from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from proteomics_qc.core import QualitativeAnalysis


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "assets"


class RecognitionTests(unittest.TestCase):
    def test_classifier_identifies_supported_and_unsupported_software_families(self) -> None:
        cases = {
            "diann_report.pg_matrix.tsv": "diann",
            "maxquant_proteinGroups.txt": "maxquant",
            "fragpipe_proteins.tsv": "fragpipe",
            "mascot_export.csv": "mascot",
            "peaks_proteins.csv": "peaks",
            "pd_proteins.tsv": "proteomediscoverer",
            "spectronaut_report.tsv": "spectronaut",
            "skyline_report.csv": "skyline",
        }
        for filename, expected in cases.items():
            with self.subTest(filename=filename):
                result = QualitativeAnalysis.classify_input(FIXTURES / filename)
                self.assertEqual(result["predicted_software"], expected)
                self.assertIn(result["decision"], {"matched", "uncertain"})
                self.assertGreater(len(result["candidates"]), 0)

    def test_classifier_marks_supported_non_diann_formats_as_pipeline_ready(self) -> None:
        result = QualitativeAnalysis.classify_input(FIXTURES / "spectronaut_report.tsv")
        self.assertEqual(result["predicted_software"], "spectronaut")
        self.assertTrue(result["parser_supported"])
        self.assertEqual(result["recommended_input_mode"], "spectronaut")
        self.assertTrue(result["notes"])

    def test_classifier_returns_other_for_unreadable_or_unknown_files(self) -> None:
        result = QualitativeAnalysis.classify_input(FIXTURES / "unsupported_internal.msf")
        self.assertEqual(result["predicted_software"], "other")
        self.assertTrue(result["requires_user_confirmation"])
        self.assertTrue(result["llm_handoff_prompt"])

    def test_classifier_treats_directory_input_as_software_export_not_canonical(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            export_dir = Path(tmpdir)
            shutil.copyfile(FIXTURES / "diann_report.pg_matrix.tsv", export_dir / "report.pg_matrix.tsv")
            shutil.copyfile(FIXTURES / "diann_report.pg_matrix.tsv", export_dir / "report.gg_matrix.tsv")
            result = QualitativeAnalysis.classify_input(export_dir)
        self.assertEqual(result["predicted_software"], "diann")
        self.assertEqual(result["recommended_input_mode"], "diann")
        self.assertNotEqual(result["predicted_software"], "canonical")


if __name__ == "__main__":
    unittest.main()
