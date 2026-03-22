from __future__ import annotations

from typing import Any

import pandas as pd

from .config import M01Config
from .schemas import (
    AnalysisMatrixView,
    InitialQCReport,
    PreprocessingDecision,
    ResolvedPreprocessingPlan,
    SoftwareKnowledgeProfile,
    StudyDesignProfile,
)
from .utils import metadata_has_values, metadata_is_placeholder


FILTERING_THRESHOLDS = {
    "none": 0.0,
    "lenient": 0.50,
    "standard": 0.70,
    "strict": 0.85,
}


def infer_study_design(
    analysis_view: AnalysisMatrixView,
    meta: pd.DataFrame | None,
    knowledge_profile: SoftwareKnowledgeProfile,
) -> StudyDesignProfile:
    metadata_available = bool(meta is not None and not meta.empty and not metadata_is_placeholder(meta))
    group_available = metadata_available and metadata_has_values(meta, "group")
    batch_available = metadata_available and metadata_has_values(meta, "batch")
    replicate_summary: dict[str, int] = {}
    rationale: list[str] = []
    if group_available and meta is not None:
        grouped = meta["group"].fillna("").astype(str).str.strip()
        replicate_summary = {
            str(group): int((grouped == group).sum())
            for group in sorted(group for group in grouped.unique().tolist() if group)
        }
    if knowledge_profile.targeted_mode_hint:
        study_design = "targeted_or_small_panel"
        rationale.append(
            f"{knowledge_profile.display_name} is treated as a targeted or small-panel workflow by default."
        )
    elif not metadata_available or not group_available:
        study_design = "exploratory_unlabeled"
        rationale.append("Group-aware design was not established from metadata; using exploratory defaults.")
    elif batch_available and knowledge_profile.supports_batch_summary:
        study_design = "comparative_grouped_with_batch"
        rationale.append("Valid group and batch metadata were detected.")
    else:
        study_design = "comparative_grouped"
        rationale.append("Valid group metadata were detected.")
    if not replicate_summary and group_available:
        rationale.append("Group metadata exist but no non-empty replicate summary could be derived.")
    elif replicate_summary:
        rationale.append(
            "Replicate summary: "
            + ", ".join(f"{group}={count}" for group, count in replicate_summary.items())
        )
    return StudyDesignProfile(
        study_design=study_design,
        metadata_available=metadata_available,
        group_metadata_available=group_available,
        batch_metadata_available=batch_available,
        sample_count=int(len(analysis_view.sample_columns)),
        replicate_summary=replicate_summary,
        rationale=rationale,
        software_hints=list(knowledge_profile.default_study_design_hints),
    )


def _input_semantics(analysis_view: AnalysisMatrixView) -> dict[str, Any]:
    semantics = analysis_view.value_semantics.copy()
    available_flags = [
        flag
        for flag in ("is_decoy", "is_contaminant", "is_reverse")
        if flag in analysis_view.feature_metadata.columns
    ]
    return {
        **semantics,
        "selected_expression_columns": analysis_view.selected_expression_columns,
        "available_flags": available_flags,
    }


def _sample_median_cv(initial_qc: InitialQCReport) -> float:
    sample_medians = pd.Series(initial_qc.distribution_summary.get("sample_medians", {}), dtype=float).dropna()
    if sample_medians.empty:
        return 0.0
    mean_value = float(sample_medians.mean())
    if abs(mean_value) < 1e-9:
        return 0.0
    return float(sample_medians.std(ddof=0) / abs(mean_value))


def _reliable_flags(
    analysis_view: AnalysisMatrixView,
    knowledge_profile: SoftwareKnowledgeProfile,
) -> dict[str, str]:
    available = {
        flag: knowledge_profile.flag_reliability.get(flag, "")
        for flag in ("is_decoy", "is_contaminant", "is_reverse")
        if flag in analysis_view.feature_metadata.columns
    }
    return available


