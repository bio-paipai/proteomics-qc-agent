from __future__ import annotations

from pathlib import Path
from typing import Any

from ..config import M01Config
from ..core import QualitativeAnalysis


def _analysis(
    input_path: str,
    meta_path: str,
    input_mode: str = "auto",
    output_dir: str = "./output",
    output_mode: str = "default",
    normalization: str = "auto",
    min_valid_fraction: float = 0.70,
) -> QualitativeAnalysis:
    config = M01Config(
        input_mode=input_mode,
        output_dir=output_dir,
        output_mode=output_mode,
        normalization=normalization,
        min_valid_fraction=min_valid_fraction,
    )
    if input_mode == "canonical":
        return QualitativeAnalysis.from_canonical(input_path, meta_path, config=config)
    return QualitativeAnalysis.from_raw(input_path, meta_path, config=config)


def run_qc_pipeline(
    input_path: str,
    meta_path: str,
    input_mode: str = "auto",
    output_dir: str = "./output",
    output_mode: str = "default",
    normalization: str = "auto",
    min_valid_fraction: float = 0.70,
) -> dict[str, Any]:
    report = _analysis(
        input_path=input_path,
        meta_path=meta_path,
        input_mode=input_mode,
        output_dir=output_dir,
        output_mode=output_mode,
        normalization=normalization,
        min_valid_fraction=min_valid_fraction,
    ).run_all()
    return report.to_dict()


def count_identifications(
    input_path: str,
    meta_path: str,
    input_mode: str = "auto",
    output_dir: str = "./output",
    output_mode: str = "default",
    normalization: str = "auto",
    min_valid_fraction: float = 0.70,
) -> dict[str, Any]:
    analysis = _analysis(
        input_path=input_path,
        meta_path=meta_path,
        input_mode=input_mode,
        output_dir=output_dir,
        output_mode=output_mode,
        normalization=normalization,
        min_valid_fraction=min_valid_fraction,
    )
    stats = analysis.run_m01a()
    figure_base = str(Path(output_dir) / "figures" / "M01A_identification_barplot")
    return {
        "figure_paths": [f"{figure_base}.png", f"{figure_base}.pdf"],
        "median_per_sample": stats["median_per_sample"],
        "cv_between_samples": stats["cv_between_samples"],
        "outlier_samples": stats["outlier_samples"],
        "per_group": stats["per_group"],
    }


def dynamic_range_plot(
    input_path: str,
    meta_path: str,
    input_mode: str = "auto",
    output_dir: str = "./output",
    output_mode: str = "default",
    normalization: str = "auto",
    min_valid_fraction: float = 0.70,
) -> dict[str, Any]:
    analysis = _analysis(
        input_path=input_path,
        meta_path=meta_path,
        input_mode=input_mode,
        output_dir=output_dir,
        output_mode=output_mode,
        normalization=normalization,
        min_valid_fraction=min_valid_fraction,
    )
    stats = analysis.run_m01b()
    figure_base = str(Path(output_dir) / "figures" / "M01B_dynamic_range")
    return {
        "figure_paths": [f"{figure_base}.png", f"{figure_base}.pdf"],
        **stats,
    }


def cumulative_identification_curve(
    input_path: str,
    meta_path: str,
    input_mode: str = "auto",
    output_dir: str = "./output",
    output_mode: str = "default",
    normalization: str = "auto",
    min_valid_fraction: float = 0.70,
) -> dict[str, Any]:
    analysis = _analysis(
        input_path=input_path,
        meta_path=meta_path,
        input_mode=input_mode,
        output_dir=output_dir,
        output_mode=output_mode,
        normalization=normalization,
        min_valid_fraction=min_valid_fraction,
    )
    stats = analysis.run_m01c()
    figure_base = str(Path(output_dir) / "figures" / "M01C_cumulative_identification")
    return {
        "figure_paths": [f"{figure_base}.png", f"{figure_base}.pdf"],
        **stats,
    }


