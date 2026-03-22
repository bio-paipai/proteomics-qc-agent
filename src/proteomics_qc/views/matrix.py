from __future__ import annotations

from typing import Any

from ..schemas import AnalysisMatrixView, SoftwareKnowledgeProfile, SoftwareRawBundle


def _detect_value_semantics(
    selected_expression_columns: list[str],
    profile: SoftwareKnowledgeProfile,
    base_semantics: dict[str, Any],
) -> dict[str, Any]:
    lowered = [column.lower() for column in selected_expression_columns]
    scale = str(base_semantics.get("scale", "linear"))
    if any("log2" in column for column in lowered):
        scale = "log2"
    elif any("log10" in column for column in lowered):
        scale = "log10"
    is_normalized = bool(base_semantics.get("is_normalized", False)) or any(
        "normalized" in column for column in lowered
    )
    normalization_label = str(base_semantics.get("normalization_label", ""))
    if not normalization_label and any("normalized" in column for column in lowered):
        normalization_label = "vendor-reported"
    return {
        "abundance_kind": "intensity",
        "scale": scale,
        "is_logged": scale in {"log2", "log10"},
        "is_normalized": is_normalized,
        "normalization_label": normalization_label,
        "missing_value_tokens": [0, "0", "NA", "NaN", ""],
        "recommended_transform": profile.recommended_transform,
    }


def _recommended_preprocessing_profile(profile: SoftwareKnowledgeProfile) -> dict[str, Any]:
    normalization = next(
        (candidate for candidate in profile.recommended_normalization_candidates if candidate != "none"),
        "none",
    )
    return {
        "recommended_filter_flags": profile.recommended_flags_to_filter_by_default,
        "recommended_transform": profile.recommended_transform,
        "recommended_normalization": normalization,
        "recommended_normalization_candidates": profile.recommended_normalization_candidates,
        "risk_notes": profile.risk_notes,
        "default_study_design_hints": profile.default_study_design_hints,
        "normalization_caution": profile.normalization_caution,
        "filtering_caution": profile.filtering_caution,
        "supports_group_filtering": profile.supports_group_filtering,
        "supports_batch_summary": profile.supports_batch_summary,
        "targeted_mode_hint": profile.targeted_mode_hint,
    }


def build_analysis_view(
    raw_bundle: SoftwareRawBundle,
    knowledge_profile: SoftwareKnowledgeProfile,
    selection: dict[str, Any] | None = None,
) -> AnalysisMatrixView:
    selection = selection or {}
    selected_expression_columns = selection.get("expression_columns") or raw_bundle.expression_column_candidates
    matrix = raw_bundle.assay_candidates[selected_expression_columns].copy()
    sample_metadata = raw_bundle.sample_metadata.loc[selected_expression_columns].copy()
    sample_metadata["sample_id"] = selected_expression_columns
    sample_metadata["source_sample_column"] = selected_expression_columns
    derivation_report = {
        "knowledge_version": knowledge_profile.knowledge_version,
        "selected_expression_columns": selected_expression_columns,
        "selection_source": selection.get("selection_source", "knowledge_default"),
        "recommended_feature_fields": knowledge_profile.recommended_feature_fields,
        "field_mappings": {
            "identifier": "source_identifier",
            "gene_symbol": "gene_symbol",
            "description": "description",
            "protein_group": "protein_group",
            "sample_columns": ", ".join(selected_expression_columns),
        },
    }
    return AnalysisMatrixView(
        software_id=raw_bundle.software_id,
        display_name=raw_bundle.display_name,
        source_engine=raw_bundle.source_engine,
        expression_matrix=matrix,
        feature_metadata=raw_bundle.feature_metadata.copy(),
        sample_metadata=sample_metadata,
        selected_expression_columns=selected_expression_columns,
        value_semantics=_detect_value_semantics(
            selected_expression_columns,
            knowledge_profile,
            raw_bundle.value_semantics,
        ),
        recommended_preprocessing_profile=_recommended_preprocessing_profile(knowledge_profile),
        derivation_report=derivation_report,
        provenance={
            **raw_bundle.provenance,
            "analysis_view_selected_expression_columns": selected_expression_columns,
        },
        knowledge_version=knowledge_profile.knowledge_version,
    )
