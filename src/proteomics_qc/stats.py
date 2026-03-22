"""Legacy compatibility shim for older M01 stats imports."""

from .m01.cumulative import compute_cumulative_stats
from .m01.dynamic_range import compute_dynamic_range_stats
from .m01.identification import compute_identification_stats
from .m01.overlap import compute_overlap_stats

__all__ = [
    "compute_identification_stats",
    "compute_dynamic_range_stats",
    "compute_cumulative_stats",
    "compute_overlap_stats",
]
