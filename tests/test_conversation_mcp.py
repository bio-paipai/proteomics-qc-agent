from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from proteomics_qc.mcp.server import (
    chat_proteomics_workflow,
    get_conversation_state,
    inspect_workspace_manifest,
)


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "assets"


class ConversationMcpTests(unittest.TestCase):
    def test_chat_proteomics_workflow_runs_full_qc(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            payload = chat_proteomics_workflow(
                message="帮我做完整 QC",
                input_path=str(FIXTURES / "diann_report.pg_matrix.tsv"),
                meta_path=str(FIXTURES / "sample_info.csv"),
                output_dir=tmpdir,
            )
            confirmed = chat_proteomics_workflow(
                message="确认",
                output_dir=tmpdir,
            )
            report_exists = (Path(tmpdir) / "reports" / "analysis_report.json").exists()

        self.assertEqual(payload["intent"], "run_full_qc")
        self.assertEqual(payload["status"], "awaiting_confirmation")
        self.assertEqual(confirmed["status"], "completed")
        self.assertTrue(report_exists)

    def test_chat_proteomics_workflow_unknown_returns_rule_payload(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            payload = chat_proteomics_workflow(
                message="帮我适配这个规则",
                input_path=str(FIXTURES / "unsupported_internal.msf"),
                output_dir=tmpdir,
            )

        self.assertEqual(payload["intent"], "draft_input_rule")
        self.assertIn("rule_prompt_payload", payload)

    def test_get_conversation_state_reads_saved_session(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            chat_proteomics_workflow(
                message="先做预处理",
                input_path=str(FIXTURES / "diann_report.pg_matrix.tsv"),
                output_dir=tmpdir,
            )
            chat_proteomics_workflow(message="确认", output_dir=tmpdir)
            payload = get_conversation_state(output_dir=tmpdir)

        self.assertEqual(payload["last_intent"], "preprocess_only")

    def test_inspect_workspace_manifest_returns_recommended_input(self) -> None:
        payload = inspect_workspace_manifest(
            workspace_path=str(FIXTURES),
            output_dir=str(ROOT / "tmp" / "mcp-workspace"),
        )
        self.assertTrue(payload["recommended_input_path"])


if __name__ == "__main__":
    unittest.main()
