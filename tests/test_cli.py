from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "assets"


class CliTests(unittest.TestCase):
    def _run(self, args: list[str]) -> subprocess.CompletedProcess[str]:
        env = os.environ.copy()
        env["PYTHONPATH"] = str(ROOT / "src")
        env["MPLCONFIGDIR"] = tempfile.mkdtemp(prefix="mpl-")
        return subprocess.run(
            [sys.executable, "-m", "proteomics_qc.cli", *args],
            cwd=ROOT,
            env=env,
            text=True,
            capture_output=True,
            check=True,
        )

    def test_inspect_input_command(self) -> None:
        result = self._run(["inspect-input", "--input", str(FIXTURES / "diann_report.pg_matrix.tsv")])
        payload = json.loads(result.stdout)
        self.assertEqual(payload["input_mode"], "diann")

    def test_inspect_input_command_reports_non_diann_classification(self) -> None:
        result = self._run(["inspect-input", "--input", str(FIXTURES / "spectronaut_report.tsv")])
        payload = json.loads(result.stdout)
        self.assertEqual(payload["status"], "recognized")
        self.assertEqual(payload["classification"]["predicted_software"], "spectronaut")
        self.assertTrue(payload["classification"]["parser_supported"])
        self.assertEqual(payload["classification"]["recommended_input_mode"], "spectronaut")
        self.assertIn("spectronaut", payload["supported_input_modes"])

    def test_inspect_unknown_input_returns_rule_prompt(self) -> None:
        result = self._run(["inspect-input", "--input", str(FIXTURES / "unsupported_internal.msf")])
        payload = json.loads(result.stdout)
        self.assertEqual(payload["status"], "unmatched")
        self.assertEqual(payload["classification"]["predicted_software"], "other")
        self.assertTrue(payload["classification"]["llm_handoff_prompt"])

    def test_run_command(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            result = self._run(
                [
                    "run",
                    "--input",
                    str(FIXTURES / "diann_report.pg_matrix.tsv"),
                    "--meta",
                    str(FIXTURES / "sample_info.csv"),
                    "--output",
                    tmpdir,
                ]
            )
            payload = json.loads(result.stdout)
            self.assertIn("identification_stats", payload)
            self.assertTrue((Path(tmpdir) / "reports" / "analysis_report.json").exists())
            self.assertTrue((Path(tmpdir) / "results" / "diann_analysis_table.csv").exists())
            self.assertTrue((Path(tmpdir) / "figures" / "M00A_pca_preview.png").exists())
            self.assertTrue((Path(tmpdir) / "figures" / "M00D_intensity_distribution.png").exists())
            self.assertTrue((Path(tmpdir) / "tables" / "M00_pca_coordinates.csv").exists())
            self.assertTrue((Path(tmpdir) / "tables" / "M00_sample_correlation_matrix.csv").exists())
            self.assertTrue((Path(tmpdir) / "tables" / "M00_sample_identification_counts.csv").exists())

    def test_preprocess_command(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            result = self._run(
                [
                    "preprocess",
                    "--input",
                    str(FIXTURES / "diann_report.pg_matrix.tsv"),
                    "--meta",
                    str(FIXTURES / "sample_info.csv"),
                    "--output",
                    tmpdir,
                ]
            )
            payload = json.loads(result.stdout)
            self.assertEqual(payload["input_engine"], "diann")
            self.assertEqual(payload["canonical_package_path"], "")
            self.assertIn("preprocessing_decision", payload)
            self.assertIn("effective_plan", payload)
            self.assertTrue((Path(tmpdir) / "results" / "diann_analysis_table.csv").exists())
            self.assertTrue((Path(tmpdir) / "figures" / "M00B_sample_correlation.png").exists())
            self.assertTrue((Path(tmpdir) / "figures" / "M00D_intensity_distribution.png").exists())
            self.assertTrue((Path(tmpdir) / "tables" / "M00_pca_coordinates.csv").exists())
            self.assertTrue((Path(tmpdir) / "tables" / "M00_sample_correlation_matrix.csv").exists())
            self.assertTrue((Path(tmpdir) / "tables" / "M00_sample_identification_counts.csv").exists())

    def test_preprocess_command_audit_mode_keeps_intermediates(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            result = self._run(
                [
                    "preprocess",
                    "--input",
                    str(FIXTURES / "diann_report.pg_matrix.tsv"),
                    "--meta",
                    str(FIXTURES / "sample_info.csv"),
                    "--output",
                    tmpdir,
                    "--output-mode",
                    "audit",
                ]
            )
            payload = json.loads(result.stdout)
            self.assertTrue(payload["canonical_package_path"])
            self.assertTrue((Path(tmpdir) / "intermediate" / "canonical_package" / "canonical_manifest.json").exists())
            self.assertTrue((Path(tmpdir) / "figures" / "M01_preprocessing_qc_compare.png").exists())

    def test_preprocess_command_without_meta_still_returns_initial_qc(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            result = self._run(
                [
                    "preprocess",
                    "--input",
                    str(FIXTURES / "diann_report.pg_matrix.tsv"),
                    "--output",
                    tmpdir,
                ]
            )
            payload = json.loads(result.stdout)
            self.assertIn("initial_qc", payload)
            self.assertEqual(payload["initial_qc"]["input_summary"]["sample_count"], 4)
            self.assertFalse(payload["initial_qc"]["input_summary"]["metadata_available"])
            self.assertIn("No sample metadata provided", " ".join(payload["initial_qc"]["warnings"]))
            self.assertFalse(payload["batch_detection_summary"]["has_batch_column"])

    def test_preprocess_command_defaults_to_auto_detection_for_maxquant(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            result = self._run(
                [
                    "preprocess",
                    "--input",
                    str(FIXTURES / "maxquant_proteinGroups.txt"),
                    "--output",
                    tmpdir,
                ]
            )
            payload = json.loads(result.stdout)
            self.assertEqual(payload["input_engine"], "maxquant")
            self.assertEqual(payload["software_id"], "maxquant")
            self.assertTrue((Path(tmpdir) / "results" / "analysis_matrix.csv").exists())

    def test_demo_command(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            result = self._run(["demo", "--output", tmpdir])
            payload = json.loads(result.stdout)
            self.assertIn("dynamic_range", payload)


if __name__ == "__main__":
    unittest.main()
