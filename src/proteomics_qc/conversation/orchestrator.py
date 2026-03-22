from __future__ import annotations

from pathlib import Path
from typing import Any

from ..config import M01Config
from ..core import QualitativeAnalysis
from ..rules import build_rule_prompt_payload
from .models import ConversationState, WorkflowIntent, WorkflowResult
from .parser import is_confirmation_message, parse_conversation_intent
from .rendering import (
    load_report_payload,
    render_explanation_message,
    render_full_qc_message,
    render_inspection_message,
    render_plot_message,
    render_preflight_message,
    render_preprocess_message,
    render_rule_message,
    render_workspace_message,
)
from .session import load_conversation_state, save_conversation_state
from .workspace import build_workspace_manifest


RISKY_REQUEST_LABELS = {
    "sample_exclusion": "样本剔除",
    "batch_correction": "批次校正",
    "forced_imputation": "强制插补",
}

INITIAL_QC_PLOTS = {"pca", "sample_correlation", "missingness", "intensity_distribution"}


def run_conversation_turn(
    message: str,
    input_path: str = "",
    workspace_path: str = "",
    meta_path: str = "",
    output_dir: str = "./output",
    input_mode: str | None = None,
    output_mode: str | None = None,
    normalization: str | None = None,
    min_valid_fraction: float | None = None,
) -> WorkflowResult:
    state = load_conversation_state(output_dir)
    intent = parse_conversation_intent(message)

    if state.pending_confirmation and is_confirmation_message(message):
        result = _execute_pending_confirmation(state)
        save_conversation_state(_state_after_result(state, result))
        return result

    resolved = _resolve_inputs(
        state=state,
        intent=intent,
        explicit={
            "input_path": input_path,
            "workspace_path": workspace_path,
            "meta_path": meta_path,
            "output_dir": output_dir,
            "input_mode": input_mode,
            "output_mode": output_mode,
            "normalization": normalization,
            "min_valid_fraction": min_valid_fraction,
        },
    )

    if resolved.get("workspace_path") and not resolved.get("input_path"):
        manifest = build_workspace_manifest(
            resolved["workspace_path"],
            meta_path=resolved.get("meta_path", ""),
        )
        state.workspace_manifest = manifest.to_dict()
        if not resolved.get("input_path") and manifest.recommended_input_path:
            resolved["input_path"] = manifest.recommended_input_path
        if not resolved.get("meta_path") and manifest.recommended_meta_path:
            resolved["meta_path"] = manifest.recommended_meta_path
        if intent.name == "inspect_workspace" or manifest.clarification_needed:
            result = WorkflowResult(
                assistant_message=render_workspace_message(manifest),
                status="needs_clarification" if manifest.clarification_needed else "completed",
                intent="inspect_workspace",
                resolved_inputs=resolved,
                actions_run=["inspect_workspace"],
                artifacts={"workspace_manifest": manifest.to_dict()},
                warnings=manifest.warnings,
                needs_clarification=manifest.clarification_needed,
                needs_confirmation=False,
                next_suggestions=_workspace_suggestions(manifest),
                session_path=state.session_path,
                workspace_manifest=manifest.to_dict(),
            )
            save_conversation_state(_state_after_result(state, result, resolved))
            return result

    if intent.needs_clarification:
        result = WorkflowResult(
            assistant_message=intent.clarification_prompt,
            status="needs_clarification",
            intent=intent.name,
            resolved_inputs=resolved,
            actions_run=[],
            artifacts={},
            warnings=[],
            needs_clarification=True,
            needs_confirmation=False,
            next_suggestions=["请提供输入文件路径，或者告诉我要做识别、预处理还是完整 QC。"],
            session_path=state.session_path,
        )
        save_conversation_state(_state_after_result(state, result, resolved))
        return result

    if intent.parameters.get("risky_requests"):
        result = _await_high_risk_confirmation(state, intent, resolved)
        save_conversation_state(_state_after_result(state, result, resolved))
        return result

    if intent.name in {"inspect_input", "preprocess_only", "run_full_qc", "run_plot", "draft_input_rule"}:
        missing_input = not resolved.get("input_path")
        if missing_input:
            result = WorkflowResult(
                assistant_message="当前还没有确定输入文件。请提供一个搜库软件导出的结果表路径，或先给我一个 workspace 目录。",
                status="needs_clarification",
                intent=intent.name,
                resolved_inputs=resolved,
                actions_run=[],
                artifacts={},
                warnings=[],
                needs_clarification=True,
                needs_confirmation=False,
                next_suggestions=["例如：pqc chat --message '做完整 QC' --input ./report.tsv"],
                session_path=state.session_path,
            )
            save_conversation_state(_state_after_result(state, result, resolved))
            return result

    if intent.name in {"preprocess_only", "run_full_qc", "run_plot"}:
        override_result = _check_input_mode_override(state, intent, resolved)
        if override_result is not None:
            save_conversation_state(_state_after_result(state, override_result, resolved))
            return override_result

    if _should_pause_before_execution(state, intent, resolved):
        result = _build_execution_preflight(state, intent, resolved)
        save_conversation_state(_state_after_result(state, result, resolved))
        return result

    result = _execute_intent(state, intent, resolved)
    save_conversation_state(_state_after_result(state, result, resolved))
    return result


