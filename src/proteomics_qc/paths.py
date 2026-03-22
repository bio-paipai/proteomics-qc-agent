from __future__ import annotations

from pathlib import Path


DATA_DIRNAME = "data"
SOFTWARE_DIRNAME = "software"
CASES_DIRNAME = "cases"
RULES_DIRNAME = "rules"
USER_RULES_DIRNAME = "user"


def resolve_base_dir(base_dir: str | Path | None = None) -> Path:
    return Path(base_dir or Path.cwd()).resolve()


def software_root(base_dir: str | Path | None = None) -> Path:
    return resolve_base_dir(base_dir) / DATA_DIRNAME / SOFTWARE_DIRNAME


def default_cases_dir(base_dir: str | Path | None = None) -> Path:
    return software_root(base_dir) / CASES_DIRNAME


def default_rules_dir(base_dir: str | Path | None = None) -> Path:
    return software_root(base_dir) / RULES_DIRNAME


def default_user_rules_dir(base_dir: str | Path | None = None) -> Path:
    return default_rules_dir(base_dir) / USER_RULES_DIRNAME
