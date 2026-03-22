"""Legacy compatibility shim for older M01 plotting imports."""

from .m01.cumulative import plot_cumulative_identification
from .m01.dynamic_range import plot_dynamic_range
from .m01.identification import plot_identification_barplot
from .m01.overlap import plot_venn_upset
from .m01.preprocessing_compare import plot_preprocessing_qc_compare

__all__ = [
    "plot_identification_barplot",
    "plot_dynamic_range",
    "plot_cumulative_identification",
    "plot_venn_upset",
    "plot_preprocessing_qc_compare",
]
