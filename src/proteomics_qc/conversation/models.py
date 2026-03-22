from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..utils import json_safe_dict


@dataclass
class WorkflowIntent:
    name: str
    confidence: float
    message: str
    parameters: dict[str, Any] = field(default_factory=dict)
    reasons: list[str] = field(default_factory=list)
    needs_clarification: bool = False
    clarification_prompt: str = ""
    requires_confirmation: bool = False
    confirmation_reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "confidence": self.confidence,
            "message": self.message,
            "parameters": json_safe_dict(self.parameters),
            "reasons": self.reasons,
            "needs_clarification": self.needs_clarification,
            "clarification_prompt": self.clarification_prompt,
            "requires_confirmation": self.requires_confirmation,
            "confirmation_reason": self.confirmation_reason,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "WorkflowIntent":
        return cls(
            name=str(payload.get("name", "unknown")),
            confidence=float(payload.get("confidence", 0.0)),
            message=str(payload.get("message", "")),
            parameters=dict(payload.get("parameters", {})),
            reasons=list(payload.get("reasons", [])),
            needs_clarification=bool(payload.get("needs_clarification", False)),
            clarification_prompt=str(payload.get("clarification_prompt", "")),
            requires_confirmation=bool(payload.get("requires_confirmation", False)),
            confirmation_reason=str(payload.get("confirmation_reason", "")),
        )


@dataclass
class WorkspaceManifest:
    workspace_path: str
    input_candidates: list[dict[str, Any]] = field(default_factory=list)
    metadata_candidates: list[str] = field(default_factory=list)
    existing_reports: list[str] = field(default_factory=list)
    recommended_input_path: str = ""
    recommended_meta_path: str = ""
    warnings: list[str] = field(default_factory=list)
    clarification_needed: bool = False
    tied_input_candidates: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "workspace_path": self.workspace_path,
            "input_candidates": [json_safe_dict(item) for item in self.input_candidates],
            "metadata_candidates": self.metadata_candidates,
            "existing_reports": self.existing_reports,
            "recommended_input_path": self.recommended_input_path,
            "recommended_meta_path": self.recommended_meta_path,
            "warnings": self.warnings,
            "clarification_needed": self.clarification_needed,
            "tied_input_candidates": self.tied_input_candidates,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "WorkspaceManifest":
        return cls(
            workspace_path=str(payload.get("workspace_path", "")),
            input_candidates=list(payload.get("input_candidates", [])),
            metadata_candidates=[str(item) for item in payload.get("metadata_candidates", [])],
            existing_reports=[str(item) for item in payload.get("existing_reports", [])],
            recommended_input_path=str(payload.get("recommended_input_path", "")),
            recommended_meta_path=str(payload.get("recommended_meta_path", "")),
            warnings=[str(item) for item in payload.get("warnings", [])],
            clarification_needed=bool(payload.get("clarification_needed", False)),
            tied_input_candidates=[str(item) for item in payload.get("tied_input_candidates", [])],
        )


@dataclass
class ConversationState:
    output_dir: str
    session_path: str = ""
    workspace_path: str = ""
    input_path: str = ""
    meta_path: str = ""
    input_mode: str = "auto"
    output_mode: str = "default"
    normalization: str = "auto"
    min_valid_fraction: float = 0.70
    last_intent: str = ""
    last_recognized_software: str = ""
    last_artifacts: dict[str, Any] = field(default_factory=dict)
    last_report_path: str = ""
    last_report_type: str = ""
    last_warnings: list[str] = field(default_factory=list)
    last_suggestions: list[str] = field(default_factory=list)
    pending_confirmation: dict[str, Any] = field(default_factory=dict)
    workspace_manifest: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "output_dir": self.output_dir,
            "session_path": self.session_path,
            "workspace_path": self.workspace_path,
            "input_path": self.input_path,
            "meta_path": self.meta_path,
            "input_mode": self.input_mode,
            "output_mode": self.output_mode,
            "normalization": self.normalization,
            "min_valid_fraction": self.min_valid_fraction,
            "last_intent": self.last_intent,
            "last_recognized_software": self.last_recognized_software,
            "last_artifacts": json_safe_dict(self.last_artifacts),
            "last_report_path": self.last_report_path,
            "last_report_type": self.last_report_type,
            "last_warnings": self.last_warnings,
            "last_suggestions": self.last_suggestions,
            "pending_confirmation": json_safe_dict(self.pending_confirmation),
            "workspace_manifest": json_safe_dict(self.workspace_manifest),
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "ConversationState":
        return cls(
            output_dir=str(payload.get("output_dir", "./output")),
            session_path=str(payload.get("session_path", "")),
            workspace_path=str(payload.get("workspace_path", "")),
            input_path=str(payload.get("input_path", "")),
            meta_path=str(payload.get("meta_path", "")),
            input_mode=str(payload.get("input_mode", "auto")),
            output_mode=str(payload.get("output_mode", "default")),
            normalization=str(payload.get("normalization", "auto")),
            min_valid_fraction=float(payload.get("min_valid_fraction", 0.70)),
            last_intent=str(payload.get("last_intent", "")),
            last_recognized_software=str(payload.get("last_recognized_software", "")),
            last_artifacts=dict(payload.get("last_artifacts", {})),
            last_report_path=str(payload.get("last_report_path", "")),
            last_report_type=str(payload.get("last_report_type", "")),
            last_warnings=[str(item) for item in payload.get("last_warnings", [])],
            last_suggestions=[str(item) for item in payload.get("last_suggestions", [])],
            pending_confirmation=dict(payload.get("pending_confirmation", {})),
            workspace_manifest=dict(payload.get("workspace_manifest", {})),
        )


@dataclass
class WorkflowResult:
    assistant_message: str
    status: str
    intent: str
    resolved_inputs: dict[str, Any]
    actions_run: list[str]
    artifacts: dict[str, Any]
    warnings: list[str]
    needs_clarification: bool
    needs_confirmation: bool
    next_suggestions: list[str]
    session_path: str
    workspace_manifest: dict[str, Any] | None = None
    rule_prompt_payload: dict[str, Any] | None = None
    report_summary: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        payload = {
            "assistant_message": self.assistant_message,
            "status": self.status,
            "intent": self.intent,
            "resolved_inputs": json_safe_dict(self.resolved_inputs),
            "actions_run": self.actions_run,
            "artifacts": json_safe_dict(self.artifacts),
            "warnings": self.warnings,
            "needs_clarification": self.needs_clarification,
            "needs_confirmation": self.needs_confirmation,
            "next_suggestions": self.next_suggestions,
            "session_path": self.session_path,
        }
        if self.workspace_manifest is not None:
            payload["workspace_manifest"] = json_safe_dict(self.workspace_manifest)
        if self.rule_prompt_payload is not None:
            payload["rule_prompt_payload"] = json_safe_dict(self.rule_prompt_payload)
        if self.report_summary is not None:
            payload["report_summary"] = json_safe_dict(self.report_summary)
        return payload
