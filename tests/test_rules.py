from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from proteomics_qc.adapters import parse_input
from proteomics_qc.core import QualitativeAnalysis
from proteomics_qc.paths import default_cases_dir, default_rules_dir, default_user_rules_dir
from proteomics_qc.rules import build_rule_prompt_payload, default_rule_dirs, load_rule_registry


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "assets"


class RuleTests(unittest.TestCase):
    def test_user_rule_can_be_loaded_without_code_changes(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            rule_path = Path(tmpdir) / "diann_local.yaml"
            rule_path.write_text(
                "\n".join(
                    [
                        "version: 1",
                        "rules:",
                        "  - input_mode: diann_local",
                        "    source_engine: diann_local",
                        "    support_tier: experimental",
                        "    description: Custom DIA-NN-like export",
                        "    file_hints: [pg_matrix]",
                        "    identifier_candidates: [Protein.Group]",
                        "    gene_candidates: [Genes]",
                        "    explicit_sample_columns: [Tumor_1, Tumor_2, Normal_1, Normal_2]",
                        "    min_reason_count: 1",
                    ]
                ),
                encoding="utf-8",
            )
            inspection = QualitativeAnalysis.inspect_input(
                FIXTURES / "diann_report.pg_matrix.tsv",
                input_mode="diann_local",
                rule_dirs=[tmpdir],
            )
            self.assertEqual(inspection["input_mode"], "diann_local")
            self.assertEqual(inspection["rule_source"], "user")
            canonical = parse_input(
                FIXTURES / "diann_report.pg_matrix.tsv",
                input_mode="diann_local",
                rule_dirs=[tmpdir],
            )
            self.assertEqual(canonical.source_engine, "diann_local")

    def test_build_rule_prompt_payload_contains_guidance(self) -> None:
        payload = build_rule_prompt_payload(
            FIXTURES / "unsupported_internal.msf",
            error="Unable to recognize input file.",
        )
        self.assertEqual(payload["status"], "unmatched")
        self.assertIn("llm_rule_prompt", payload)
        self.assertEqual(payload["file_name"], "unsupported_internal.msf")

    def test_user_rule_directory_overrides_general_rule_directory(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            general_dir = base / "data" / "software" / "rules"
            user_dir = general_dir / "user"
            general_dir.mkdir(parents=True, exist_ok=True)
            user_dir.mkdir(parents=True, exist_ok=True)
            (general_dir / "diann_local.yaml").write_text(
                "\n".join(
                    [
                        "version: 1",
                        "rules:",
                        "  - input_mode: diann_local",
                        "    source_engine: general_diann",
                        "    identifier_candidates: [Protein.Group]",
                        "    explicit_sample_columns: [Tumor_1, Tumor_2, Normal_1, Normal_2]",
                        "    min_reason_count: 1",
                    ]
                ),
                encoding="utf-8",
            )
            (user_dir / "diann_local.yaml").write_text(
                "\n".join(
                    [
                        "version: 1",
                        "rules:",
                        "  - input_mode: diann_local",
                        "    source_engine: user_diann",
                        "    identifier_candidates: [Protein.Group]",
                        "    explicit_sample_columns: [Tumor_1, Tumor_2, Normal_1, Normal_2]",
                        "    min_reason_count: 1",
                    ]
                ),
                encoding="utf-8",
            )
            registry = load_rule_registry(base_dir=base)
            self.assertEqual(registry["diann_local"].rule.source_engine, "user_diann")
            self.assertEqual(
                Path(registry["diann_local"].path).resolve(),
                (user_dir / "diann_local.yaml").resolve(),
            )

    def test_extra_rule_dir_overrides_default_user_rule_directory(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            user_dir = base / "data" / "software" / "rules" / "user"
            extra_dir = base / "extra_rules"
            user_dir.mkdir(parents=True, exist_ok=True)
            extra_dir.mkdir(parents=True, exist_ok=True)
            (user_dir / "diann_local.yaml").write_text(
                "\n".join(
                    [
                        "version: 1",
                        "rules:",
                        "  - input_mode: diann_local",
                        "    source_engine: user_diann",
                        "    identifier_candidates: [Protein.Group]",
                        "    explicit_sample_columns: [Tumor_1, Tumor_2, Normal_1, Normal_2]",
                        "    min_reason_count: 1",
                    ]
                ),
                encoding="utf-8",
            )
            (extra_dir / "diann_local.yaml").write_text(
                "\n".join(
                    [
                        "version: 1",
                        "rules:",
                        "  - input_mode: diann_local",
                        "    source_engine: extra_diann",
                        "    identifier_candidates: [Protein.Group]",
                        "    explicit_sample_columns: [Tumor_1, Tumor_2, Normal_1, Normal_2]",
                        "    min_reason_count: 1",
                    ]
                ),
                encoding="utf-8",
            )
            registry = load_rule_registry(extra_rule_dirs=[extra_dir], base_dir=base)
            self.assertEqual(registry["diann_local"].rule.source_engine, "extra_diann")
            self.assertEqual(
                Path(registry["diann_local"].path).resolve(),
                (extra_dir / "diann_local.yaml").resolve(),
            )

    def test_default_paths_use_english_software_directory_layout(self) -> None:
        base = ROOT
        self.assertEqual(default_cases_dir(base), ROOT / "data" / "software" / "cases")
        self.assertEqual(default_rules_dir(base), ROOT / "data" / "software" / "rules")
        self.assertEqual(default_user_rules_dir(base), ROOT / "data" / "software" / "rules" / "user")
        self.assertEqual(
            default_rule_dirs(base),
            [
                ROOT / "data" / "software" / "rules",
                ROOT / "data" / "software" / "rules" / "user",
            ],
        )

    def test_builtin_rule_path_uses_package_uri(self) -> None:
        inspection = QualitativeAnalysis.inspect_input(FIXTURES / "diann_report.pg_matrix.tsv")
        self.assertEqual(inspection["rule_source"], "builtin")
        self.assertTrue(inspection["rule_path"].startswith("package://"))

    def test_inspect_input_accepts_base_dir_for_default_rule_lookup(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            rules_dir = base / "data" / "software" / "rules"
            rules_dir.mkdir(parents=True, exist_ok=True)
            (rules_dir / "diann_local.yaml").write_text(
                "\n".join(
                    [
                        "version: 1",
                        "rules:",
                        "  - input_mode: diann_local",
                        "    source_engine: diann_local",
                        "    identifier_candidates: [Protein.Group]",
                        "    explicit_sample_columns: [Tumor_1, Tumor_2, Normal_1, Normal_2]",
                        "    min_reason_count: 1",
                    ]
                ),
                encoding="utf-8",
            )
            inspection = QualitativeAnalysis.inspect_input(
                FIXTURES / "diann_report.pg_matrix.tsv",
                input_mode="diann_local",
                base_dir=base,
            )
            self.assertEqual(inspection["input_mode"], "diann_local")
            self.assertEqual(inspection["rule_source"], "user")
            self.assertEqual(
                Path(inspection["rule_path"]).resolve(),
                (rules_dir / "diann_local.yaml").resolve(),
            )

    def test_repo_text_assets_do_not_reference_legacy_chinese_data_paths(self) -> None:
        targets = [ROOT / "src", ROOT / "tests", ROOT / "docs", ROOT / "README.md"]
        patterns = (
            "data/" + "软" + "件/",
            "/" + "软" + "件/",
            "data/" + "fixtures/",
        )
        for target in targets:
            files = [target] if target.is_file() else target.rglob("*")
            for candidate in files:
                if not candidate.is_file() or candidate.suffix.lower() not in {
                    ".py",
                    ".md",
                    ".yaml",
                    ".yml",
                    ".toml",
                    ".txt",
                }:
                    continue
                if "__pycache__" in candidate.parts:
                    continue
                content = candidate.read_text(encoding="utf-8")
                for pattern in patterns:
                    self.assertNotIn(
                        pattern,
                        content,
                        msg=f"legacy path reference found in {candidate}",
                    )


if __name__ == "__main__":
    unittest.main()
