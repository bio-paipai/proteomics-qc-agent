from __future__ import annotations

import unittest

from proteomics_qc.conversation import is_confirmation_message, parse_conversation_intent


class ConversationParserTests(unittest.TestCase):
    def test_parse_full_qc_request_in_chinese(self) -> None:
        intent = parse_conversation_intent("帮我做完整质控分析")
        self.assertEqual(intent.name, "run_full_qc")

    def test_parse_plot_alias_and_target(self) -> None:
        intent = parse_conversation_intent("Only show me the PCA plot")
        self.assertEqual(intent.name, "run_plot")
        self.assertEqual(intent.parameters["target_plot"], "pca")

    def test_parse_rerun_with_overrides(self) -> None:
        intent = parse_conversation_intent("改成 median 重跑，min valid fraction 50%")
        self.assertEqual(intent.name, "rerun_with_overrides")
        self.assertEqual(intent.parameters["normalization"], "median")
        self.assertAlmostEqual(intent.parameters["min_valid_fraction"], 0.5)

    def test_confirmation_message_detection(self) -> None:
        self.assertTrue(is_confirmation_message("确认"))
        intent = parse_conversation_intent("yes")
        self.assertEqual(intent.name, "confirm_pending")

    def test_unknown_message_requests_clarification(self) -> None:
        intent = parse_conversation_intent("这个先处理一下")
        self.assertTrue(intent.needs_clarification)

    def test_direct_run_phrase_sets_force_execute(self) -> None:
        intent = parse_conversation_intent("直接运行完整 QC")
        self.assertEqual(intent.name, "run_full_qc")
        self.assertTrue(intent.parameters["force_execute"])


if __name__ == "__main__":
    unittest.main()
