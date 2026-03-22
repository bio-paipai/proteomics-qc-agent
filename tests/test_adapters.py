from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from proteomics_qc.adapters import parse_input
from proteomics_qc.core import QualitativeAnalysis
from proteomics_qc.rules import build_rule_prompt_payload


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "assets"
REAL_CASES = ROOT / "data" / "software" / "cases"


class AdapterTests(unittest.TestCase):
    def test_builtin_diann_adapter_is_detected(self) -> None:
        inspection = QualitativeAnalysis.inspect_input(FIXTURES / "diann_report.pg_matrix.tsv")
        self.assertEqual(inspection["input_mode"], "diann")
        self.assertEqual(inspection["source_engine"], "diann")

    def test_parse_input_returns_canonical_matrix(self) -> None:
        canonical = parse_input(FIXTURES / "diann_report.pg_matrix.tsv", input_mode="diann")
        self.assertEqual(canonical.source_engine, "diann")
        self.assertEqual(canonical.sample_columns, ["Tumor_1", "Tumor_2", "Normal_1", "Normal_2"])
        self.assertGreaterEqual(canonical.feature_count, 4)
        self.assertEqual(list(canonical.assay_matrix.columns), canonical.sample_columns)
        self.assertIn("primary_accession", canonical.feature_metadata.columns)
        self.assertIn("source_sample_column", canonical.sample_metadata.columns)
        self.assertIn("value_semantics", {"value_semantics": canonical.value_semantics})

    def test_internal_canonical_package_is_detected_and_roundtrips(self) -> None:
        canonical = parse_input(FIXTURES / "diann_report.pg_matrix.tsv", input_mode="diann")
        with tempfile.TemporaryDirectory() as tmpdir:
            canonical.save_package(tmpdir)
            inspection = QualitativeAnalysis.inspect_input(tmpdir)
            loaded = parse_input(tmpdir, input_mode="canonical")
        self.assertEqual(inspection["input_mode"], "canonical")
        self.assertEqual(loaded.source_engine, "diann")
        self.assertEqual(loaded.feature_count, canonical.feature_count)
        self.assertEqual(loaded.sample_columns, canonical.sample_columns)

    def test_internal_container_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            QualitativeAnalysis.inspect_input(FIXTURES / "unsupported_internal.msf")

    def test_real_diann_case_is_detected(self) -> None:
        inspection = QualitativeAnalysis.inspect_input(REAL_CASES / "DIA-NN" / "report.pg_matrix_ProtE.tsv")
        self.assertEqual(inspection["input_mode"], "diann")
        self.assertEqual(inspection["rule_source"], "builtin")

    def test_diann_directory_export_is_detected_with_explicit_mode(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            export_dir = Path(tmpdir)
            shutil.copyfile(FIXTURES / "diann_report.pg_matrix.tsv", export_dir / "report.pg_matrix.tsv")
            shutil.copyfile(FIXTURES / "diann_report.pg_matrix.tsv", export_dir / "report.stats.tsv")
            inspection = QualitativeAnalysis.inspect_input(export_dir, input_mode="diann")
        self.assertEqual(inspection["input_mode"], "diann")
        self.assertGreaterEqual(len(inspection["sample_columns"]), 1)

    def test_unmatched_input_returns_rule_prompt(self) -> None:
        payload = build_rule_prompt_payload(
            FIXTURES / "unsupported_internal.msf",
            error="Unable to recognize input file.",
        )
        self.assertEqual(payload["status"], "unmatched")
        self.assertIn("llm_rule_prompt", payload)
        self.assertEqual(payload["file_name"], "unsupported_internal.msf")


if __name__ == "__main__":
    unittest.main()
