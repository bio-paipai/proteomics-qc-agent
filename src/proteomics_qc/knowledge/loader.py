from __future__ import annotations

from importlib import resources
from typing import Any

import yaml  # type: ignore[import-untyped]

from ..schemas import SoftwareKnowledgeProfile


def _software_package():
    return resources.files("proteomics_qc.knowledge.software")


def _profile_names() -> list[str]:
    package = _software_package()
    return sorted(
        resource.name.rsplit(".", 1)[0]
        for resource in package.iterdir()
        if resource.is_file() and resource.name.endswith((".yaml", ".yml"))
    )


def list_knowledge_profiles() -> list[str]:
    return _profile_names()


def _load_document(name: str) -> dict[str, Any]:
    resource = _software_package() / f"{name}.yaml"
    if not resource.is_file():
        raise FileNotFoundError(name)
    with resource.open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}


def _profile_from_mapping(payload: dict[str, Any]) -> SoftwareKnowledgeProfile:
    return SoftwareKnowledgeProfile(
        software_id=str(payload["software_id"]),
        display_name=str(payload.get("display_name") or payload["software_id"]),
        knowledge_version=str(payload.get("knowledge_version", "1.0")),
        software_version_scope=str(payload.get("software_version_scope", "")),
        evidence_level=str(payload.get("evidence_level", "curated_internal")),
        last_reviewed=str(payload.get("last_reviewed", "")),
        source_summary=str(payload.get("source_summary", "")),
        sources=[
            {
                "type": str(item.get("type", "")),
                "title": str(item.get("title", "")),
                "path": str(item.get("path", "")),
                "notes": str(item.get("notes", "")),
            }
            for item in payload.get("sources", []) or []
        ],
        external_sources=[
            {
                "type": str(item.get("type", "")),
                "title": str(item.get("title", "")),
                "url": str(item.get("url", "")),
                "notes": str(item.get("notes", "")),
            }
            for item in payload.get("external_sources", []) or []
        ],
        preferred_expression_columns=[str(item) for item in payload.get("preferred_expression_columns", [])],
        fallback_expression_columns=[str(item) for item in payload.get("fallback_expression_columns", [])],
        recommended_feature_fields=[str(item) for item in payload.get("recommended_feature_fields", [])],
        recommended_flags_to_mark=[str(item) for item in payload.get("recommended_flags_to_mark", [])],
        recommended_flags_to_filter_by_default=[
            str(item) for item in payload.get("recommended_flags_to_filter_by_default", [])
        ],
        recommended_transform=str(payload.get("recommended_transform", "auto")),
        recommended_normalization_candidates=[
            str(item) for item in payload.get("recommended_normalization_candidates", [])
        ],
        risk_notes=[str(item) for item in payload.get("risk_notes", [])],
        common_research_practice_notes=[
            str(item) for item in payload.get("common_research_practice_notes", [])
        ],
        column_hints={
            str(key): [str(item) for item in value or []]
            for key, value in (payload.get("column_hints", {}) or {}).items()
        },
        sample_prefixes=[str(item) for item in payload.get("sample_prefixes", [])],
        default_support_level=str(payload.get("default_support_level", "recognized")),
        default_study_design_hints=[str(item) for item in payload.get("default_study_design_hints", [])],
        flag_reliability={
            str(key): str(value)
            for key, value in (payload.get("flag_reliability", {}) or {}).items()
        },
        normalization_caution=str(payload.get("normalization_caution", "")),
        filtering_caution=str(payload.get("filtering_caution", "")),
        supports_group_filtering=bool(payload.get("supports_group_filtering", True)),
        supports_batch_summary=bool(payload.get("supports_batch_summary", True)),
        targeted_mode_hint=bool(payload.get("targeted_mode_hint", False)),
    )


def load_knowledge_profile(software_id: str) -> SoftwareKnowledgeProfile:
    normalized = (software_id or "other").strip().lower().replace(" ", "")
    aliases = {
        "pd": "proteomediscoverer",
        "proteomediscoverer": "proteomediscoverer",
        "proteome_discoverer": "proteomediscoverer",
        "maxquant": "maxquant",
        "diann": "diann",
        "fragpipe": "fragpipe",
        "mascot": "mascot",
        "peaks": "peaks",
        "spectronaut": "spectronaut",
        "skyline": "skyline",
        "other": "other",
        "canonical": "other",
    }
    target = aliases.get(normalized, normalized)
    try:
        return _profile_from_mapping(_load_document(target))
    except FileNotFoundError:
        return _profile_from_mapping(_load_document("other"))