def inspect_workspace_manifest(
    workspace_path: str,
    meta_path: str = "",
    output_dir: str = "./output",
) -> dict[str, Any]:
    manifest = build_workspace_manifest(workspace_path, meta_path=meta_path)
    state = load_conversation_state(output_dir)
    state.workspace_manifest = manifest.to_dict()
    if manifest.recommended_input_path:
        state.workspace_path = manifest.workspace_path
        state.input_path = manifest.recommended_input_path
    if manifest.recommended_meta_path:
        state.meta_path = manifest.recommended_meta_path
    save_conversation_state(state)
    return manifest.to_dict()


def get_conversation_state(output_dir: str = "./output") -> dict[str, Any]:
    return load_conversation_state(output_dir).to_dict()


def _execute_pending_confirmation(state: ConversationState) -> WorkflowResult:
    pending = dict(state.pending_confirmation)
    if pending.get("kind") == "execution_request":
        state.pending_confirmation = {}
        intent = WorkflowIntent.from_dict(pending["intent"])
        resolved = dict(pending["resolved_inputs"])
        return _execute_intent(state, intent, resolved, allow_override=True)
    if pending.get("kind") == "unsupported_high_risk_request":
        state.pending_confirmation = {}
        return WorkflowResult(
            assistant_message="我收到了确认，但当前版本仍不会自动执行样本剔除、批次校正或强制插补。请改为手动分析或后续扩展专用工具。",
            status="completed",
            intent="confirm_pending",
            resolved_inputs={"output_dir": state.output_dir},
            actions_run=[],
            artifacts={},
            warnings=["Confirmed a high-risk request that is not executable in v1."],
            needs_clarification=False,
            needs_confirmation=False,
            next_suggestions=["你可以先继续运行预处理或完整 QC，再手动评估是否要做高风险操作。"],
            session_path=state.session_path,
        )
    return WorkflowResult(
        assistant_message="当前没有待确认的动作。",
        status="completed",
        intent="confirm_pending",
        resolved_inputs={"output_dir": state.output_dir},
        actions_run=[],
        artifacts={},
        warnings=[],
        needs_clarification=False,
        needs_confirmation=False,
        next_suggestions=[],
        session_path=state.session_path,
    )


def _resolve_inputs(state: ConversationState, intent: WorkflowIntent, explicit: dict[str, Any]) -> dict[str, Any]:
    parameters = intent.parameters
    resolved = {
        "output_dir": str(Path(explicit.get("output_dir") or state.output_dir or "./output")),
        "input_path": _pick_value(explicit.get("input_path"), parameters.get("input_path"), state.input_path),
        "workspace_path": _pick_value(
            explicit.get("workspace_path"),
            parameters.get("workspace_path"),
            state.workspace_path,
        ),
        "meta_path": _pick_value(explicit.get("meta_path"), parameters.get("meta_path"), state.meta_path),
        "input_mode": _pick_value(explicit.get("input_mode"), parameters.get("input_mode"), state.input_mode, "auto"),
        "output_mode": _pick_value(
            explicit.get("output_mode"),
            parameters.get("output_mode"),
            state.output_mode,
            "default",
        ),
        "normalization": _pick_value(
            explicit.get("normalization"),
            parameters.get("normalization"),
            state.normalization,
            "auto",
        ),
        "min_valid_fraction": _pick_value(
            explicit.get("min_valid_fraction"),
            parameters.get("min_valid_fraction"),
            state.min_valid_fraction,
            0.70,
        ),
        "target_plot": parameters.get("target_plot", ""),
    }
    if resolved["input_path"] and not resolved["workspace_path"]:
        resolved["workspace_path"] = str(Path(resolved["input_path"]).expanduser().resolve().parent)
    return resolved


