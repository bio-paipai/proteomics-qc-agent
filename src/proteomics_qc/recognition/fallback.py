from __future__ import annotations

from pathlib import Path

from .models import RecognitionCandidate


def build_llm_handoff_prompt(
    path: Path,
    columns: list[str],
    sample_columns: list[str],
    candidates: list[RecognitionCandidate],
    raw_preview_lines: list[str],
) -> str:
    ranking = "; ".join(
        f"{candidate.display_name} (score={candidate.score}, confidence={candidate.confidence})"
        for candidate in candidates[:4]
    )
    return (
        "请根据以下蛋白质组学文件信息，判断它最可能来自哪一种软件："
        "DIA-NN、FragPipe、Mascot、MaxQuant、PEAKS、ProteomeDiscoverer、Spectronaut、Skyline 或 Other。"
        "请给出排序后的候选结果、每个候选的理由、仍然不确定的地方，以及是否需要用户最终确认。\n\n"
        f"文件名: {path.name}\n"
        f"后缀: {path.suffix.lower()}\n"
        f"表头列: {columns}\n"
        f"候选样本列: {sample_columns}\n"
        f"当前规则分类器排序: {ranking}\n"
        f"原始预览行: {raw_preview_lines}\n"
    )
