from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from .adapters import inspect_input, parse_input
from .config import M01Config
from .extraction import extract_raw_bundle
from .exporters import export_user_facing_results
from .knowledge import load_knowledge_profile
from .plots import (
    plot_cumulative_identification,
    plot_dynamic_range,
    plot_identification_barplot,
    plot_preprocessing_qc_compare,
    plot_venn_upset,
)
from .preprocessing_decision import build_preprocessing_decision, resolve_preprocessing_plan
from .preprocessing import load_meta, run_preprocessing_view
from .qc import run_initial_qc
from .recognition import classify_input
from .reporting import generate_qc_interpretation, save_preprocessing_report, save_tables, utc_timestamp
from .schemas import (
    AnalysisMatrixView,
    CanonicalProteinMatrix,
    FinalAnalysisReport,
    PreprocessingPlan,
    SoftwareRawBundle,
)
from .stats import compute_identification_stats, compute_overlap_stats
from .utils import mark_placeholder_metadata, write_json
from .views import build_analysis_view


def _aligned_metadata(canonical: CanonicalProteinMatrix, meta: pd.DataFrame) -> pd.DataFrame:
    return canonical.sample_metadata.loc[meta.index.astype(str)].copy()


def _default_meta_from_view(view: AnalysisMatrixView) -> pd.DataFrame:
    meta = view.sample_metadata.copy()
    meta.index = meta["sample_id"].astype(str)
    if "group" not in meta.columns:
        meta["group"] = ""
    return mark_placeholder_metadata(meta, True)


def _supported_for_full_pipeline(software_id: str) -> bool:
    return software_id in {
        "diann",
        "maxquant",
        "fragpipe",
        "mascot",
        "peaks",
        "proteomediscoverer",
        "spectronaut",
        "skyline",
        "canonical",
    }


def _results_frame_with_feature_id(frame: pd.DataFrame) -> pd.DataFrame:
    result = frame.copy()
    result.insert(0, "feature_id", result.index.astype(str))
    return result


