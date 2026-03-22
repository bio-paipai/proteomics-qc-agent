from __future__ import annotations

from pathlib import Path
import re
from typing import Any

import yaml  # type: ignore[import-untyped]

from ..paths import default_user_rules_dir
from ..utils import is_numeric_like, json_safe_dict
from .loader import read_table_with_rule, read_text_from_path
from .schema import OutputRule


def suggest_identifier_columns(columns: list[str]) -> list[str]:
    keywords = ("protein", "prot", "accession", "feature")
    suggestions = [
        column for column in columns if any(keyword in column.lower() for keyword in keywords)
    ]
    return suggestions[:6]


def suggest_gene_columns(columns: list[str]) -> list[str]:
    keywords = ("gene", "symbol", "description")
    suggestions = [column for column in columns if any(keyword in column.lower() for keyword in keywords)]
    return suggestions[:6]


def suggest_sample_columns(dataframe) -> list[str]:
    suggestions = [column for column in dataframe.columns if is_numeric_like(dataframe[column])]
    return [str(column) for column in suggestions[:12]]


def suggest_file_hints(path: Path) -> list[str]:
    tokens = re.split(r"[^a-zA-Z0-9]+", path.stem.lower())
    return [token for token in tokens if token][:4]


def build_llm_rule_prompt(payload: dict[str, Any]) -> str:
    suggestions = payload.get("suggestions", {})
    return (
        "请根据以下蛋白质组学输出文件信息，生成一个 `proteomics-qc-agent` 可直接使用的 YAML 规则。"
        "要求输出严格使用 YAML，顶层为 `version: 1` 和 `rules:`，并至少包含："
        "`input_mode`, `source_engine`, `support_tier`, `description`, `file_hints`, "
        "`identifier_candidates`, `accession_candidates`, `gene_symbol_candidates`, `description_candidates`, "
        "`preferred_prefixes`, `value_scale`, `value_normalization_state`, "
        "`explicit_sample_columns`, `required_columns`, `header_contains_all`, `skip_rows`, `notes`。\n\n"
        f"文件名: {payload.get('file_name')}\n"
        f"后缀: {payload.get('suffix')}\n"
        f"初步报错: {payload.get('error', '')}\n"
        f"表头候选: {payload.get('columns', [])}\n"
        f"候选 identifier 列: {suggestions.get('identifier_candidates', [])}\n"
        f"候选 gene 列: {suggestions.get('gene_candidates', [])}\n"
        f"候选 sample 列: {suggestions.get('sample_columns', [])}\n"
        f"文件提示词建议: {suggestions.get('file_hints', [])}\n"
        f"原始预览行: {payload.get('raw_preview_lines', [])}\n"
        f"表格预览: {payload.get('preview_rows', [])}\n"
        "如果文件不是标准 protein-level 矩阵，也请在 `notes` 中明确说明，"
        "并尽量给出最稳妥的列映射、header 行定位方式或 archive member 提示。"
    )


def build_rule_prompt_payload(input_path: str | Path, error: str = "") -> dict[str, Any]:
    path = Path(input_path)
    payload: dict[str, Any] = {
        "status": "unmatched",
        "path": str(path),
        "file_name": path.name,
        "suffix": path.suffix.lower(),
        "size_bytes": path.stat().st_size if path.exists() else None,
        "error": error,
    }
    raw_preview_lines: list[str] = []
    try:
        text, text_meta = read_text_from_path(path)
        raw_preview_lines = text.splitlines()[:10]
        payload.update(text_meta)
    except Exception as exc:
        payload["text_preview_error"] = str(exc)
    try:
        dataframe, read_meta = read_table_with_rule(path, nrows=5)
        preview = dataframe.fillna("").head(5).astype(str)
        payload.update(read_meta)
        payload["columns"] = [str(column) for column in dataframe.columns.tolist()]
        payload["preview_rows"] = preview.to_dict(orient="records")
        payload["suggestions"] = {
            "identifier_candidates": suggest_identifier_columns(payload["columns"]),
            "gene_candidates": suggest_gene_columns(payload["columns"]),
            "sample_columns": suggest_sample_columns(dataframe),
            "file_hints": suggest_file_hints(path),
        }
    except Exception as exc:
        payload["table_preview_error"] = str(exc)
        payload["columns"] = []
        payload["preview_rows"] = []
        payload["suggestions"] = {
            "identifier_candidates": [],
            "gene_candidates": [],
            "sample_columns": [],
            "file_hints": suggest_file_hints(path),
        }
    payload["raw_preview_lines"] = raw_preview_lines
    payload["llm_rule_prompt"] = build_llm_rule_prompt(payload)
    return json_safe_dict(payload)


def prompt(default: str, message: str) -> str:
    answer = input(f"{message} [{default}]: ").strip()
    return answer or default


def split_csv_like(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def save_rule(rule: OutputRule, path: str | Path) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8") as handle:
        yaml.safe_dump(rule.to_document(), handle, sort_keys=False, allow_unicode=True)


def interactive_rule_builder(
    input_path: str | Path,
    save_path: str | Path | None = None,
    save_dir: str | Path | None = None,
    base_dir: str | Path | None = None,
) -> tuple[OutputRule, Path]:
    payload = build_rule_prompt_payload(input_path)
    suggestions = payload["suggestions"]
    default_mode = prompt("custom_export", "input_mode")
    default_source = prompt(default_mode, "source_engine")
    support_tier = prompt(
        "experimental",
        "support_tier (first-tier/second-tier/third-tier/experimental)",
    )
    description = prompt(f"{default_source} exported result table", "description")
    file_hints = split_csv_like(
        prompt(
            ",".join(suggestions.get("file_hints", [])[:3]) or default_mode,
            "file_hints (comma separated)",
        )
    )
    identifier = prompt(
        ",".join(suggestions.get("identifier_candidates", [])[:2]) or "feature_id",
        "identifier_candidates (comma separated)",
    )
    gene = prompt(
        ",".join(suggestions.get("gene_candidates", [])[:2]),
        "gene_candidates (comma separated, empty allowed)",
    )
    preferred_prefixes = split_csv_like(
        prompt("", "preferred_prefixes (comma separated, empty means numeric fallback)")
    )
    explicit_sample_columns = split_csv_like(
        prompt(
            ",".join(suggestions.get("sample_columns", [])),
            "explicit_sample_columns (comma separated)",
        )
    )
    header_contains_all = split_csv_like(
        prompt("", "header_contains_all (comma separated tokens, optional)")
    )
    notes = split_csv_like(
        prompt("created interactively from inspect-input", "notes (comma separated)")
    )
    rule = OutputRule(
        input_mode=default_mode,
        source_engine=default_source,
        support_tier=support_tier,
        description=description,
        file_hints=file_hints,
        identifier_candidates=split_csv_like(identifier),
        gene_candidates=split_csv_like(gene),
        preferred_prefixes=preferred_prefixes,
        explicit_sample_columns=explicit_sample_columns,
        header_contains_all=header_contains_all,
        notes=notes,
        min_reason_count=1 if explicit_sample_columns else 2,
    )
    if save_path:
        destination = Path(save_path)
    else:
        destination_root = Path(save_dir) if save_dir else default_user_rules_dir(base_dir)
        destination = destination_root / f"{rule.input_mode}.yaml"
    destination.parent.mkdir(parents=True, exist_ok=True)
    save_rule(rule, destination)
    return rule, destination
