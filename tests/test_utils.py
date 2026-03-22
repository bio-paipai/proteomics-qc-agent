from __future__ import annotations

import unittest

from proteomics_qc.plot_helpers import sample_display_labels


class UtilsTests(unittest.TestCase):
    def test_sample_display_labels_truncate_and_disambiguate(self) -> None:
        labels = [
            r"I:\KF\20251224006\IP011573_20251224006_ID150um_15cm_Astral_DIA_8min_20260106_F1_R1.raw",
            r"I:\KF\20251224006\IP011574_20251224006_ID150um_15cm_Astral_DIA_8min_20260106_F1_R1.raw",
        ]
        mapping = sample_display_labels(labels, max_length=18)
        self.assertEqual(set(mapping.keys()), set(labels))
        self.assertTrue(all(len(value) <= 20 for value in mapping.values()))
        self.assertEqual(len(set(mapping.values())), 2)

    def test_sample_display_labels_prefers_path_basename(self) -> None:
        label = r"I:\KF\20251224006\IP011573_20251224006_ID150um_15cm_Astral_DIA_8min_20260106_F1_R1.raw"
        mapping = sample_display_labels([label], max_length=24)
        self.assertTrue(mapping[label].startswith("IP011573"))
        self.assertNotIn("I:\\KF", mapping[label])


if __name__ == "__main__":
    unittest.main()
