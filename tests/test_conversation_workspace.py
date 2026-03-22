from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from proteomics_qc.conversation import build_workspace_manifest


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "assets"


class ConversationWorkspaceTests(unittest.TestCase):
    def test_workspace_manifest_finds_input_metadata_and_reports(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            shutil.copyfile(FIXTURES / "diann_report.pg_matrix.tsv", root / "report.pg_matrix.tsv")
            shutil.copyfile(FIXTURES / "sample_info.csv", root / "sample_info.csv")
            reports = root / "reports"
            reports.mkdir()
            with (reports / "analysis_report.json").open("w", encoding="utf-8") as handle:
                json.dump({"status": "ok"}, handle)

            manifest = build_workspace_manifest(root)

        self.assertTrue(manifest.recommended_input_path.endswith("report.pg_matrix.tsv"))
        self.assertTrue(manifest.recommended_meta_path.endswith("sample_info.csv"))
        self.assertTrue(any(path.endswith("analysis_report.json") for path in manifest.existing_reports))

    def test_workspace_manifest_requires_clarification_for_tied_inputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "a").mkdir()
            (root / "b").mkdir()
            shutil.copyfile(FIXTURES / "diann_report.pg_matrix.tsv", root / "a" / "report.pg_matrix.tsv")
            shutil.copyfile(FIXTURES / "diann_report.pg_matrix.tsv", root / "b" / "report.pg_matrix.tsv")

            manifest = build_workspace_manifest(root)

        self.assertTrue(manifest.clarification_needed)
        self.assertEqual(len(manifest.tied_input_candidates), 2)
        self.assertEqual(manifest.recommended_input_path, "")


if __name__ == "__main__":
    unittest.main()
