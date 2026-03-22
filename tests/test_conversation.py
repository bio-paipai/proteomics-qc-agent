from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from proteomics_qc.conversation import run_conversation_turn


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "assets"


class ConversationOrchestratorTests(unittest.TestCase):
    def test_full_qc_first_turn_enters_preflight_confirmation(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            result = run_conversation_turn(
                message="帮我做完整 QC",
                input_path=str(FIXTURES / "diann_report.pg_matrix.tsv"),
                meta_path=str(FIXTURES / "sample_info.csv"),
                output_dir=tmpdir,
            )

        self.assertEqual(result.intent, "run_full_qc")
        self.assertEqual(result.status, "awaiting_confirmation")
        self.assertTrue(result.needs_confirmation)
        self.assertIn("执行前检查", result.assistant_message)

    def test_inspect_unknown_input_returns_rule_prompt_payload(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            result = run_conversation_turn(
                message="帮我适配这个规则",
                input_path=str(FIXTURES / "unsupported_internal.msf"),
                output_dir=tmpdir,
            )

        payload = result.to_dict()
        self.assertEqual(payload["intent"], "draft_input_rule")
        self.assertIn("rule_prompt_payload", payload)
        self.assertIn("llm_rule_prompt", payload["rule_prompt_payload"])

    def test_run_plot_pca_generates_preview(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            result = run_conversation_turn(
                message="直接运行，只看 PCA",
                input_path=str(FIXTURES / "diann_report.pg_matrix.tsv"),
                meta_path=str(FIXTURES / "sample_info.csv"),
                output_dir=tmpdir,
            )
            first_figure_exists = Path(result.artifacts["figure_paths"][0]).exists()

        self.assertEqual(result.intent, "run_plot")
        self.assertEqual(result.status, "completed")
        self.assertTrue(result.artifacts["figure_paths"])
        self.assertTrue(first_figure_exists)

    def test_rerun_with_overrides_reuses_session_input(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            first = run_conversation_turn(
                message="先做预处理",
                input_path=str(FIXTURES / "diann_report.pg_matrix.tsv"),
                meta_path=str(FIXTURES / "sample_info.csv"),
                output_dir=tmpdir,
            )
            self.assertEqual(first.status, "awaiting_confirmation")
            run_conversation_turn(
                message="确认",
                output_dir=tmpdir,
            )
            result = run_conversation_turn(
                message="改成 median 重跑",
                output_dir=tmpdir,
            )
            with (Path(tmpdir) / "reports" / "preprocessing_report.json").open("r", encoding="utf-8") as handle:
                payload = json.load(handle)

        self.assertEqual(result.status, "completed")
        self.assertEqual(result.intent, "preprocess_only")
        self.assertEqual(payload["effective_plan"]["normalization"], "median")


if __name__ == "__main__":
    unittest.main()
