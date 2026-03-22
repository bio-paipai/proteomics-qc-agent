from __future__ import annotations

import argparse
import json
from importlib import resources
from pathlib import Path
import sys

from .config import M01Config
from .conversation import load_conversation_state, run_conversation_turn
from .core import QualitativeAnalysis
from .recognition.signatures import SOFTWARE_SIGNATURES
from .rules import build_rule_prompt_payload, interactive_rule_builder, list_supported_input_modes


DETAILED_INSPECTION_INPUT_MODES = {"canonical", "diann"}


def _known_input_modes(extra_rule_dirs: list[str | Path] | None = None) -> list[str]:
    modes = {"auto", "canonical"}
    modes.update(signature.software_id for signature in SOFTWARE_SIGNATURES)
    modes.update(list_supported_input_modes(extra_rule_dirs=extra_rule_dirs))
    return sorted(modes)


def _build_config(args: argparse.Namespace) -> M01Config:
    return M01Config(
        input_mode=args.input_mode,
        normalization=args.normalization,
        min_valid_fraction=args.min_valid_fraction,
        output_dir=args.output,
        output_mode=getattr(args, "output_mode", "default"),
        rule_search_paths=tuple([args.rule_dir] if getattr(args, "rule_dir", "") else []),
    )


def _build_analysis(args: argparse.Namespace) -> QualitativeAnalysis:
    config = _build_config(args)
    meta_path = args.meta or None
    if args.input_mode == "canonical":
        return QualitativeAnalysis.from_canonical(args.input, meta_path, config=config)
    return QualitativeAnalysis.from_raw(args.input, meta_path, config=config)


def _print(payload: dict) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def command_run(args: argparse.Namespace) -> int:
    report = _build_analysis(args).run_all()
    _print(report.to_dict())
    return 0


def command_preprocess(args: argparse.Namespace) -> int:
    result = _build_analysis(args).run_preprocess_only()
    _print(result)
    return 0


def command_inspect(args: argparse.Namespace) -> int:
    rule_dirs: list[str | Path] | None = [args.rule_dir] if args.rule_dir else None
    supported_modes = _known_input_modes(rule_dirs)
    if args.input_mode == "auto":
        classification = QualitativeAnalysis.classify_input(args.input)
        predicted_mode = classification.get("recommended_input_mode", "")
        if classification["decision"] == "matched" and predicted_mode in DETAILED_INSPECTION_INPUT_MODES:
            result = QualitativeAnalysis.inspect_input(
                args.input,
                input_mode=predicted_mode,
                rule_dirs=rule_dirs,
            )
            _print({"status": "matched", "classification": classification, **result})
            return 0
        payload = {
            "status": "recognized" if classification["decision"] == "matched" else classification["decision"],
            "classification": classification,
            "supported_input_modes": supported_modes,
        }
        if args.interactive:
            payload["interactive_error"] = (
                "Interactive rule drafting is only used for DIA-NN-like imports after user confirmation."
            )
        _print(payload)
        return 0
    try:
        result = QualitativeAnalysis.inspect_input(
            args.input,
            input_mode=args.input_mode,
            rule_dirs=rule_dirs,
        )
        _print({"status": "matched", **result})
        return 0
    except Exception as exc:
        payload = build_rule_prompt_payload(args.input, error=str(exc))
        payload["supported_input_modes"] = supported_modes
        if args.interactive:
            if not sys.stdin.isatty():
                payload["interactive_error"] = "stdin is not interactive; cannot ask follow-up questions."
            else:
                rule, destination = interactive_rule_builder(
                    args.input,
                    save_path=args.save_rule,
                    save_dir=args.rule_dir,
                )
                payload["status"] = "rule_drafted"
                payload["saved_rule_path"] = str(destination)
                payload["drafted_rule"] = rule.to_document()
                refreshed_rule_dirs: list[str | Path] = [destination.parent]
                if rule_dirs:
                    refreshed_rule_dirs.extend(rule_dirs)
                try:
                    payload["post_save_inspection"] = QualitativeAnalysis.inspect_input(
                        args.input,
                        input_mode=rule.input_mode,
                        rule_dirs=refreshed_rule_dirs,
                    )
                except Exception as post_exc:
                    payload["post_save_error"] = str(post_exc)
        _print(payload)
    return 0


def command_demo(args: argparse.Namespace) -> int:
    fixture_dir = resources.files("proteomics_qc.resources.fixtures")
    input_path = fixture_dir / "diann_report.pg_matrix.tsv"
    meta_path = fixture_dir / "sample_info.csv"
    demo_args = argparse.Namespace(
        input=str(input_path),
        meta=str(meta_path),
        input_mode="diann",
        normalization=args.normalization,
        min_valid_fraction=args.min_valid_fraction,
        output=args.output,
        output_mode="default",
        rule_dir="",
    )
    report = _build_analysis(demo_args).run_all()
    _print(report.to_dict())
    return 0


def _conversation_kwargs(args: argparse.Namespace) -> dict:
    return {
        "message": getattr(args, "message", ""),
        "input_path": getattr(args, "input", ""),
        "workspace_path": getattr(args, "workspace", ""),
        "meta_path": getattr(args, "meta", ""),
        "output_dir": getattr(args, "output", "./output"),
        "input_mode": getattr(args, "input_mode", None),
        "output_mode": getattr(args, "output_mode", None),
        "normalization": getattr(args, "normalization", None),
        "min_valid_fraction": getattr(args, "min_valid_fraction", None),
    }