def _default_user_choices(
    study_design: StudyDesignProfile,
    input_semantics: dict[str, Any],
    knowledge_profile: SoftwareKnowledgeProfile,
    initial_qc: InitialQCReport,
) -> dict[str, Any]:
    reliable_flags = _reliable_flags_proxy(input_semantics, knowledge_profile)
    default_filter_flags = [
        flag
        for flag in knowledge_profile.recommended_flags_to_filter_by_default
        if reliable_flags.get(flag)
    ]
    flag_policy = "decoy_only" if "is_decoy" in default_filter_flags else "none"
    normalization_recommended = _normalization_recommended(study_design, input_semantics, initial_qc, knowledge_profile)
    if normalization_recommended and not input_semantics.get("is_normalized", False):
        transform_policy = "log2_and_normalize"
    elif not input_semantics.get("is_logged", False):
        transform_policy = "log2_only"
    else:
        transform_policy = "none"
    filtering_policy = "none"
    if study_design.study_design in {"comparative_grouped", "comparative_grouped_with_batch"} and _can_group_filter(
        study_design,
        knowledge_profile,
    ):
        filtering_policy = "standard"
    batch_policy = "summary_only" if study_design.study_design == "comparative_grouped_with_batch" else "skip"
    return {
        "study_design": study_design.study_design,
        "flag_policy": flag_policy,
        "transform_policy": transform_policy,
        "filtering_policy": filtering_policy,
        "batch_policy": batch_policy,
    }


def _reliable_flags_proxy(input_semantics: dict[str, Any], knowledge_profile: SoftwareKnowledgeProfile) -> dict[str, str]:
    return {
        flag: knowledge_profile.flag_reliability.get(flag, "")
        for flag in input_semantics.get("available_flags", [])
    }


def _can_group_filter(study_design: StudyDesignProfile, knowledge_profile: SoftwareKnowledgeProfile) -> bool:
    if not knowledge_profile.supports_group_filtering:
        return False
    if study_design.study_design not in {"comparative_grouped", "comparative_grouped_with_batch"}:
        return False
    if not study_design.group_metadata_available or not study_design.replicate_summary:
        return False
    return min(study_design.replicate_summary.values()) >= 2


def _normalization_recommended(
    study_design: StudyDesignProfile,
    input_semantics: dict[str, Any],
    initial_qc: InitialQCReport,
    knowledge_profile: SoftwareKnowledgeProfile,
) -> bool:
    if input_semantics.get("is_normalized", False):
        return False
    if study_design.study_design not in {"comparative_grouped", "comparative_grouped_with_batch"}:
        return False
    if knowledge_profile.targeted_mode_hint:
        return False
    return _sample_median_cv(initial_qc) >= 0.02


def _preferred_normalization_method(knowledge_profile: SoftwareKnowledgeProfile) -> str:
    return next(
        (candidate for candidate in knowledge_profile.recommended_normalization_candidates if candidate != "none"),
        "none",
    )


def _wizard_questions(default_choices: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {
            "id": "study_design",
            "label": "Study design",
            "recommended": default_choices["study_design"],
            "options": [
                "exploratory_unlabeled",
                "comparative_grouped",
                "comparative_grouped_with_batch",
                "targeted_or_small_panel",
            ],
        },
        {
            "id": "flag_policy",
            "label": "Flag filtering",
            "recommended": default_choices["flag_policy"],
            "options": ["none", "decoy_only", "all_reliable"],
        },
        {
            "id": "transform_policy",
            "label": "Data transform",
            "recommended": default_choices["transform_policy"],
            "options": ["none", "log2_only", "log2_and_normalize"],
        },
        {
            "id": "filtering_policy",
            "label": "Detection filtering",
            "recommended": default_choices["filtering_policy"],
            "options": ["none", "lenient", "standard", "strict"],
        },
        {
            "id": "batch_policy",
            "label": "Batch handling",
            "recommended": default_choices["batch_policy"],
            "options": ["skip", "summary_only"],
        },
    ]


