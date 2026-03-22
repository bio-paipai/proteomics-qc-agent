from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from proteomics_qc.conversation import load_conversation_state, run_conversation_turn


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "assets"


class ConversationSessionTests(unittest.TestCase):
    def test_session_persists_and_supports_explain_results(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            output_dir = str(Path(tmpdir) / "session-a")
            first = run_conversation_turn(
                message="先做预处理",
                input_path=str(FIXTURES / "diann_report.pg_matrix.tsv"),
                meta_path=str(FIXTURES / "sample_info.csv"),
                output_dir=output_dir,
            )
            confirmed = run_conversation_turn(
                message="确认",
                output_dir=output_dir,
            )
            second = run_conversation_turn(
                message="解释一下这次结果",
                output_dir=output_dir,
            )
            state = load_conversation_state(output_dir)

        self.assertEqual(first.status, "awaiting_confirmation")
        self.assertEqual(confirmed.intent, "preprocess_only")
        self.assertEqual(second.intent, "explain_results")
        self.assertEqual(second.status, "completed")
        self.assertIn("预处理报告", second.assistant_message)
        self.assertTrue(state.last_report_path.endswith("preprocessing_report.json"))

    def test_confirmation_round_trip_for_input_mode_override(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            output_dir = str(Path(tmpdir) / "session-b")
            first = run_conversation_turn(
                message="帮我做完整 QC",
                input_path=str(FIXTURES / "diann_report.pg_matrix.tsv"),
                meta_path=str(FIXTURES / "sample_info.csv"),
                output_dir=output_dir,
                input_mode="maxquant",
            )
            second = run_conversation_turn(message="确认", output_dir=output_dir)
            report_exists = (Path(output_dir) / "reports" / "analysis_report.json").exists()

        self.assertEqual(first.status, "awaiting_confirmation")
        self.assertTrue(first.needs_confirmation)
        self.assertEqual(second.status, "completed")
        self.assertEqual(second.intent, "run_full_qc")
        self.assertTrue(report_exists)

    def test_output_dirs_keep_isolated_sessions(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_a = str(Path(tmpdir) / "a")
            out_b = str(Path(tmpdir) / "b")
            run_conversation_turn(
                message="先做预处理",
                input_path=str(FIXTURES / "diann_report.pg_matrix.tsv"),
                output_dir=out_a,
            )
            run_conversation_turn(
                message="确认",
                output_dir=out_a,
            )
            state_a = load_conversation_state(out_a)
            state_b = load_conversation_state(out_b)

        self.assertEqual(state_a.last_intent, "preprocess_only")
        self.assertEqual(state_b.last_intent, "")
        self.assertEqual(state_b.last_report_path, "")


if __name__ == "__main__":
    unittest.main()
