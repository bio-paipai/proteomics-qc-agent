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


class ConversationCliTests(unittest.TestCase):
    def _run(self, args: list[str], input_text: str | None = None) -> subprocess.CompletedProcess[str]:
        env = os.environ.copy()
        env["PYTHONPATH"] = str(ROOT / "src")
        env["MPLCONFIGDIR"] = tempfile.mkdtemp(prefix="mpl-")
        return subprocess.run(
            [sys.executable, "-m", "proteomics_qc.cli", *args],
            cwd=ROOT,
            env=env,
            text=True,
            input=input_text,
            capture_output=True,
            check=True,
        )

    def test_chat_command_runs_full_qc(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            result = self._run(
                [
                    "chat",
                    "--message",
                    "帮我做完整 QC",
                    "--input",
                    str(FIXTURES / "diann_report.pg_matrix.tsv"),
                    "--meta",
                    str(FIXTURES / "sample_info.csv"),
                    "--output",
                    tmpdir,
                ]
            )
            payload = json.loads(result.stdout)
            confirm = self._run(
                [
                    "chat",
                    "--message",
                    "确认",
                    "--output",
                    tmpdir,
                ]
            )
            confirm_payload = json.loads(confirm.stdout)
            report_exists = (Path(tmpdir) / "reports" / "analysis_report.json").exists()

        self.assertEqual(payload["intent"], "run_full_qc")
        self.assertEqual(payload["status"], "awaiting_confirmation")
        self.assertIn("assistant_message", payload)
        self.assertEqual(confirm_payload["intent"], "run_full_qc")
        self.assertEqual(confirm_payload["status"], "completed")
        self.assertTrue(report_exists)

    def test_session_show_command_returns_saved_state(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            self._run(
                [
                    "chat",
                    "--message",
                    "先做预处理",
                    "--input",
                    str(FIXTURES / "diann_report.pg_matrix.tsv"),
                    "--output",
                    tmpdir,
                ]
            )
            self._run(["chat", "--message", "确认", "--output", tmpdir])
            result = self._run(["session-show", "--output", tmpdir])
            payload = json.loads(result.stdout)

        self.assertEqual(payload["last_intent"], "preprocess_only")
        self.assertTrue(payload["session_path"].endswith("session.json"))

    def test_repl_smoke(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            result = self._run(
                [
                    "repl",
                    "--input",
                    str(FIXTURES / "diann_report.pg_matrix.tsv"),
                    "--output",
                    tmpdir,
                ],
                input_text="识别一下这个输入\nquit\n",
            )

        self.assertIn('"intent": "inspect_input"', result.stdout)


if __name__ == "__main__":
    unittest.main()