def build_preprocessing_decision(
    analysis_view: AnalysisMatrixView,
    knowledge_profile: SoftwareKnowledgeProfile,
    initial_qc: InitialQCReport,
    meta: pd.DataFrame | None,
) -> PreprocessingDecision:
    study_design = infer_study_design(analysis_view, meta, knowledge_profile)
    input_semantics = _input_semantics(analysis_view)
    reliable_flags = _reliable_flags(analysis_view, knowledge_profile)
    safe_auto_steps = [
        {
            "step": "missing_value_recognition",
            "status": "auto",
            "reason": "Missing-value token unification is always required before downstream decisions.",
        },
        {
            "step": "reporting_and_provenance",
            "status": "auto",
            "reason": "Processing decisions and provenance must always be recorded.",
        },
    ]
    recommended_steps: list[dict[str, Any]] = []
    blocked_steps: list[dict[str, Any]] = []
    if not input_semantics.get("is_logged", False):
        recommended_steps.append(
            {
                "step": "log2_transform",
                "recommendation": "recommended",
                "reason": "Input values are on a linear scale and benefit from log2 transformation.",
            }
        )
    else:
        blocked_steps.append(
            {
                "step": "log2_transform",
                "reason": "Input values are already log-scaled.",
            }
        )
    if reliable_flags.get("is_decoy"):
        recommended_steps.append(
            {
                "step": "flag_filtering",
                "recommendation": "decoy_only",
                "reason": "Decoy entries are the safest default flag to remove.",
            }
        )
    if _can_group_filter(study_design, knowledge_profile):
        recommended_steps.append(
            {
                "step": "detection_filtering",
                "recommendation": "per_group_standard",
                "reason": "Group-aware filtering is supported and replicate structure is sufficient.",
            }
        )
    else:
        blocked_steps.append(
            {
                "step": "detection_filtering",
                "reason": "Group-aware filtering is unavailable or not appropriate for this study design.",
            }
        )
    if _normalization_recommended(study_design, input_semantics, initial_qc, knowledge_profile):
        recommended_steps.append(
            {
                "step": "normalization",
                "recommendation": [_preferred_normalization_method(knowledge_profile)],
                "reason": "Sample median dispersion in initial QC suggests normalization may improve comparability.",
            }
        )
    elif input_semantics.get("is_normalized", False):
        blocked_steps.append(
            {
                "step": "normalization",
                "reason": "Input values are already annotated as normalized.",
            }
        )
    if study_design.study_design == "comparative_grouped_with_batch" and knowledge_profile.supports_batch_summary:
        recommended_steps.append(
            {
                "step": "batch_summary",
                "recommendation": "summary_only",
                "reason": "Batch metadata are available; summarization is appropriate before any correction.",
            }
        )
    elif not study_design.batch_metadata_available:
        blocked_steps.append(
            {
                "step": "batch_summary",
                "reason": "No batch metadata were provided.",
            }
        )
    default_choices = _default_user_choices(study_design, input_semantics, knowledge_profile, initial_qc)
    rationale = [
        *study_design.rationale,
        *knowledge_profile.common_research_practice_notes,
    ]
    scientific_rationale = [
        *knowledge_profile.risk_notes,
        *([knowledge_profile.normalization_caution] if knowledge_profile.normalization_caution else []),
        *([knowledge_profile.filtering_caution] if knowledge_profile.filtering_caution else []),
    ]
    return PreprocessingDecision(
        study_design=study_design,
        input_semantics=input_semantics,
        safe_auto_steps=safe_auto_steps,
        recommended_steps=recommended_steps,
        blocked_steps=blocked_steps,
        wizard_questions=_wizard_questions(default_choices),
        default_plan=default_choices.copy(),
        rationale=rationale,
        scientific_rationale=scientific_rationale,
    )