def _pick_value(*values: Any) -> Any:
    for value in values:
        if value not in {None, ""}:
            return value
    return ""


def _await_high_risk_confirmation(
    state: ConversationState,
    intent: WorkflowIntent,
    resolved: dict[str, Any],
) -> WorkflowResult:
    risk_labels = [RISKY_REQUEST_LABELS.get(item, item) for item in intent.parameters.get("risky_requests", [])]
    state.pending_confirmation = {
        "kind": "unsupported_high_risk_request",
        "intent": intent.to_dict(),
        "resolved_inputs": resolved,
    }
    return WorkflowResult(
        assistant_message=(
            "你这次请求里包含高风险操作："
            + "、".join(risk_labels)
            + "。第一版不会自动执行这些步骤；如果只是确认风险，我可以继续保留当前 session。"
        ),
        status="awaiting_confirmation",
        intent=intent.name,
        resolved_inputs=resolved,
        actions_run=[],
        artifacts={},
        warnings=["High-risk actions require explicit confirmation and are not auto-executed in v1."],
        needs_clarification=False,
        needs_confirmation=True,
        next_suggestions=["如果你只是想继续当前对话，可以回复“确认”。"],
        session_path=state.session_path,
    )


def _should_pause_before_execution(
    state: ConversationState,
    intent: WorkflowIntent,
    resolved: dict[str, Any],
) -> bool:
    if intent.name not in {"preprocess_only", "run_full_qc", "run_plot"}:
        return False
    if bool(intent.parameters.get("force_execute", False)):
        return False
    current_input = str(resolved.get("input_path", ""))
    if not current_input:
        return False
    if not state.last_intent:
        return True
    previous_input = str(state.input_path or "")
    if not previous_input:
        return True
    try:
        current_resolved = str(Path(current_input).expanduser().resolve())
        previous_resolved = str(Path(previous_input).expanduser().resolve())
    except Exception:
        current_resolved = current_input
        previous_resolved = previous_input
    return current_resolved != previous_resolved


def _build_execution_preflight(
    state: ConversationState,
    intent: WorkflowIntent,
    resolved: dict[str, Any],
) -> WorkflowResult:
    classification = QualitativeAnalysis.classify_input(resolved["input_path"])
    if classification.get("decision") != "matched" or not classification.get("parser_supported"):
        return _run_rule_prompt(state, resolved)
    state.pending_confirmation = {
        "kind": "execution_request",
        "intent": intent.to_dict(),
        "resolved_inputs": resolved,
    }
    return WorkflowResult(
        assistant_message=render_preflight_message(intent.name, classification, resolved),
        status="awaiting_confirmation",
        intent=intent.name,
        resolved_inputs=resolved,
        actions_run=["classify_input"],
        artifacts={"classification": classification},
        warnings=[],
        needs_clarification=False,
        needs_confirmation=True,
        next_suggestions=[
            "回复“确认”或“继续”开始执行。",
            "如果你想先看识别结果，也可以说“识别一下这个输入”。",
        ],
        session_path=state.session_path,
    )


