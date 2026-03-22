from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .models import WorkflowIntent


PLOT_ALIASES: dict[str, tuple[str, ...]] = {
    "pca": ("pca", "主成分", "主成分分析"),
    "sample_correlation": ("相关性", "相关矩阵", "correlation", "sample correlation"),
    "missingness": ("缺失", "missingness", "missing value", "missing values"),
    "intensity_distribution": ("强度分布", "intensity distribution", "distribution"),
    "identification_barplot": ("鉴定数", "identification", "barplot", "bar plot"),
    "dynamic_range": ("dynamic range", "动态范围"),
    "cumulative_identification": ("累计鉴定", "cumulative identification", "cumulative"),
    "venn_upset": ("venn", "upset", "重叠", "交集"),
}

RISK_PATTERNS: dict[str, tuple[str, ...]] = {
    "sample_exclusion": ("drop sample", "remove sample", "exclude sample", "删除样本", "去掉样本", "剔除样本"),
    "batch_correction": ("batch correction", "combat", "批次校正", "批次矫正"),
    "forced_imputation": ("imputation", "impute", "插补", "填补缺失"),
}

INPUT_MODE_ALIASES: dict[str, tuple[str, ...]] = {
    "canonical": ("canonical",),
    "diann": ("dia-nn", "diann"),
    "fragpipe": ("fragpipe",),
    "mascot": ("mascot",),
    "maxquant": ("maxquant",),
    "peaks": ("peaks",),
    "proteomediscoverer": ("proteome discoverer", "proteomediscoverer", "pd"),
    "spectronaut": ("spectronaut",),
    "skyline": ("skyline",),
}

CONFIRM_WORDS = {"确认", "继续", "yes", "y", "ok", "okay", "confirm", "go on", "继续执行"}

PATH_PATTERN = re.compile(r"(?P<path>(?:~|\.{1,2}|/)?[\w./~\-\\]+(?:\.[A-Za-z0-9_]+)?)")


def is_confirmation_message(message: str) -> bool:
    normalized = _normalize(message)
    return normalized in CONFIRM_WORDS


def parse_conversation_intent(message: str) -> WorkflowIntent:
    normalized = _normalize(message)
    parameters = _extract_parameters(message)
    reasons: list[str] = []

    if is_confirmation_message(message):
        return WorkflowIntent(
            name="confirm_pending",
            confidence=1.0,
            message=message,
            parameters=parameters,
            reasons=["user confirmed the pending action"],
        )

    risk_labels = _detect_risky_requests(normalized)
    if risk_labels:
        parameters["risky_requests"] = risk_labels
        reasons.extend([f"detected high-risk request: {label}" for label in risk_labels])

    target_plot = _detect_plot(normalized)
    if target_plot:
        parameters["target_plot"] = target_plot
        reasons.append(f"detected plot request: {target_plot}")

    if any(token in normalized for token in ("rule", "yaml", "适配", "规则")):
        return WorkflowIntent(
            name="draft_input_rule",
            confidence=0.86,
            message=message,
            parameters=parameters,
            reasons=reasons + ["detected request to draft a parsing rule"],
        )

    if any(token in normalized for token in ("解释", "explain", "interpret", "总结结果", "explain results")):
        return WorkflowIntent(
            name="explain_results",
            confidence=0.88,
            message=message,
            parameters=parameters,
            reasons=reasons + ["detected result explanation request"],
        )

    if target_plot is not None:
        return WorkflowIntent(
            name="run_plot",
            confidence=0.90,
            message=message,
            parameters=parameters,
            reasons=reasons,
        )

    if _contains_any(normalized, ("rerun", "re-run", "run again", "重跑", "重新跑", "改成", "改为")) and _has_override(parameters):
        return WorkflowIntent(
            name="rerun_with_overrides",
            confidence=0.91,
            message=message,
            parameters=parameters,
            reasons=reasons + ["detected rerun request with parameter overrides"],
        )

    if _contains_any(normalized, ("preprocess", "预处理", "整理并预处理", "只做预处理", "仅预处理")):
        return WorkflowIntent(
            name="preprocess_only",
            confidence=0.90,
            message=message,
            parameters=parameters,
            reasons=reasons + ["detected preprocessing-only request"],
        )

    if _contains_any(normalized, ("完整质控", "全流程", "full qc", "run qc", "质控分析", "quality control", "qc")):
        return WorkflowIntent(
            name="run_full_qc",
            confidence=0.90,
            message=message,
            parameters=parameters,
            reasons=reasons + ["detected full QC request"],
        )

    if _contains_any(normalized, ("inspect", "识别", "recognize", "classify", "是什么软件", "搜库软件")):
        return WorkflowIntent(
            name="inspect_input",
            confidence=0.88,
            message=message,
            parameters=parameters,
            reasons=reasons + ["detected input inspection request"],
        )

    if _contains_any(normalized, ("workspace", "目录", "文件夹", "folder", "scan", "扫描", "整理输入", "看看这个目录")):
        return WorkflowIntent(
            name="inspect_workspace",
            confidence=0.82,
            message=message,
            parameters=parameters,
            reasons=reasons + ["detected workspace inspection request"],
        )

    if _has_override(parameters):
        return WorkflowIntent(
            name="rerun_with_overrides",
            confidence=0.60,
            message=message,
            parameters=parameters,
            reasons=reasons + ["detected parameter overrides without an explicit action verb"],
        )

    return WorkflowIntent(
        name="inspect_workspace" if parameters.get("workspace_path") else "unknown",
        confidence=0.30 if parameters.get("workspace_path") else 0.0,
        message=message,
        parameters=parameters,
        reasons=reasons or ["unable to determine a stable workflow intent from the message"],
        needs_clarification=True,
        clarification_prompt="请告诉我是要识别输入、只做预处理、做完整 QC，还是只看某一张图。",
    )


