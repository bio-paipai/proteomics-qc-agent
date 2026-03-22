"""Legacy compatibility shim for older QC plotting imports.

Real implementations now live in analysis-specific modules:
- proteomics_qc.qc.pca
- proteomics_qc.qc.correlation
- proteomics_qc.qc.missingness
- proteomics_qc.qc.identification
"""

from .correlation import plot_initial_qc_correlation
from .identification import plot_initial_qc_intensity_distribution
from .missingness import plot_initial_qc_missingness
from .pca import plot_initial_qc_pca

__all__ = [
    "plot_initial_qc_pca",
    "plot_initial_qc_correlation",
    "plot_initial_qc_missingness",
    "plot_initial_qc_intensity_distribution",
]
