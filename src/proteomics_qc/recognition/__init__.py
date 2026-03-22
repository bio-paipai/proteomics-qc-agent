"""Software recognition subsystem."""

from .classifier import classify_input
from .models import InputRecognitionResult, RecognitionCandidate, SoftwareSignature

__all__ = [
    "InputRecognitionResult",
    "RecognitionCandidate",
    "SoftwareSignature",
    "classify_input",
]