def resolve_preprocessing_plan(
    decision: PreprocessingDecision,
    knowledge_profile: SoftwareKnowledgeProfile,
    config: M01Config,
    user_choices: dict[str, Any] | None = None,
) -> ResolvedPreprocessingPlan:
    merged_choices = decision.default_plan.copy()
    if user_choices:
        merged_choices.update({key: value for key, value in user_choices.items() if value not in {None, ""}})
    if config.normalization not in {"", "auto"}:
        merged_choices["transform_policy"] = "none" if config.normalization == "none" else "log2_and_normalize"
    if config.batch_detection == "none":
        merged_choices["batch_policy"] = "skip"
    elif config.batch_detection == "metadata":
        merged_choices["batch_policy"] = "summary_only"

    reliable_flags = _reliable_flags_proxy(decision.input_semantics, knowledge_profile)
    effective_steps: list[dict[str, Any]] = []
    skipped_steps: list[dict[str, Any]] = []

    filter_flags: list[str] = []
    if merged_choices["flag_policy"] == "decoy_only" and "is_decoy" in reliable_flags:
        filter_flags = ["is_decoy"]
        effective_steps.append({"step": "flag_filtering", "status": "enabled", "flags": filter_flags})
    elif merged_choices["flag_policy"] == "all_reliable":
        filter_flags = [
            flag
            for flag, reliability in reliable_flags.items()
            if reliability in {"safe_auto", "recommended"}
        ]
        if filter_flags:
            effective_steps.append({"step": "flag_filtering", "status": "enabled", "flags": filter_flags})
        else:
            skipped_steps.append({"step": "flag_filtering", "reason": "No reliable flags were available."})
    else:
        skipped_steps.append({"step": "flag_filtering", "reason": "Flag filtering was not selected."})

    apply_log = False
    if decision.input_semantics.get("is_logged", False):
        skipped_steps.append({"step": "log2_transform", "reason": "Input values are already log-scaled."})
    elif merged_choices["transform_policy"] in {"log2_only", "log2_and_normalize"}:
        apply_log = True
        effective_steps.append({"step": "log2_transform", "status": "enabled"})
    else:
        skipped_steps.append({"step": "log2_transform", "reason": "Log transform was not selected."})

    filter_mode = "none"
    min_valid_fraction = 0.0
    if merged_choices["filtering_policy"] != "none":
        if decision.study_design.study_design in {"comparative_grouped", "comparative_grouped_with_batch"} and _can_group_filter(
            decision.study_design,
            knowledge_profile,
        ):
            filter_mode = "per_group"
        elif decision.study_design.study_design == "exploratory_unlabeled":
            filter_mode = "global"
        elif decision.study_design.study_design == "targeted_or_small_panel":
            skipped_steps.append(
                {
                    "step": "detection_filtering",
                    "reason": "Strong discovery-style filtering is not recommended for targeted or small-panel designs.",
                }
            )
            filter_mode = "none"
        else:
            filter_mode = "global"
        if filter_mode != "none":
            min_valid_fraction = config.min_valid_fraction if merged_choices["filtering_policy"] == "standard" else FILTERING_THRESHOLDS[
                merged_choices["filtering_policy"]
            ]
            effective_steps.append(
                {
                    "step": "detection_filtering",
                    "status": "enabled",
                    "mode": filter_mode,
                    "min_valid_fraction": min_valid_fraction,
                }
            )
    else:
        skipped_steps.append({"step": "detection_filtering", "reason": "Detection filtering was not selected."})

    normalization = "none"
    if decision.input_semantics.get("is_normalized", False):
        skipped_steps.append({"step": "normalization", "reason": "Input values are already normalized."})
    elif merged_choices["transform_policy"] == "log2_and_normalize":
        normalization = (
            config.normalization
            if config.normalization not in {"", "auto"}
            else _preferred_normalization_method(knowledge_profile)
        )
        if normalization != "none":
            effective_steps.append({"step": "normalization", "status": "enabled", "method": normalization})
        else:
            skipped_steps.append({"step": "normalization", "reason": "Normalization was explicitly disabled."})
    else:
        skipped_steps.append({"step": "normalization", "reason": "Normalization was not selected."})

    batch_detection = "none"
    if merged_choices["batch_policy"] == "summary_only" and decision.study_design.batch_metadata_available and knowledge_profile.supports_batch_summary:
        batch_detection = "metadata"
        effective_steps.append({"step": "batch_summary", "status": "enabled"})
    else:
        skipped_steps.append({"step": "batch_summary", "reason": "Batch summary was not selected or metadata were unavailable."})

    return ResolvedPreprocessingPlan(
        filter_flags=filter_flags,
        min_valid_fraction=min_valid_fraction,
        detection_filter_mode=filter_mode,
        normalization=normalization,
        batch_detection=batch_detection,
        run_preprocessing=True,
        log_transform_strategy="log2" if apply_log else "preserve_input",
        study_design=decision.study_design.study_design,
        user_choices=merged_choices,
        effective_steps=effective_steps,
        skipped_steps_with_reason=skipped_steps,
        scientific_rationale=decision.scientific_rationale,
        source="decision_engine",
        notes=decision.rationale,
        knowledge_version=knowledge_profile.knowledge_version,
    )
