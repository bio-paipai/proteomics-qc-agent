"""Proteomics QC Agent public API."""

from .adapters import BaseSearchResultAdapter, inspect_input
from .config import M01Config
from .conversation import (
    ConversationState,
    WorkflowIntent,
    WorkflowResult,
    WorkspaceManifest,
    build_workspace_manifest,
    get_conversation_state,
    inspect_workspace_manifest,
    run_conversation_turn,
)
from .core import QualitativeAnalysis
from .extraction import extract_raw_bundle
from .knowledge import list_knowledge_profiles, load_knowledge_profile
from .preprocessing_decision import (
    build_preprocessing_decision,
    infer_study_design,
    resolve_preprocessing_plan,
)
from .recognition import InputRecognitionResult, RecognitionCandidate, classify_input
from .rules import build_rule_prompt_payload, list_supported_input_modes
from .schemas import (
    AnalysisMatrixView,
    CanonicalProteinMatrix,
    FinalAnalysisReport,
    InitialQCReport,
    PreprocessingDecision,
    PreprocessingPlan,
    ResolvedPreprocessingPlan,
    SoftwareKnowledgeProfile,
    SoftwareRawBundle,
    StudyDesignProfile,
)
from .views import build_analysis_view

__all__ = [
    "AnalysisMatrixView",
    "BaseSearchResultAdapter",
    "CanonicalProteinMatrix",
    "ConversationState",
    "FinalAnalysisReport",
    "InitialQCReport",
    "InputRecognitionResult",
    "M01Config",
    "PreprocessingDecision",
    "PreprocessingPlan",
    "QualitativeAnalysis",
    "RecognitionCandidate",
    "ResolvedPreprocessingPlan",
    "SoftwareKnowledgeProfile",
    "SoftwareRawBundle",
    "StudyDesignProfile",
    "WorkflowIntent",
    "WorkflowResult",
    "WorkspaceManifest",
    "build_workspace_manifest",
    "build_analysis_view",
    "build_preprocessing_decision",
    "build_rule_prompt_payload",
    "classify_input",
    "extract_raw_bundle",
    "get_conversation_state",
    "infer_study_design",
    "inspect_workspace_manifest",
    "inspect_input",
    "list_knowledge_profiles",
    "list_supported_input_modes",
    "load_knowledge_profile",
    "resolve_preprocessing_plan",
    "run_conversation_turn",
]

__version__ = "0.1.0"
