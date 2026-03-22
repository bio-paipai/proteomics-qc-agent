from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import pandas as pd

from proteomics_qc.config import M01Config
from proteomics_qc.extraction import extract_raw_bundle
from proteomics_qc.knowledge import load_knowledge_profile
from proteomics_qc.qc import run_initial_qc
from proteomics_qc.views import build_analysis_view


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "assets"


class ViewTests(unittest.TestCase):
    def test_analysis_view_builds_from_raw_bundle(self) -> None:
        profile = load_knowledge_profile("diann")
        bundle = extract_raw_bundle(FIXTURES / "diann_report.pg_matrix.tsv", "diann", profile)
        view = build_analysis_view(bundle, profile)
        self.assertEqual(view.sample_columns, bundle.sample_columns)
        self.assertEqual(view.recommended_preprocessing_profile["recommended_transform"], "log2")
        self.assertEqual(view.to_canonical().source_engine, "diann")

    def test_maxquant_view_uses_explicit_filter_guidance_without_generic_fallback(self) -> None:
        profile = load_knowledge_profile("maxquant")
        bundle = extract_raw_bundle(FIXTURES / "maxquant_proteinGroups.txt", "maxquant", profile)
        view = build_analysis_view(bundle, profile)
        self.assertEqual(view.recommended_preprocessing_profile["recommended_filter_flags"], [])
        self.assertEqual(view.recommended_preprocessing_profile["recommended_normalization"], "median")

    def test_initial_qc_runs_without_metadata(self) -> None:
        profile = load_knowledge_profile("diann")
        bundle = extract_raw_bundle(FIXTURES / "diann_report.pg_matrix.tsv", "diann", profile)
        view = build_analysis_view(bundle, profile)
        report = run_initial_qc(view, profile, meta=None)
        self.assertTrue(report.warnings)
        self.assertEqual(report.input_summary["sample_count"], 4)

    def test_initial_qc_writes_preview_figures(self) -> None:
        profile = load_knowledge_profile("diann")
        bundle = extract_raw_bundle(FIXTURES / "diann_report.pg_matrix.tsv", "diann", profile)
        view = build_analysis_view(bundle, profile)
        meta = pd.read_csv(FIXTURES / "sample_info.csv").set_index("sample_id")
        with tempfile.TemporaryDirectory() as tmpdir:
            report = run_initial_qc(
                view,
                profile,
                meta=meta,
                config=M01Config(output_dir=tmpdir),
                output_dir=Path(tmpdir),
            )
            self.assertEqual(set(report.figure_paths.keys()), {
                "M00A_pca_preview",
                "M00B_sample_correlation",
                "M00C_missingness_overview",
                "M00D_intensity_distribution",
            })
            self.assertEqual(set(report.table_paths.keys()), {
                "M00_pca_coordinates",
                "M00_sample_correlation_matrix",
                "M00_sample_identification_counts",
            })
            self.assertTrue(all(paths for paths in report.figure_paths.values()))
            for paths in report.figure_paths.values():
                for path in paths:
                    self.assertTrue(Path(path).exists())
            self.assertTrue(Path(report.table_paths["M00_sample_correlation_matrix"]).exists())
            self.assertTrue(Path(report.table_paths["M00_sample_identification_counts"]).exists())
            self.assertTrue(Path(report.table_paths["M00_pca_coordinates"]).exists())

    def test_initial_qc_flags_extreme_missing_sample(self) -> None:
        profile = load_knowledge_profile("diann")
        bundle = extract_raw_bundle(FIXTURES / "diann_report.pg_matrix.tsv", "diann", profile)
        view = build_analysis_view(bundle, profile)
        sample = view.expression_matrix.columns[0]
        view.expression_matrix.loc[view.expression_matrix.index[:-1], sample] = pd.NA
        report = run_initial_qc(view, profile, meta=None)
        self.assertIn(sample, report.flagged_samples)
        self.assertTrue(any(sample in warning for warning in report.warnings))
        self.assertNotIn("flagged_feature_summary", report.to_dict())

    def test_initial_qc_two_samples_still_generates_pca_preview(self) -> None:
        profile = load_knowledge_profile("diann")
        bundle = extract_raw_bundle(FIXTURES / "diann_report.pg_matrix.tsv", "diann", profile)
        selection = {"expression_columns": bundle.sample_columns[:2]}
        view = build_analysis_view(bundle, profile, selection=selection)
        with tempfile.TemporaryDirectory() as tmpdir:
            report = run_initial_qc(
                view,
                profile,
                meta=None,
                config=M01Config(output_dir=tmpdir),
                output_dir=Path(tmpdir),
            )
            self.assertTrue(report.figure_paths["M00A_pca_preview"])
            self.assertTrue(Path(report.figure_paths["M00A_pca_preview"][0]).exists())


if __name__ == "__main__":
    unittest.main()
