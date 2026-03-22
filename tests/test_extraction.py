from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from proteomics_qc.extraction import extract_raw_bundle
from proteomics_qc.knowledge import load_knowledge_profile


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "assets"


class ExtractionTests(unittest.TestCase):
    def test_diann_raw_bundle_preserves_feature_metadata(self) -> None:
        profile = load_knowledge_profile("diann")
        bundle = extract_raw_bundle(FIXTURES / "diann_report.pg_matrix.tsv", "diann", profile)
        self.assertEqual(bundle.software_id, "diann")
        self.assertEqual(bundle.sample_columns, ["Tumor_1", "Tumor_2", "Normal_1", "Normal_2"])
        self.assertIn("gene_symbol", bundle.feature_metadata.columns)
        self.assertIn("q_value", bundle.feature_metadata.columns)
        self.assertEqual(bundle.provenance["knowledge_version"], profile.knowledge_version)

    def test_diann_extraction_excludes_annotation_columns_that_look_numeric(self) -> None:
        profile = load_knowledge_profile("diann")
        bundle = extract_raw_bundle(FIXTURES / "diann_tricky_annotation_columns.tsv", "diann", profile)
        self.assertEqual(bundle.sample_columns, ["RunA.raw", "RunB.raw"])
        self.assertNotIn("Protein.Names", bundle.sample_columns)
        self.assertNotIn("Genes", bundle.sample_columns)

    def test_maxquant_raw_bundle_marks_reverse_and_contaminant_without_dropping_rows(self) -> None:
        profile = load_knowledge_profile("maxquant")
        bundle = extract_raw_bundle(FIXTURES / "maxquant_proteinGroups.txt", "maxquant", profile)
        self.assertIn("is_contaminant", bundle.feature_metadata.columns)
        self.assertIn("is_reverse", bundle.feature_metadata.columns)
        self.assertGreaterEqual(bundle.feature_count, 1)
        self.assertTrue(all(column.startswith("LFQ intensity") for column in bundle.sample_columns))

    def test_maxquant_extraction_prefers_lfq_without_mixing_raw_intensity(self) -> None:
        profile = load_knowledge_profile("maxquant")
        content = "\n".join(
            [
                "Protein IDs\tGene names\tLFQ intensity Tumor_1\tLFQ intensity Tumor_2\tIntensity Tumor_1\tIntensity Tumor_2",
                "P001\tACTB\t100000\t110000\t250000\t260000",
            ]
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "proteinGroups.txt"
            path.write_text(content, encoding="utf-8")
            bundle = extract_raw_bundle(path, "maxquant", profile)
        self.assertEqual(bundle.sample_columns, ["LFQ intensity Tumor_1", "LFQ intensity Tumor_2"])

    def test_pd_extraction_prefers_abundance_without_mixing_normalized_abundance(self) -> None:
        profile = load_knowledge_profile("proteomediscoverer")
        content = "\n".join(
            [
                "Accession\tGene Symbol\tAbundance: Tumor_1\tAbundance: Tumor_2\tNormalized Abundance: Tumor_1\tNormalized Abundance: Tumor_2",
                "P001\tACTB\t100000\t110000\t12.5\t12.7",
            ]
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "pd.tsv"
            path.write_text(content, encoding="utf-8")
            bundle = extract_raw_bundle(path, "proteomediscoverer", profile)
        self.assertEqual(bundle.sample_columns, ["Abundance: Tumor_1", "Abundance: Tumor_2"])

    def test_skyline_raw_bundle_is_pivoted_by_replicate(self) -> None:
        profile = load_knowledge_profile("skyline")
        bundle = extract_raw_bundle(FIXTURES / "skyline_report.csv", "skyline", profile)
        self.assertEqual(bundle.sample_columns, ["Tumor_1", "Tumor_2"])
        self.assertEqual(bundle.feature_count, 2)
        self.assertIn("pivoted", bundle.extraction_warnings[0].lower())
        self.assertTrue(bundle.feature_metadata["gene_symbol"].fillna("").eq("").all())


if __name__ == "__main__":
    unittest.main()