def command_chat(args: argparse.Namespace) -> int:
    result = run_conversation_turn(**_conversation_kwargs(args))
    _print(result.to_dict())
    return 0


def command_repl(args: argparse.Namespace) -> int:
    while True:
        try:
            message = input("pqc> ").strip()
        except EOFError:
            break
        if not message:
            continue
        if message.lower() in {"exit", "quit"}:
            break
        payload = _conversation_kwargs(args)
        payload["message"] = message
        result = run_conversation_turn(**payload)
        _print(result.to_dict())
    return 0


def command_session_show(args: argparse.Namespace) -> int:
    _print(load_conversation_state(args.output).to_dict())
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="pqc", description="Proteomics preprocessing and QC toolkit")
    subparsers = parser.add_subparsers(dest="command", required=True)
    builtins_help = ", ".join(_known_input_modes())

    def add_common_arguments(target: argparse.ArgumentParser) -> None:
        target.add_argument("--input", required=True, help="Input proteomics export or canonical package")
        target.add_argument("--meta", default="", help="Optional sample metadata CSV")
        target.add_argument(
            "--input-mode",
            default="auto",
            help=(
                f"Input mode name. Built-ins: {builtins_help}. "
                "Use `auto` to classify first, or `canonical` for an internal package generated by this project."
            ),
        )
        target.add_argument(
            "--normalization",
            default="auto",
            choices=["auto", "none", "median", "quantile"],
        )
        target.add_argument("--min-valid-fraction", default=0.70, type=float)
        target.add_argument("--output", default="./output")
        target.add_argument(
            "--output-mode",
            default="default",
            choices=["default", "audit"],
            help="`default` writes simplified user-facing outputs; `audit` also writes detailed intermediate artifacts.",
        )
        target.add_argument(
            "--rule-dir",
            default="",
            help="Optional extra directory containing user YAML rules.",
        )

    run_parser = subparsers.add_parser("run", help="Run preprocessing and full M01 QC")
    add_common_arguments(run_parser)
    run_parser.set_defaults(func=command_run)

    preprocess_parser = subparsers.add_parser("preprocess", help="Run canonical conversion and preprocessing only")
    add_common_arguments(preprocess_parser)
    preprocess_parser.set_defaults(func=command_preprocess)

    inspect_parser = subparsers.add_parser("inspect-input", help="Inspect input format and adapter mapping")
    inspect_parser.add_argument("--input", required=True)
    inspect_parser.add_argument(
        "--input-mode",
        default="auto",
        help=(
            f"Input mode name. Built-ins: auto, {builtins_help}. "
            "Custom user-rule modes are also allowed."
        ),
    )
    inspect_parser.add_argument("--rule-dir", default="", help="Optional extra directory containing user YAML rules.")
    inspect_parser.add_argument(
        "--interactive",
        action="store_true",
        help="Ask follow-up questions and draft a user rule when the file is not recognized.",
    )
    inspect_parser.add_argument(
        "--save-rule",
        default="",
        help="Explicit path to save the drafted user rule YAML.",
    )
    inspect_parser.set_defaults(func=command_inspect)

    demo_parser = subparsers.add_parser("demo", help="Run an in-repo example")
    demo_parser.add_argument(
        "--normalization",
        default="auto",
        choices=["auto", "none", "median", "quantile"],
    )
    demo_parser.add_argument("--min-valid-fraction", default=0.70, type=float)
    demo_parser.add_argument("--output", default="./output/demo")
    demo_parser.set_defaults(func=command_demo)

    def add_conversation_arguments(target: argparse.ArgumentParser, require_message: bool = False) -> None:
        target.add_argument("--message", required=require_message, help="Natural-language workflow request")
        target.add_argument("--input", default="", help="Optional input result table or canonical package path")
        target.add_argument("--workspace", default="", help="Optional workspace directory to scan")
        target.add_argument("--meta", default="", help="Optional sample metadata CSV")
        target.add_argument("--output", default="./output", help="Output directory and session anchor")
        target.add_argument("--input-mode", default=None, help="Optional explicit input mode override")
        target.add_argument(
            "--normalization",
            default=None,
            choices=["auto", "none", "median", "quantile"],
        )
        target.add_argument("--min-valid-fraction", default=None, type=float)
        target.add_argument(
            "--output-mode",
            default=None,
            choices=["default", "audit"],
        )

    chat_parser = subparsers.add_parser("chat", help="Run one natural-language conversation turn")
    add_conversation_arguments(chat_parser, require_message=True)
    chat_parser.set_defaults(func=command_chat)

    repl_parser = subparsers.add_parser("repl", help="Start an interactive conversation loop")
    add_conversation_arguments(repl_parser, require_message=False)
    repl_parser.set_defaults(func=command_repl)

    session_parser = subparsers.add_parser("session-show", help="Show the saved conversation session")
    session_parser.add_argument("--output", default="./output", help="Output directory and session anchor")
    session_parser.set_defaults(func=command_session_show)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
