from __future__ import annotations

from ._rules.fallback import (
    build_llm_rule_prompt,
    build_rule_prompt_payload,
    interactive_rule_builder,
    save_rule,
)
from ._rules.loader import (
    GENERIC_HEADER_PATTERNS,
    TABLE_SUFFIXES,
    detect_header_row,
    guess_header_row,
    read_table_with_rule,
    read_text_from_path,
)
from ._rules.registry import (
    builtin_rules_resource_uri,
    default_rule_dirs,
    find_rule_by_mode,
    iter_rule_files,
    list_supported_input_modes,
    load_rule_documents,
    load_rule_registry,
    rule_from_mapping,
)
from ._rules.schema import LoadedRule, OutputRule

__all__ = [
    "GENERIC_HEADER_PATTERNS",
    "TABLE_SUFFIXES",
    "LoadedRule",
    "OutputRule",
    "build_llm_rule_prompt",
    "build_rule_prompt_payload",
    "builtin_rules_resource_uri",
    "default_rule_dirs",
    "detect_header_row",
    "find_rule_by_mode",
    "guess_header_row",
    "interactive_rule_builder",
    "iter_rule_files",
    "list_supported_input_modes",
    "load_rule_documents",
    "load_rule_registry",
    "read_table_with_rule",
    "read_text_from_path",
    "rule_from_mapping",
    "save_rule",
]
