from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .models import WorkspaceManifest


def render_workspace_message(manifest: WorkspaceManifest) -> str:
    if manifest.clarification_needed and manifest.tied_input_candidates:
        return (
            "我在工作区里找到了多个同样可信的候选输入文件，暂时不会替你自动猜测。"
            " 请指定其中一个文件后继续。"
        )
    if manifest.recommended_input_path:
        meta_text = f" 并且找到了 metadata：{manifest.recommended_meta_path}。" if manifest.recommended_meta_path else ""
        return (
            f"我已经扫描工作区，推荐使用 {manifest.recommended_input_path} 作为主输入。"
            f"{meta_text} 你可以继续让我识别格式、只做预处理，或直接运行完整 QC。"
        )
    return "我已经扫描了工作区，但还没有找到足够明确的主输入文件。请补充一个结果表路径。"


def render_inspection_message(classification: dict[str, Any], inspection: dict[str, Any] | None = None) -> str:
    if classification.get("decision") != "matched":
        return (
            f"当前输入没有被稳定识别为已支持的搜库结果格式，系统预测为 {classification.get('predicted_software', 'other')}。"
            " 我已经准备好规则草案提示，下一步可以走 YAML 规则适配。"
        )
    software = classification.get("predicted_software", "unknown")
    confidence = float(classification.get("confidence", 0.0))
    if inspection is not None:
        sample_count = len(inspection.get("sample_columns", []))
        return f"输入已识别为 {software}，置信度约 {confidence:.2f}，检测到 {sample_count} 个样本列。"
    return f"输入已识别为 {software}，置信度约 {confidence:.2f}。"


def render_preprocess_message(payload: dict[str, Any]) -> str:
    plan = payload.get("effective_plan", {})
    software = payload.get("software_id", payload.get("input_engine", "unknown"))
    return (
        f"已经完成 {software} 结果的整理和预处理。"
        f" 当前归一化策略为 {plan.get('normalization', 'auto')}，"
        f"最小有效比例阈值为 {plan.get('min_valid_fraction', 0.70):.2f}。"
    )


def render_full_qc_message(payload: dict[str, Any]) -> str:
    input_engine = payload.get("input_engine", "unknown")
    identification = payload.get("identification_stats", {})
    dynamic_range = payload.get("dynamic_range", {})
    qc_flags = payload.get("qc_flags", {})
    warnings = qc_flags.get("warnings", [])
    base = (
        f"已经完成 {input_engine} 结果的完整 QC。"
        f" 当前样本中位鉴定数为 {identification.get('median_per_sample', 0)}，"
        f"动态范围约为 {float(dynamic_range.get('dynamic_range_log2', 0.0)):.2f} log2。"
    )
    if warnings:
        return base + " 但我同时检测到这些风险：" + " ".join(str(item) for item in warnings)
    return base + " 暂未发现明显异常。"


def render_plot_message(plot_name: str, artifacts: dict[str, Any]) -> str:
    figure_paths = artifacts.get("figure_paths", [])
    if not figure_paths:
        return f"{plot_name} 已执行，但当前没有生成可用的图文件。"
    return f"{plot_name} 已生成，共输出 {len(figure_paths)} 个图文件。"


def render_preflight_message(
    intent_name: str,
    classification: dict[str, Any],
    resolved_inputs: dict[str, Any],
) -> str:
    software = classification.get("predicted_software", "unknown")
    sample_count = len(classification.get("sample_column_candidates", []))
    metadata_text = (
        f" 已检测到 metadata：{resolved_inputs.get('meta_path')}。"
        if resolved_inputs.get("meta_path")
        else " 当前没有 metadata，下一步会按无分组/无批次信息路径运行。"
    )
    action_text = {
        "preprocess_only": "开始整理并预处理",
        "run_full_qc": "开始完整 QC",
        "run_plot": "开始生成指定图表",
    }.get(intent_name, "开始执行下一步")
    return (
        f"我先完成了执行前检查：当前输入已识别为 {software}，"
        f"检测到约 {sample_count} 个样本列。"
        f"{metadata_text} 如果你确认，我下一步会{action_text}。"
        " 回复“确认”或“继续”即可；如果你想一步到位，也可以在首条消息里直接说“直接运行”。"
    )


def render_explanation_message(report_payload: dict[str, Any], report_type: str) -> str:
    if report_type == "analysis_report":
        identification = report_payload.get("identification_stats", {})
        dynamic_range = report_payload.get("dynamic_range", {})
        overlap = report_payload.get("overlap", {})
        return (
            "这次完整 QC 的重点是："
            f"样本中位鉴定数为 {identification.get('median_per_sample', 0)}，"
            f"动态范围约 {float(dynamic_range.get('dynamic_range_log2', 0.0)):.2f} log2，"
            f"组间共享核心蛋白数为 {overlap.get('core_proteins', 0)}。"
        )
    if report_type == "preprocessing_report":
        effective_plan = report_payload.get("effective_plan", {})
        return (
            "当前可用的是预处理报告。"
            f" 归一化策略为 {effective_plan.get('normalization', 'auto')}，"
            f"过滤阈值为 {effective_plan.get('min_valid_fraction', 0.70):.2f}。"
        )
    return "当前 session 中已经有结果文件，但还没有可直接解释的分析摘要。"


def render_rule_message() -> str:
    return "当前输入还不能直接进入稳定分析流程。我已经返回规则草案提示，你可以据此补一条 YAML 规则。"


def load_report_payload(path: str) -> tuple[dict[str, Any], str]:
    file_path = Path(path)
    with file_path.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    report_type = "analysis_report" if file_path.name == "analysis_report.json" else "preprocessing_report"
    return payload, report_type