def _check_input_mode_override(
    state: ConversationState,
    intent: WorkflowIntent,
    resolved: dict[str, Any],
) -> WorkflowResult | None:
    requested_mode = str(resolved.get("input_mode", "auto"))
    if requested_mode in {"", "auto"}:
        return None
    classification = QualitativeAnalysis.classify_input(resolved["input_path"])
    recommended_mode = classification.get("recommended_input_mode") or classification.get("predicted_software", "")
    if classification.get("decision") == "matched" and recommended_mode and recommended_mode != requested_mode:
        state.pending_confirmation = {
            "kind": "execution_request",
            "intent": intent.to_dict(),
            "resolved_inputs": resolved,
        }
        return WorkflowResult(
            assistant_message=(
                f"系统自动识别推荐使用 {recommended_mode}，但你显式指定了 {requested_mode}。"
                " 这属于高风险覆盖操作，确认后我才会继续执行。"
            ),
            status="awaiting_confirmation",
            intent=intent.name,
            resolved_inputs=resolved,
            actions_run=["classify_input"],
            artifacts={"classification": classification},
            warnings=["Explicit input-mode override requires confirmation."],
            needs_clarification=False,
            needs_confirmation=True,
            next_suggestions=["如果你确定要覆盖识别结果，请回复“确认”。"],
            session_path=state.session_path,
        )
    return None


def _execute_intent(
    state: ConversationState,
    intent: WorkflowIntent,
    resolved: dict[str, Any],
    allow_override: bool = False,
) -> WorkflowResult:
    del allow_override
    if intent.name == "inspect_workspace":
        manifest = build_workspace_manifest(resolved["workspace_path"], meta_path=resolved.get("meta_path", ""))
        return WorkflowResult(
            assistant_message=render_workspace_message(manifest),
            status="needs_clarification" if manifest.clarification_needed else "completed",
            intent=intent.name,
            resolved_inputs=resolved,
            actions_run=["inspect_workspace"],
            artifacts={"workspace_manifest": manifest.to_dict()},
            warnings=manifest.warnings,
            needs_clarification=manifest.clarification_needed,
            needs_confirmation=False,
            next_suggestions=_workspace_suggestions(manifest),
            session_path=state.session_path,
            workspace_manifest=manifest.to_dict(),
        )
    if intent.name == "inspect_input":
        return _run_inspect_input(state, intent, resolved)
    if intent.name == "preprocess_only":
        return _run_preprocess(state, resolved)
    if intent.name == "run_full_qc":
        return _run_full_qc(state, resolved)
    if intent.name == "run_plot":
        return _run_plot(state, resolved)
    if intent.name == "explain_results":
        return _run_explain(state, resolved)
    if intent.name == "rerun_with_overrides":
        return _run_rerun(state, resolved)
    if intent.name == "draft_input_rule":
        return _run_rule_prompt(state, resolved)
    return WorkflowResult(
        assistant_message="我还不能稳定理解这条请求，请改成“识别输入”“只做预处理”“做完整 QC”或“看某张图”。",
        status="needs_clarification",
        intent=intent.name,
        resolved_inputs=resolved,
        actions_run=[],
        artifacts={},
        warnings=[],
        needs_clarification=True,
        needs_confirmation=False,
        next_suggestions=["例如：帮我做完整 QC。"],
        session_path=state.session_path,
    )


def _run_inspect_input(
    state: ConversationState,
    intent: WorkflowIntent,
    resolved: dict[str, Any],
) -> WorkflowResult:
    del intent
    classification = QualitativeAnalysis.classify_input(resolved["input_path"])
    inspection: dict[str, Any] | None = None
    warnings: list[str] = []
    rule_prompt_payload: dict[str, Any] | None = None

    if classification.get("decision") == "matched" and classification.get("parser_supported"):
        try:
            inspection = QualitativeAnalysis.inspect_input(
                resolved["input_path"],
                input_mode=str(classification.get("recommended_input_mode") or "auto"),
            )
        except Exception as exc:
            warnings.append(str(exc))
    else:
        rule_prompt_payload = build_rule_prompt_payload(resolved["input_path"])

    artifacts: dict[str, Any] = {"classification": classification}
    if inspection is not None:
        artifacts["inspection"] = inspection
    if rule_prompt_payload is not None:
        artifacts["rule_prompt_payload"] = rule_prompt_payload
    return WorkflowResult(
        assistant_message=render_inspection_message(classification, inspection),
        status="completed",
        intent="inspect_input",
        resolved_inputs=resolved,
        actions_run=["classify_input"] + (["inspect_input"] if inspection is not None else ["build_rule_prompt_payload"]),
        artifacts=artifacts,
        warnings=warnings,
        needs_clarification=False,
        needs_confirmation=False,
        next_suggestions=_inspection_suggestions(classification, inspection is not None),
        session_path=state.session_path,
        rule_prompt_payload=rule_prompt_payload,
    )