def _normalize(message: str) -> str:
    return re.sub(r"\s+", " ", message.strip().lower())


def _contains_any(message: str, tokens: tuple[str, ...]) -> bool:
    return any(token in message for token in tokens)


def _detect_risky_requests(normalized: str) -> list[str]:
    labels: list[str] = []
    for label, tokens in RISK_PATTERNS.items():
        if _contains_any(normalized, tokens):
            labels.append(label)
    return labels


def _detect_plot(normalized: str) -> str | None:
    for plot_name, aliases in PLOT_ALIASES.items():
        if _contains_any(normalized, aliases):
            return plot_name
    return None


def _detect_input_mode(normalized: str) -> str | None:
    for input_mode, aliases in INPUT_MODE_ALIASES.items():
        if _contains_any(normalized, aliases):
            return input_mode
    return None


def _extract_parameters(message: str) -> dict[str, Any]:
    normalized = _normalize(message)
    parameters: dict[str, Any] = {}
    if _contains_any(normalized, ("直接运行", "直接开始", "马上运行", "立即执行", "run now", "execute now", "start now")):
        parameters["force_execute"] = True
    input_mode = _detect_input_mode(normalized)
    if input_mode:
        parameters["input_mode"] = input_mode

    if "quantile" in normalized:
        parameters["normalization"] = "quantile"
    elif "median" in normalized or "中位数" in normalized:
        parameters["normalization"] = "median"
    elif "no normalization" in normalized or "不归一化" in normalized or "none" in normalized:
        parameters["normalization"] = "none"
    elif "auto normalization" in normalized or "自动归一化" in normalized:
        parameters["normalization"] = "auto"

    if "audit" in normalized:
        parameters["output_mode"] = "audit"
    elif "default output" in normalized or "默认输出" in normalized:
        parameters["output_mode"] = "default"

    fraction = _extract_min_valid_fraction(normalized)
    if fraction is not None:
        parameters["min_valid_fraction"] = fraction

    extracted_paths = _extract_paths(message)
    if extracted_paths.get("meta_path"):
        parameters["meta_path"] = extracted_paths["meta_path"]
    if extracted_paths.get("input_path"):
        parameters["input_path"] = extracted_paths["input_path"]
    if extracted_paths.get("workspace_path"):
        parameters["workspace_path"] = extracted_paths["workspace_path"]
    return parameters


def _extract_min_valid_fraction(normalized: str) -> float | None:
    percent_match = re.search(
        r"(?:min valid|valid fraction|min-valid|有效比例|过滤阈值|阈值)[^0-9]*(\d+(?:\.\d+)?)\s*%",
        normalized,
    )
    if percent_match:
        return float(percent_match.group(1)) / 100.0
    fraction_match = re.search(
        r"(?:min valid|valid fraction|min-valid|有效比例|过滤阈值|阈值)[^0-9]*(0?\.\d+|1(?:\.0+)?)",
        normalized,
    )
    if fraction_match:
        return float(fraction_match.group(1))
    return None


def _extract_paths(message: str) -> dict[str, str]:
    paths: dict[str, str] = {}
    quoted = re.findall(r"['\"]([^'\"]+)['\"]", message)
    for item in quoted:
        _assign_path_candidate(item, paths)
    for match in PATH_PATTERN.finditer(message):
        candidate = match.group("path").strip()
        if len(candidate) < 3:
            continue
        _assign_path_candidate(candidate, paths)
    return paths


def _assign_path_candidate(candidate: str, paths: dict[str, str]) -> None:
    lowered = candidate.lower()
    if lowered.endswith(".json") and "manifest" in lowered:
        paths.setdefault("input_path", candidate)
        return
    suffix = Path(candidate).suffix.lower()
    if suffix in {".csv", ".tsv", ".txt", ".xlsx", ".xls", ".msf"}:
        if "meta" in lowered or "sample" in lowered:
            paths.setdefault("meta_path", candidate)
        else:
            paths.setdefault("input_path", candidate)
        return
    if "/" in candidate or "\\" in candidate or candidate.startswith("."):
        paths.setdefault("workspace_path", candidate)


def _has_override(parameters: dict[str, Any]) -> bool:
    return any(
        key in parameters
        for key in ("normalization", "min_valid_fraction", "output_mode", "input_path", "meta_path")
    )
