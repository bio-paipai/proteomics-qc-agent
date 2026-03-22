from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class M01Config:
    """Runtime configuration for preprocessing and qualitative QC."""

    input_mode: str = "auto"
    run_preprocessing: bool = True
    missing_value_tokens: list[object] = field(
        default_factory=lambda: [0, "0", "NA", "NaN", ""]
    )
    detection_filter_mode: str = "per_group"
    min_valid_fraction: float = 0.70
    normalization: str = "auto"
    batch_detection: str = "metadata"
    output_dir: str = "./output"
    output_mode: str = "default"
    rule_search_paths: tuple[str, ...] = ()
    preprocessing_choice_overrides: dict[str, Any] = field(default_factory=dict)

    outlier_threshold: float = 0.70
    n_permutations: int = 100
    figure_formats: tuple[str, ...] = ("png", "pdf")
    figure_dpi: int = 300
    preprocessed_matrix_out: bool = True

    def output_path(self) -> Path:
        return Path(self.output_dir)

    def write_audit_outputs(self) -> bool:
        return self.output_mode == "audit"