def _run_preprocess(state: ConversationState, resolved: dict[str, Any]) -> WorkflowResult:
    analysis = _build_analysis(resolved)
    payload = analysis.run_preprocess_only()
    report_path = Path(resolved["output_dir"]) / "reports" / "preprocessing_report.json"
    artifacts = {
        "output_files": payload.get("output_files", {}),
        "report_path": str(report_path),
        "initial_qc": payload.get("initial_qc", {}),
    }
    return WorkflowResult(
        assistant_message=render_preprocess_message(payload),
        status="completed",
        intent="preprocess_only",
        resolved_inputs=resolved,
        actions_run=["run_preprocess_only"],
        artifacts=artifacts,
        warnings=list(payload.get("initial_qc", {}).get("warnings", [])),
        needs_clarification=False,
        needs_confirmation=False,
        next_suggestions=[
            "你可以继续让我做完整 QC。",
            "也可以说“解释一下这次结果”。",
        ],
        session_path=state.session_path,
        report_summary={
            "report_path": str(report_path),
            "report_type": "preprocessing_report",
            "software_id": payload.get("software_id", ""),
        },
    )


def _run_full_qc(state: ConversationState, resolved: dict[str, Any]) -> WorkflowResult:
    analysis = _build_analysis(resolved)
    report = analysis.run_all()
    payload = report.to_dict()
    report_path = Path(resolved["output_dir"]) / "reports" / "analysis_report.json"
    artifacts = {
        "report_path": str(report_path),
        "qc_flags": payload.get("qc_flags", {}),
        "figure_paths": _collect_output_figures(Path(resolved["output_dir"])),
    }
    return WorkflowResult(
        assistant_message=render_full_qc_message(payload),
        status="completed",
        intent="run_full_qc",
        resolved_inputs=resolved,
        actions_run=["run_all"],
        artifacts=artifacts,
        warnings=list(payload.get("qc_flags", {}).get("warnings", [])),
        needs_clarification=False,
        needs_confirmation=False,
        next_suggestions=[
            "你可以继续说“解释一下这次结果”。",
            "也可以说“只看 dynamic range”或“只看 PCA”。",
        ],
        session_path=state.session_path,
        report_summary={
            "report_path": str(report_path),
            "report_type": "analysis_report",
            "software_id": payload.get("software_id", ""),
        },
    )