class QualitativeAnalysis:
    """Main entry point for proteomics preprocessing and M01 qualitative QC."""

    def __init__(
        self,
        raw_bundle: SoftwareRawBundle,
        analysis_view: AnalysisMatrixView,
        knowledge_profile: SoftwareKnowledgeProfile,
        meta: pd.DataFrame,
        config: M01Config | None = None,
        input_path: str | Path | None = None,
        classification: dict | None = None,
    ) -> None:
        self.config = config or M01Config()
        self.input_path = Path(input_path) if input_path else None
        self.classification = classification or {}
        self.knowledge_profile = knowledge_profile
        self.raw_bundle = raw_bundle
        self.analysis_view = analysis_view
        self.canonical = analysis_view.to_canonical()
        self.meta = meta.copy()
        self.groups = [group for group in self.meta["group"].astype(str).unique().tolist() if group]
        self.initial_qc = run_initial_qc(self.analysis_view, self.knowledge_profile, self.meta)
        self.preprocessing_decision = build_preprocessing_decision(
            self.analysis_view,
            self.knowledge_profile,
            self.initial_qc,
            self.meta,
        )
        self.preprocessing_plan: PreprocessingPlan = resolve_preprocessing_plan(
            self.preprocessing_decision,
            self.knowledge_profile,
            self.config,
            user_choices=self.config.preprocessing_choice_overrides,
        )
        self.preprocessing_decision.default_plan = self.preprocessing_plan.to_dict()
        self.study_design = self.preprocessing_decision.study_design
        self.preprocessing = run_preprocessing_view(
            self.analysis_view,
            self.meta,
            self.preprocessing_plan,
            self.config,
        )
        self.working_matrix = self.preprocessing.working_matrix
        self.preprocessed_matrix = self.preprocessing.preprocessed_matrix
        self.matrix_filtered = self.preprocessing.analysis_matrix

    @classmethod
    def from_raw(
        cls,
        input_path: str | Path,
        meta_path: str | Path | None,
        config: M01Config | None = None,
    ) -> "QualitativeAnalysis":
        config = config or M01Config()
        configured_mode = config.input_mode or "auto"
        classification = classify_input(input_path) if configured_mode == "auto" else None
        software_id = configured_mode
        if classification is not None:
            if classification.decision != "matched" or not _supported_for_full_pipeline(
                classification.recommended_input_mode or classification.predicted_software
            ):
                raise ValueError(
                    "Input was recognized but is not ready for the full pipeline: "
                    f"{classification.predicted_software}"
                )
            software_id = classification.recommended_input_mode or classification.predicted_software
        knowledge_profile = load_knowledge_profile(software_id)
        raw_bundle = extract_raw_bundle(input_path, software_id, knowledge_profile)
        analysis_view = build_analysis_view(raw_bundle, knowledge_profile)
        if meta_path is None:
            meta = _default_meta_from_view(analysis_view)
        else:
            meta = load_meta(meta_path)
            canonical = analysis_view.to_canonical()
            canonical.attach_external_sample_metadata(meta)
            analysis_view.expression_matrix = canonical.assay_matrix.copy()
            analysis_view.sample_metadata = canonical.sample_metadata.copy()
            meta = _aligned_metadata(canonical, meta)
            meta = mark_placeholder_metadata(meta, False)
        return cls(
            raw_bundle=raw_bundle,
            analysis_view=analysis_view,
            knowledge_profile=knowledge_profile,
            meta=meta,
            config=config,
            input_path=input_path,
            classification=classification.to_dict() if classification else {},
        )

    @classmethod
    def from_canonical(
        cls,
        matrix_path: str | Path,
        meta_path: str | Path | None,
        config: M01Config | None = None,
    ) -> "QualitativeAnalysis":
        config = config or M01Config()
        config.input_mode = "canonical"
        canonical = parse_input(matrix_path, input_mode="canonical", rule_dirs=list(config.rule_search_paths))
        knowledge_profile = load_knowledge_profile(canonical.source_engine)
        raw_bundle = extract_raw_bundle(matrix_path, "canonical", knowledge_profile)
        analysis_view = build_analysis_view(raw_bundle, knowledge_profile)
        if meta_path is None:
            meta = _default_meta_from_view(analysis_view)
        else:
            meta = load_meta(meta_path)
            canonical.attach_external_sample_metadata(meta)
            analysis_view.expression_matrix = canonical.assay_matrix.copy()
            analysis_view.sample_metadata = canonical.sample_metadata.copy()
            meta = _aligned_metadata(canonical, meta)
            meta = mark_placeholder_metadata(meta, False)
        return cls(
            raw_bundle=raw_bundle,
            analysis_view=analysis_view,
            knowledge_profile=knowledge_profile,
            meta=meta,
            config=config,
            input_path=matrix_path,
            classification={"predicted_software": canonical.source_engine, "decision": "matched"},
        )

    @staticmethod
    def inspect_input(
        input_path: str | Path,
        input_mode: str = "auto",
        rule_dirs: list[str | Path] | None = None,
        base_dir: str | Path | None = None,
        ) -> dict:
        return inspect_input(input_path, input_mode=input_mode, rule_dirs=rule_dirs, base_dir=base_dir).to_dict()

    @staticmethod
    def classify_input(input_path: str | Path) -> dict:
        return classify_input(input_path).to_dict()

    def _setup_output_dirs(self) -> None:
        for name in ["results", "figures", "reports", "logs"]:
            (self.config.output_path() / name).mkdir(parents=True, exist_ok=True)
        if self.config.write_audit_outputs():
            for name in ["intermediate", "tables"]:
                (self.config.output_path() / name).mkdir(parents=True, exist_ok=True)

    def _write_canonical_outputs(self) -> Path | None:
        if not self.config.write_audit_outputs():
            return None
        intermediate_dir = self.config.output_path() / "intermediate"
        package_dir = intermediate_dir / "canonical_package"
        self.canonical.save_package(package_dir)
        return package_dir

    def _write_new_pipeline_outputs(self) -> None:
        if not self.config.write_audit_outputs():
            return
        intermediate_dir = self.config.output_path() / "intermediate"
        write_json(intermediate_dir / "raw_bundle_summary.json", self.raw_bundle.to_dict())
        write_json(intermediate_dir / "analysis_view_summary.json", self.analysis_view.to_dict())
        write_json(self.config.output_path() / "reports" / "M00_initial_qc.json", self.initial_qc.to_dict())

    def _analysis_feature_metadata(self) -> pd.DataFrame:
        metadata = self.canonical.feature_metadata.loc[self.matrix_filtered.index].copy()
        metadata.index = metadata.index.astype(str)
        if "feature_id" not in metadata.columns:
            metadata.insert(0, "feature_id", metadata.index)
        return metadata.reset_index(drop=True)

    def _analysis_sample_metadata(self) -> pd.DataFrame:
        metadata = self.meta.copy()
        if "sample_id" not in metadata.columns:
            metadata.insert(0, "sample_id", metadata.index.astype(str))
        desired = [sample for sample in self.matrix_filtered.columns if sample in metadata["sample_id"].astype(str).tolist()]
        if desired:
            metadata = metadata.set_index(metadata["sample_id"].astype(str)).loc[desired].reset_index(drop=True)
        return metadata

    def _write_user_facing_outputs(self) -> dict[str, str]:
        return export_user_facing_results(
            software_id=self.raw_bundle.software_id,
            analysis_matrix=self.matrix_filtered,
            feature_metadata=self._analysis_feature_metadata(),
            sample_metadata=self._analysis_sample_metadata(),
            output_dir=self.config.output_path() / "results",
        )

    def _write_preprocessing_outputs(self, canonical_package_path: Path | None) -> dict[str, str]:
        output_paths = self._write_user_facing_outputs()
        report_payload: dict[str, Any] = {
            "input_engine": self.canonical.source_engine,
            "software_id": self.raw_bundle.software_id,
            "knowledge_profile": self.knowledge_profile.to_dict(),
            "study_design": self.study_design.to_dict(),
            "input_semantics": self.preprocessing_decision.input_semantics,
            "initial_qc": self.initial_qc.to_dict(),
            "preprocessing_decision": self.preprocessing_decision.to_dict(),
            "user_choices": self.preprocessing_plan.user_choices,
            "effective_plan": self.preprocessing_plan.to_dict(),
            "preprocessing_plan": self.preprocessing_plan.to_dict(),
            "effective_steps": self.preprocessing.effective_steps,
            "skipped_steps": self.preprocessing.skipped_steps,
            "scientific_rationale": self.preprocessing_plan.scientific_rationale,
            "preprocessing_summary": self.preprocessing.preprocessing_summary,
            "normalization_summary": self.preprocessing.normalization_summary,
            "batch_detection_summary": self.preprocessing.batch_detection_summary,
            "sample_mapping": self.preprocessing.sample_mapping,
            "output_files": output_paths,
        }
        if canonical_package_path is not None:
            report_payload["canonical_package_path"] = str(canonical_package_path)
            report_payload["canonical_provenance"] = self.canonical.provenance
        if self.config.write_audit_outputs() and self.config.preprocessed_matrix_out:
            _results_frame_with_feature_id(self.preprocessed_matrix).to_csv(
                self.config.output_path() / "intermediate" / "M01_preprocessed_matrix.csv",
                index=False,
            )
        if self.config.write_audit_outputs():
            plot_preprocessing_qc_compare(
                before_matrix=self.working_matrix,
                after_matrix=self.preprocessed_matrix,
                config=self.config,
                output_path=str(self.config.output_path() / "figures" / "M01_preprocessing_qc_compare"),
            )
        save_preprocessing_report(self.config.output_path(), report_payload, filename="preprocessing_report.json")
        if self.config.write_audit_outputs():
            save_preprocessing_report(
                self.config.output_path(),
                report_payload,
                filename="M01_preprocessing_report.json",
            )
        return output_paths

    def _save_intermediate_outputs(self) -> tuple[Path | None, dict[str, str]]:
        self._setup_output_dirs()
        self.initial_qc = run_initial_qc(
            self.analysis_view,
            self.knowledge_profile,
            self.meta,
            config=self.config,
            output_dir=self.config.output_path() / "figures",
        )
        package_dir = self._write_canonical_outputs()
        self._write_new_pipeline_outputs()
        output_paths = self._write_preprocessing_outputs(package_dir)
        return package_dir, output_paths

    def input_summary(self) -> dict:
        return {
            "software_id": self.raw_bundle.software_id,
            "total_proteins": int(self.matrix_filtered.shape[0]),
            "total_samples": int(self.meta.shape[0]),
            "groups": self.groups,
            "samples_per_group": {
                str(group): int(len(group_meta))
                for group, group_meta in self.meta.groupby("group")
            },
        }

    def run_preprocess_only(self) -> dict:
        package_dir, output_paths = self._save_intermediate_outputs()
        if self.config.write_audit_outputs() and not self.preprocessing.batch_stats.empty:
            self.preprocessing.batch_stats.to_csv(
                self.config.output_path() / "tables" / "M01_batch_qc_stats.csv",
                index=False,
            )
        return {
            "input_engine": self.canonical.source_engine,
            "software_id": self.raw_bundle.software_id,
            "knowledge_profile": self.knowledge_profile.to_dict(),
            "study_design": self.study_design.to_dict(),
            "input_semantics": self.preprocessing_decision.input_semantics,
            "initial_qc": self.initial_qc.to_dict(),
            "preprocessing_decision": self.preprocessing_decision.to_dict(),
            "user_choices": self.preprocessing_plan.user_choices,
            "effective_plan": self.preprocessing_plan.to_dict(),
            "preprocessing_plan": self.preprocessing_plan.to_dict(),
            "effective_steps": self.preprocessing.effective_steps,
            "skipped_steps": self.preprocessing.skipped_steps,
            "scientific_rationale": self.preprocessing_plan.scientific_rationale,
            "preprocessing_summary": self.preprocessing.preprocessing_summary,
            "normalization_summary": self.preprocessing.normalization_summary,
            "batch_detection_summary": self.preprocessing.batch_detection_summary,
            "output_dir": str(self.config.output_path()),
            "output_files": output_paths,
            "canonical_package_path": str(package_dir) if package_dir is not None else "",
        }

    def run_m01a(self) -> dict:
        self._setup_output_dirs()
        stats = compute_identification_stats(
            self.matrix_filtered,
            self.meta,
            outlier_threshold=self.config.outlier_threshold,
        )
        plot_identification_barplot(
            id_counts=self.matrix_filtered.notna().sum(axis=0),
            meta=self.meta,
            stats=stats,
            config=self.config,
            output_path=str(self.config.output_path() / "figures" / "M01A_identification_barplot"),
        )
        return stats

    def run_m01b(self) -> dict:
        self._setup_output_dirs()
        return plot_dynamic_range(
            self.matrix_filtered,
            config=self.config,
            output_path=str(self.config.output_path() / "figures" / "M01B_dynamic_range"),
        )

    def run_m01c(self) -> dict:
        self._setup_output_dirs()
        return plot_cumulative_identification(
            self.matrix_filtered,
            config=self.config,
            output_path=str(self.config.output_path() / "figures" / "M01C_cumulative_identification"),
        )

    def run_m01d(self) -> dict:
        self._setup_output_dirs()
        overlap_stats = compute_overlap_stats(
            self.matrix_filtered,
            self.meta,
            min_valid_fraction=self.config.min_valid_fraction,
        )
        plot_summary = plot_venn_upset(
            overlap_stats,
            config=self.config,
            output_path=str(self.config.output_path() / "figures" / "M01D_venn_upset"),
        )
        return {
            **{key: value for key, value in overlap_stats.items() if key != "group_sets"},
            **plot_summary,
        }

    def run_all(self) -> FinalAnalysisReport:
        package_dir, output_paths = self._save_intermediate_outputs()
        identification = self.run_m01a()
        dynamic_range = self.run_m01b()
        cumulative = self.run_m01c()
        overlap = self.run_m01d()
        if self.config.write_audit_outputs():
            save_tables(
                self.config.output_path(),
                identification_stats=identification,
                overlap_stats=overlap,
                batch_stats=self.preprocessing.batch_stats,
            )
        report = FinalAnalysisReport(
            input_engine=self.canonical.source_engine,
            software_id=self.raw_bundle.software_id,
            knowledge_profile=self.knowledge_profile.to_dict(),
            initial_qc=self.initial_qc.to_dict(),
            study_design=self.study_design.to_dict(),
            input_semantics=self.preprocessing_decision.input_semantics,
            preprocessing_decision=self.preprocessing_decision.to_dict(),
            user_choices=self.preprocessing_plan.user_choices,
            effective_plan=self.preprocessing_plan.to_dict(),
            preprocessing_plan=self.preprocessing_plan.to_dict(),
            effective_steps=self.preprocessing.effective_steps,
            skipped_steps=self.preprocessing.skipped_steps,
            scientific_rationale=self.preprocessing_plan.scientific_rationale,
            input_summary=self.input_summary(),
            preprocessing_summary=self.preprocessing.preprocessing_summary,
            normalization_summary=self.preprocessing.normalization_summary,
            batch_detection_summary=self.preprocessing.batch_detection_summary,
            identification_stats=identification,
            dynamic_range=dynamic_range,
            cumulative=cumulative,
            overlap=overlap,
            llm_interpretation="",
            timestamp=utc_timestamp(),
        )
        report.llm_interpretation = generate_qc_interpretation(report)
        report_payload = report.to_dict()
        report_payload["output_files"] = output_paths
        if package_dir is not None:
            report_payload["canonical_package_path"] = str(package_dir)
        write_json(self.config.output_path() / "reports" / "analysis_report.json", report_payload)
        if self.config.write_audit_outputs():
            report.save(self.config.output_path() / "reports" / "M01_qc_report.json")
        return report
