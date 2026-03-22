from __future__ import annotations

import unittest

from proteomics_qc.knowledge import list_knowledge_profiles, load_knowledge_profile


class KnowledgeTests(unittest.TestCase):
    def test_profiles_are_discoverable(self) -> None:
        profiles = list_knowledge_profiles()
        self.assertIn("diann", profiles)
        self.assertIn("maxquant", profiles)
        self.assertIn("other", profiles)

    def test_unknown_profile_falls_back_to_other(self) -> None:
        profile = load_knowledge_profile("totally_unknown_engine")
        self.assertEqual(profile.software_id, "other")
        self.assertTrue(profile.knowledge_version)

    def test_profile_contains_core_recommendation_fields(self) -> None:
        profile = load_knowledge_profile("diann")
        self.assertEqual(profile.display_name, "DIA-NN")
        self.assertTrue(profile.preferred_expression_columns)
        self.assertIn("recommended_transform", profile.to_dict())
        self.assertEqual(profile.evidence_level, "first_tier_curated")
        self.assertTrue(profile.source_summary)
        self.assertTrue(profile.sources)
        self.assertEqual(profile.sources[0]["type"], "internal_public_example")
        self.assertTrue(profile.external_sources)
        self.assertEqual(profile.external_sources[0]["type"], "official_doc")
        self.assertTrue(profile.external_sources[0]["url"].startswith("https://"))
        self.assertTrue(profile.default_study_design_hints)
        self.assertIn("is_decoy", profile.flag_reliability)
        self.assertTrue(profile.supports_group_filtering)

    def test_maxquant_and_pd_profiles_do_not_mark_contaminants_as_default_auto_filters(self) -> None:
        maxquant = load_knowledge_profile("maxquant")
        pd_profile = load_knowledge_profile("proteomediscoverer")
        self.assertEqual(maxquant.recommended_flags_to_filter_by_default, [])
        self.assertEqual(pd_profile.recommended_flags_to_filter_by_default, [])

    def test_normalization_candidates_list_actual_methods_not_none_placeholders(self) -> None:
        for software_id in ["maxquant", "fragpipe", "proteomediscoverer", "spectronaut", "skyline", "other"]:
            with self.subTest(software_id=software_id):
                profile = load_knowledge_profile(software_id)
                self.assertNotIn("none", profile.recommended_normalization_candidates)


if __name__ == "__main__":
    unittest.main()