def venn_upset_plot(
    input_path: str,
    meta_path: str,
    input_mode: str = "auto",
    output_dir: str = "./output",
    output_mode: str = "default",
    normalization: str = "auto",
    min_valid_fraction: float = 0.70,
) -> dict[str, Any]:
    analysis = _analysis(
        input_path=input_path,
        meta_path=meta_path,
        input_mode=input_mode,
        output_dir=output_dir,
        output_mode=output_mode,
        normalization=normalization,
        min_valid_fraction=min_valid_fraction,
    )
    stats = analysis.run_m01d()
    figure_base = str(Path(output_dir) / "figures" / "M01D_venn_upset")
    return {
        "figure_paths": [f"{figure_base}.png", f"{figure_base}.pdf"],
        "plot_type": stats["plot_type"],
        "core_proteins": stats["core_proteins"],
        "core_fraction": stats["core_fraction"],
        "group_specific": stats["group_specific"],
        "pairwise_jaccard": stats["pairwise_jaccard"],
    }


def build_mcp_server():
    try:
        from fastmcp import FastMCP
    except ImportError as exc:
        raise RuntimeError(
            "FastMCP is not installed. Install the optional dependency with "
            "`pip install proteomics-qc-agent[mcp]`."
        ) from exc

    mcp = FastMCP(
        name="proteomics-qc",
        instructions="Proteomics preprocessing and qualitative QC for exported protein-level result tables.",
    )

    @mcp.tool()
    def run_qc_pipeline_tool(
        input_path: str,
        meta_path: str,
        input_mode: str = "auto",
        output_dir: str = "./output",
        output_mode: str = "default",
        normalization: str = "auto",
        min_valid_fraction: float = 0.70,
    ) -> dict[str, Any]:
        return run_qc_pipeline(
            input_path=input_path,
            meta_path=meta_path,
            input_mode=input_mode,
            output_dir=output_dir,
            output_mode=output_mode,
            normalization=normalization,
            min_valid_fraction=min_valid_fraction,
        )

    @mcp.tool()
    def count_identifications_tool(
        input_path: str,
        meta_path: str,
        input_mode: str = "auto",
        output_dir: str = "./output",
        output_mode: str = "default",
        normalization: str = "auto",
        min_valid_fraction: float = 0.70,
    ) -> dict[str, Any]:
        return count_identifications(
            input_path=input_path,
            meta_path=meta_path,
            input_mode=input_mode,
            output_dir=output_dir,
            output_mode=output_mode,
            normalization=normalization,
            min_valid_fraction=min_valid_fraction,
        )

    @mcp.tool()
    def dynamic_range_plot_tool(
        input_path: str,
        meta_path: str,
        input_mode: str = "auto",
        output_dir: str = "./output",
        output_mode: str = "default",
        normalization: str = "auto",
        min_valid_fraction: float = 0.70,
    ) -> dict[str, Any]:
        return dynamic_range_plot(
            input_path=input_path,
            meta_path=meta_path,
            input_mode=input_mode,
            output_dir=output_dir,
            output_mode=output_mode,
            normalization=normalization,
            min_valid_fraction=min_valid_fraction,
        )

    @mcp.tool()
    def cumulative_identification_curve_tool(
        input_path: str,
        meta_path: str,
        input_mode: str = "auto",
        output_dir: str = "./output",
        output_mode: str = "default",
        normalization: str = "auto",
        min_valid_fraction: float = 0.70,
    ) -> dict[str, Any]:
        return cumulative_identification_curve(
            input_path=input_path,
            meta_path=meta_path,
            input_mode=input_mode,
            output_dir=output_dir,
            output_mode=output_mode,
            normalization=normalization,
            min_valid_fraction=min_valid_fraction,
        )

    @mcp.tool()
    def venn_upset_plot_tool(
        input_path: str,
        meta_path: str,
        input_mode: str = "auto",
        output_dir: str = "./output",
        output_mode: str = "default",
        normalization: str = "auto",
        min_valid_fraction: float = 0.70,
    ) -> dict[str, Any]:
        return venn_upset_plot(
            input_path=input_path,
            meta_path=meta_path,
            input_mode=input_mode,
            output_dir=output_dir,
            output_mode=output_mode,
            normalization=normalization,
            min_valid_fraction=min_valid_fraction,
        )

    return mcp


def main() -> int:
    server = build_mcp_server()
    server.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
