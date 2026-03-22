from __future__ import annotations

from importlib import resources
import os
from pathlib import Path
from typing import Any

import yaml  # type: ignore[import-untyped]

from ..paths import default_rules_dir, default_user_rules_dir
from .schema import LoadedRule, OutputRule


def builtin_rules_resource_uri() -> str:
    return "package://proteomics_qc.resources.rules/builtin_output_rules.yaml"


def default_rule_dirs(base_dir: str | Path | None = None) -> list[Path]:
    candidates = [
        default_rules_dir(base_dir),
        default_user_rules_dir(base_dir),
    ]
    env_dirs = os.environ.get("PQC_RULE_DIRS", "")
    for raw_path in env_dirs.split(os.pathsep):
        if raw_path.strip():
            candidates.append(Path(raw_path.strip()))
    if os.environ.get("PQC_RULE_DIR"):
        candidates.append(Path(os.environ["PQC_RULE_DIR"]))
    deduped: list[Path] = []
    seen: set[Path] = set()
    for path in candidates:
        resolved = path.expanduser()
        if resolved not in seen:
            deduped.append(resolved)
            seen.add(resolved)
    return deduped


def iter_rule_files(paths: list[Path]) -> list[Path]:
    files: list[Path] = []
    for path in paths:
        if not path.exists():
            continue
        if path.is_file() and path.suffix.lower() in {".yaml", ".yml"}:
            files.append(path)
            continue
        if path.is_dir():
            for child in sorted(path.glob("*.y*ml")):
                files.append(child)
    return files


def load_rule_documents(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as handle:
        payload = yaml.safe_load(handle) or {}
    if isinstance(payload, dict) and "rules" in payload:
        rules = payload["rules"]
    elif isinstance(payload, list):
        rules = payload
    elif isinstance(payload, dict):
        rules = [payload]
    else:
        rules = []
    return [rule for rule in rules if isinstance(rule, dict)]


def rule_from_mapping(payload: dict[str, Any]) -> OutputRule:
    normalized = {
        key: value
        for key, value in payload.items()
        if key in OutputRule.__dataclass_fields__
    }
    return OutputRule(**normalized)


def load_rule_registry(
    extra_rule_dirs: list[str | Path] | None = None,
    base_dir: str | Path | None = None,
) -> dict[str, LoadedRule]:
    registry: dict[str, LoadedRule] = {}
    builtin_resource = resources.files("proteomics_qc.resources.rules").joinpath(
        "builtin_output_rules.yaml"
    )
    with resources.as_file(builtin_resource) as builtin_path:
        for mapping in load_rule_documents(Path(builtin_path)):
            rule = rule_from_mapping(mapping)
            if rule.enabled:
                registry[rule.input_mode] = LoadedRule(
                    rule=rule,
                    source="builtin",
                    path=builtin_rules_resource_uri(),
                )
    dynamic_paths = default_rule_dirs(base_dir=base_dir)
    for extra in extra_rule_dirs or []:
        dynamic_paths.append(Path(extra))
    for path in iter_rule_files(dynamic_paths):
        for mapping in load_rule_documents(path):
            rule = rule_from_mapping(mapping)
            if rule.enabled:
                registry[rule.input_mode] = LoadedRule(
                    rule=rule,
                    source="user",
                    path=str(path.resolve()),
                )
    return registry


def list_supported_input_modes(
    extra_rule_dirs: list[str | Path] | None = None,
    base_dir: str | Path | None = None,
) -> list[str]:
    return sorted(load_rule_registry(extra_rule_dirs=extra_rule_dirs, base_dir=base_dir))


def find_rule_by_mode(
    input_mode: str,
    extra_rule_dirs: list[str | Path] | None = None,
    base_dir: str | Path | None = None,
) -> LoadedRule:
    registry = load_rule_registry(extra_rule_dirs=extra_rule_dirs, base_dir=base_dir)
    if input_mode not in registry:
        raise ValueError(
            f"Unsupported input_mode: {input_mode}. "
            f"Known modes: {', '.join(sorted(registry))}"
        )
    return registry[input_mode]