def _run_plot(state: ConversationState, resolved: dict[str, Any]) -> WorkflowResult:
    target_plot = str(resolved.get("target_plot", ""))
    if not target_plot:
        return WorkflowResult(
            assistant_message="请告诉我要看哪一张图，例如 PCA、dynamic range 或 venn/upset。",
            status="needs_clarification",
            intent="run_plot",
            resolved_inputs=resolved,
            actions_run=[],
            artifacts={},
            warnings=[],
            needs_clarification=True,
            needs_confirmation=False,
            next_suggestions=["例如：只看 PCA。"],
            session_path=state.session_path,
        )

    analysis = _build_analysis(resolved)
    artifacts: dict[str, Any] = {}
    actions: list[str] = []
    warnings: list[str] = []

    if target_plot in INITIAL_QC_PLOTS:
        payload = analysis.run_preprocess_only()
        initial_qc = payload.get("initial_qc", {})
        warnings = list(initial_qc.get("warnings", []))
        mapping = {
            "pca": "M00A_pca_preview",
            "sample_correlation": "M00B_sample_correlation",
            "missingness": "M00C_missingness_overview",
            "intensity_distribution": "M00D_intensity_distribution",
        }
        key = mapping[target_plot]
        artifacts = {
            "figure_paths": initial_qc.get("figure_paths", {}).get(key, []),
            "table_path": initial_qc.get("table_paths", {}).get(
                {
                    "pca": "M00_pca_coordinates",
                    "sample_correlation": "M00_sample_correlation_matrix",
                    "missingness": "M00_sample_identification_counts",
                    "intensity_distribution": "M00_sample_identification_counts",
                }[target_plot],
                "",
            ),
        }
        actions = ["run_preprocess_only"]
    elif target_plot == "identification_barplot":
        stats = analysis.run_m01a()
        artifacts = {
            "figure_paths": _figure_pair(resolved["output_dir"], "M01A_identification_barplot"),
            "stats": stats,
        }
        actions = ["run_m01a"]
    elif target_plot == "dynamic_range":
        stats = analysis.run_m01b()
        artifacts = {
            "figure_paths": _figure_pair(resolved["output_dir"], "M01B_dynamic_range"),
            "stats": stats,
        }
        actions = ["run_m01b"]
    elif target_plot == "cumulative_identification":
        stats = analysis.run_m01c()
        artifacts = {
            "figure_paths": _figure_pair(resolved["output_dir"], "M01C_cumulative_identification"),
            "stats": stats,
        }
        actions = ["run_m01c"]
    elif target_plot == "venn_upset":
        stats = analysis.run_m01d()
        artifacts = {
            "figure_paths": _figure_pair(resolved["output_dir"], "M01D_venn_upset"),
            "stats": stats,
        }
        actions = ["run_m01d"]
    else:
        return WorkflowResult(
            assistant_message=f"当前还不支持图类型：{target_plot}。",
            status="needs_clarification",
            intent="run_plot",
            resolved_inputs=resolved,
            actions_run=[],
            artifacts={},
            warnings=[],
            needs_clarification=True,
            needs_confirmation=False,
            next_suggestions=["可选图包括 PCA、sample correlation、missingness、dynamic range 等。"],
            session_path=state.session_path,
        )

    return WorkflowResult(
        assistant_message=render_plot_message(target_plot, artifacts),
        status="completed",
        intent="run_plot",
        resolved_inputs=resolved,
        actions_run=actions,
        artifacts=artifacts,
        warnings=warnings,
        needs_clarification=False,
        needs_confirmation=False,
        next_suggestions=["如果需要，我也可以继续解释这张图。"],
        session_path=state.session_path,
    )


def _run_explain(state: ConversationState, resolved: dict[str, Any]) -> WorkflowResult:
    if not state.last_report_path or not Path(state.last_report_path).exists():
        return WorkflowResult(
            assistant_message="当前 session 里还没有现成报告可解释。请先运行预处理或完整 QC。",
            status="needs_clarification",
            intent="explain_results",
            resolved_inputs=resolved,
            actions_run=[],
            artifacts={},
            warnings=[],
            needs_clarification=True,
            needs_confirmation=False,
            next_suggestions=["例如：帮我做完整 QC。"],
            session_path=state.session_path,
        )

    payload, report_type = load_report_payload(state.last_report_path)
    return WorkflowResult(
        assistant_message=render_explanation_message(payload, report_type),
        status="completed",
        intent="explain_results",
        resolved_inputs=resolved,
        actions_run=["read_report"],
        artifacts={"report_path": state.last_report_path, "report_type": report_type},
        warnings=list(payload.get("qc_flags", {}).get("warnings", [])),
        needs_clarification=False,
        needs_confirmation=False,
        next_suggestions=["如果你想重跑，我也可以根据新的参数继续执行。"],
        session_path=state.session_path,
        report_summary={"report_path": state.last_report_path, "report_type": report_type},
    )


def _run_rerun(state: ConversationState, resolved: dict[str, Any]) -> WorkflowResult:
    last_intent = state.last_intent if state.last_intent in {"preprocess_only", "run_full_qc"} else "preprocess_only"
    intent = WorkflowIntent(name=last_intent, confidence=1.0, message="rerun", parameters={})
    return _execute_intent(state, intent, resolved)


def _run_rule_prompt(state: ConversationState, resolved: dict[str, Any]) -> WorkflowResult:
    payload = build_rule_prompt_payload(resolved["input_path"])
    classification = QualitativeAnalysis.classify_input(resolved["input_path"])
    return WorkflowResult(
        assistant_message=render_rule_message(),
        status="completed",
        intent="draft_input_rule",
        resolved_inputs=resolved,
        actions_run=["classify_input", "build_rule_prompt_payload"],
        artifacts={"classification": classification, "rule_prompt_payload": payload},
        warnings=[],
        needs_clarification=False,
        needs_confirmation=False,
        next_suggestions=["你可以根据返回的 YAML 草案继续补充用户规则。"],
        session_path=state.session_path,
        rule_prompt_payload=payload,
    )


