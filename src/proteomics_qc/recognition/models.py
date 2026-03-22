from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class RecognitionCandidate:
    software_id: str
    display_name: str
    score: float
    confidence: float
    reasons: list[str]
    parser_supported: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "software_id": self.software_id,
            "display_name": self.display_name,
            "score": self.score,
            "confidence": self.confidence,
            "reasons": self.reasons,
            "parser_supported": self.parser_supported,
        }


@dataclass
class InputRecognitionResult:
    decision: str
    predicted_software: str
    display_name: str
    confidence: float
    parser_supported: bool
    candidates: list[RecognitionCandidate]
    reasons: list[str]
    file_name: str
    suffix: str
    sample_column_candidates: list[str]
    columns: list[str]
    read_options: dict[str, Any] = field(default_factory=dict)
    requires_user_confirmation: bool = False
    llm_handoff_prompt: str = ""
    recommended_input_mode: str = ""
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "decision": self.decision,
            "predicted_software": self.predicted_software,
            "display_name": self.display_name,
            "confidence": self.confidence,
            "parser_supported": self.parser_supported,
            "candidates": [candidate.to_dict() for candidate in self.candidates],
            "reasons": self.reasons,
            "file_name": self.file_name,
            "suffix": self.suffix,
            "sample_column_candidates": self.sample_column_candidates,
            "columns": self.columns,
            "read_options": self.read_options,
            "requires_user_confirmation": self.requires_user_confirmation,
            "llm_handoff_prompt": self.llm_handoff_prompt,
            "recommended_input_mode": self.recommended_input_mode,
            "notes": self.notes,
        }


@dataclass(frozen=True)
class SoftwareSignature:
    software_id: str
    display_name: str
    parser_supported: bool = False
    filename_hints: tuple[str, ...] = ()
    strong_column_groups: tuple[tuple[str, ...], ...] = ()
    optional_column_groups: tuple[tuple[str, ...], ...] = ()
    negative_column_groups: tuple[tuple[str, ...], ...] = ()
    sample_prefixes: tuple[str, ...] = ()
    min_strong_matches: int = 1
    min_numeric_columns: int = 2
    notes: tuple[str, ...] = ()
