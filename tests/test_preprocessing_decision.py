from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import pandas as pd

from proteomics_qc.config import M01Config
from proteomics_qc.core import QualitativeAnalysis
from proteomics_qc.extraction import extract_raw_bundle
from proteomics_qc.knowledge import load_knowledge_profile
from proteomics_qc.preprocessing import run_preprocessing_view
from proteomics_qc.preprocessing_decision import (
    build_preprocessing_decision,
    infer_study_design,
    resolve_preprocessing_plan,
)
from proteomics_qc.qc import run_initial_qc
from proteomics_qc.views import build_analysis_view


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "assets"


class PreprocessingDecisionTests(unittest.TestCase):
    def _view_and_profile(self, software_id: str, fixture_name: str):
        profile = load_knowledge_profile(software_id)
        bundle = extract_raw_bundle(FIXTURES / fixture_name, software_id, profile)
        view = build_analysis_view(bundle, profile)
        return view, profile

    def test_diann_without_metadata_infers_exploratory_design(self) -> None:
        view, profile = self._view_and_profile("diann", "diann_report.pg_matrix.tsv")
        study = infer_study_design(view, None, profile)
        self.assertEqual(study.study_design, "exploratory_unlabeled")

    def test_diann_grouped_metadata_infers_comparative_grouped(self) -> None:
        view, profile = self._view_and_profile("diann", "diann_report.pg_matrix.tsv")
        meta = pd.read_csv(FIXTURES / "sample_info.csv").set_index("sample_id")
        meta = meta.drop(columns=["batch"])
        study = infer_study_design(view, meta, profile)
        self.assertEqual(study.study_design, "comparative_grouped")

    def test_diann_grouped_batch_metadata_infers_comparative_grouped_with_batch(self) -> None:
        view, profile = self._view_and_profile("diann", "diann_report.pg_matrix.tsv")
        meta = pd.read_csv(FIXTURES / "sample_info.csv").set_index("sample_id")
        study = infer_study_design(view, meta, profile)
        self.assertEqual(study.study_design, "comparative_grouped_with_batch")

    def test_skyline_prioritizes_targeted_mode(self) -> None:
        view, profile = self._view_and_profile("skyline", "skyline_report.csv")
        meta = pd.DataFrame({"sample_id": ["Tumor_1", "Tumor_2"], "group": ["Tumor", "Tumor"]}).set_index("sample_id")
        study = infer_study_design(view, meta, profile)
        self.assertEqual(study.study_design, "targeted_or_small_panel")

    def test_normalized_input_blocks_normalization_recommendation(self) -> None:
        view, profile = self._view_and_profile("diann", "diann_report.pg_matrix.tsv")
        view.value_semantics["is_normalized"] = True
        view.value_semantics["normalization_label"] = "vendor"
        initial_qc = run_initial_qc(view, profile, meta=None)
        decision = build_preprocessing_decision(view, profile, initial_qc, None)
        blocked_steps = {item["step"]: item["reason"] for item in decision.blocked_steps}
        self.assertIn("normalization", blocked_steps)

    def test_no_flag_columns_do_not_recommend_flag_filtering(self) -> None:
        view, profile = self._view_and_profile("skyline", "skyline_report.csv")
        initial_qc = run_initial_qc(view, profile, meta=None)
        decision = build_preprocessing_decision(view, profile, initial_qc, None)
        self.assertFalse(any(step["step"] == "flag_filtering" for step in decision.recommended_steps))

    def test_when_normalization_is_recommended_the_method_is_not_none(self) -> None:
        view, profile = self._view_and_profile("maxquant", "maxquant_proteinGroups.txt")
        meta = pd.DataFrame(
            {"sample_id": ["LFQ intensity Tumor_1", "LFQ intensity Tumor_2"], "group": ["Tumor", "Tumor"]}
        ).set_index("sample_id")
        initial_qc = run_initial_qc(view, profile, meta=meta)
        initial_qc.distribution_summary["sample_medians"] = {
            "LFQ intensity Tumor_1": 10.0,
            "LFQ intensity Tumor_2": 20.0,
        }
        decision = build_preprocessing_decision(view, profile, initial_qc, meta)
        normalization_steps = [step for step in decision.recommended_steps if step["step"] == "normalization"]
        self.assertTrue(normalization_steps)
        self.assertEqual(normalization_steps[0]["recommendation"], ["median"])

    def test_resolved_plan_honors_overrides_and_execution_does_not_mutate_config(self) -> None:
        view, profile = self._view_and_profile("diann", "diann_report.pg_matrix.tsv")
        meta = pd.read_csv(FIXTURES / "sample_info.csv").set_index("sample_id")
        initial_qc = run_initial_qc(view, profile, meta=meta)
        decision = build_preprocessing_decision(view, profile, initial_qc, meta)
        config = M01Config(
            output_dir=str(ROOT / "tmp" / "decision"),
            normalization="auto",
            min_valid_fraction=0.70,
            detection_filter_mode="global",
        )
        plan = resolve_preprocessing_plan(
            decision,
            profile,
            config,
            user_choices={"filtering_policy": "strict", "transform_policy": "log2_and_normalize"},
        )
        self.assertEqual(plan.detection_filter_mode, "per_group")
        self.assertEqual(plan.min_valid_fraction, 0.85)
        self.assertEqual(plan.normalization, "median")
        result = run_preprocessing_view(view, meta, plan, config)
        self.assertEqual(config.detection_filter_mode, "global")
        self.assertEqual(config.min_valid_fraction, 0.70)
        self.assertTrue(result.effective_steps)

    def test_qualitative_analysis_without_metadata_uses_minimal_preprocessing(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            analysis = QualitativeAnalysis.from_raw(
                FIXTURES / "diann_report.pg_matrix.tsv",
                None,
                config=M01Config(output_dir=tmpdir),
            )
            self.assertEqual(analysis.study_design.study_design, "exploratory_unlabeled")
            self.assertEqual(analysis.preprocessing_plan.detection_filter_mode, "none")
            self.assertEqual(analysis.preprocessing_plan.normalization, "none")
            self.assertEqual(analysis.preprocessing_plan.batch_detection, "none")

    def test_qualitative_analysis_with_grouped_metadata_enables_group_filtering(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            analysis = QualitativeAnalysis.from_raw(
                FIXTURES / "diann_report.pg_matrix.tsv",
                FIXTURES / "sample_info.csv",
                config=M01Config(output_dir=tmpdir),
            )
            self.assertIn(analysis.study_design.study_design, {"comparative_grouped", "comparative_grouped_with_batch"})
            self.assertEqual(analysis.preprocessing_plan.detection_filter_mode, "per_group")
            self.assertEqual(analysis.preprocessing_plan.batch_detection, "metadata")


if __name__ == "__main__":
    unittest.main()