def _build_analysis(resolved: dict[str, Any]) -> QualitativeAnalysis:
    config = M01Config(
        input_mode=str(resolved.get("input_mode", "auto")),
        output_dir=str(resolved.get("output_dir", "./output")),
        output_mode=str(resolved.get("output_mode", "default")),
        normalization=str(resolved.get("normalization", "auto")),
        min_valid_fraction=float(resolved.get("min_valid_fraction", 0.70)),
    )
    meta = resolved.get("meta_path") or None
    if config.input_mode == "canonical":
        return QualitativeAnalysis.from_canonical(resolved["input_path"], meta, config=config)
    return QualitativeAnalysis.from_raw(resolved["input_path"], meta, config=config)


def _figure_pair(output_dir: str, stem: str) -> list[str]:
    figures_dir = Path(output_dir) / "figures"
    return [str(figures_dir / f"{stem}.png"), str(figures_dir / f"{stem}.pdf")]


def _collect_output_figures(output_dir: Path) -> dict[str, list[str]]:
    figures_dir = output_dir / "figures"
    if not figures_dir.exists():
        return {}
    payload: dict[str, list[str]] = {}
    for path in sorted(figures_dir.glob("*")):
        payload.setdefault(path.stem, []).append(str(path))
    return payload


def _workspace_suggestions(manifest: Any) -> list[str]:
    if manifest.clarification_needed and manifest.tied_input_candidates:
        return ["请从 tied_input_candidates 中指定一个 input 文件后继续。"]
    if manifest.recommended_input_path:
        return [
            "你可以继续说“识别这个输入”。",
            "或者说“先做预处理”/“做完整 QC”。",
        ]
    return ["请提供一个主输入文件路径。"]


def _inspection_suggestions(classification: dict[str, Any], has_inspection: bool) -> list[str]:
    if classification.get("decision") == "matched" and has_inspection:
        return ["你可以继续说“先做预处理”或“做完整 QC”。"]
    return ["你可以继续让我生成规则草案。"]


def _state_after_result(
    state: ConversationState,
    result: WorkflowResult,
    resolved: dict[str, Any] | None = None,
) -> ConversationState:
    if resolved is not None:
        state.output_dir = str(resolved.get("output_dir", state.output_dir))
        state.workspace_path = str(resolved.get("workspace_path", state.workspace_path))
        state.input_path = str(resolved.get("input_path", state.input_path))
        state.meta_path = str(resolved.get("meta_path", state.meta_path))
        state.input_mode = str(resolved.get("input_mode", state.input_mode or "auto"))
        state.output_mode = str(resolved.get("output_mode", state.output_mode or "default"))
        state.normalization = str(resolved.get("normalization", state.normalization or "auto"))
        state.min_valid_fraction = float(resolved.get("min_valid_fraction", state.min_valid_fraction or 0.70))
    state.last_intent = result.intent if result.status == "completed" else state.last_intent
    state.last_artifacts = result.artifacts
    state.last_warnings = result.warnings
    state.last_suggestions = result.next_suggestions
    if result.workspace_manifest is not None:
        state.workspace_manifest = result.workspace_manifest
    if result.report_summary is not None:
        state.last_report_path = str(result.report_summary.get("report_path", state.last_report_path))
        state.last_report_type = str(result.report_summary.get("report_type", state.last_report_type))
        state.last_recognized_software = str(
            result.report_summary.get("software_id", state.last_recognized_software)
        )
    elif "classification" in result.artifacts:
        classification = result.artifacts["classification"]
        state.last_recognized_software = str(
            classification.get("predicted_software", state.last_recognized_software)
        )
    state.session_path = result.session_path or state.session_path
    if result.status == "completed" and result.needs_confirmation is False:
        if state.pending_confirmation and result.intent != "confirm_pending":
            state.pending_confirmation = {}
    return state
