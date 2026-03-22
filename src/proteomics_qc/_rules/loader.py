from __future__ import annotations

import io
from pathlib import Path
from typing import Any
from zipfile import ZipFile

import pandas as pd

from ..utils import infer_separator
from .schema import OutputRule


TABLE_SUFFIXES = {".csv", ".tsv", ".txt", ".xls", ".xlsx"}
GENERIC_HEADER_PATTERNS = (
    ("prot_acc",),
    ("protein ids",),
    ("protein.group",),
    ("protein id",),
    ("accession",),
    ("feature_id",),
)


def select_archive_member(zip_path: Path, rule: OutputRule | None = None) -> str:
    with ZipFile(zip_path) as archive:
        members = [
            info.filename
            for info in archive.infolist()
            if not info.is_dir() and Path(info.filename).suffix.lower() in TABLE_SUFFIXES
        ]
    if not members:
        raise ValueError(f"No table-like members found inside archive: {zip_path}")
    hints = [hint.lower() for hint in (rule.archive_member_hints if rule else [])]
    if hints:
        for member in members:
            lowered = member.lower()
            if all(hint in lowered for hint in hints):
                return member
        for member in members:
            lowered = member.lower()
            if any(hint in lowered for hint in hints):
                return member
    return members[0]


def select_directory_member(directory_path: Path) -> Path:
    members = [
        member
        for member in directory_path.iterdir()
        if member.is_file() and member.suffix.lower() in TABLE_SUFFIXES
    ]
    if not members:
        raise ValueError(f"No table-like members found inside directory: {directory_path}")
    preferred = sorted(
        members,
        key=lambda member: (
            "pg_matrix" not in member.name.lower(),
            "protein" not in member.name.lower(),
            "report" not in member.name.lower(),
            len(member.name),
        ),
    )
    return preferred[0]


def read_text_from_path(
    path: Path,
    rule: OutputRule | None = None,
) -> tuple[str, dict[str, Any]]:
    metadata: dict[str, Any] = {"archive_member": "", "directory_member": ""}
    if path.is_dir():
        member = select_directory_member(path)
        metadata["directory_member"] = member.name
        with member.open("r", encoding="utf-8", errors="replace") as handle:
            return handle.read(), metadata
    if path.suffix.lower() == ".zip":
        member = select_archive_member(path, rule)
        with ZipFile(path) as archive:
            data = archive.read(member)
        metadata["archive_member"] = member
        return data.decode("utf-8", errors="replace"), metadata
    with path.open("r", encoding="utf-8", errors="replace") as handle:
        return handle.read(), metadata


def detect_header_row(text: str, tokens: list[str]) -> int | None:
    if not tokens:
        return None
    lowered_tokens = [token.lower() for token in tokens]
    for index, line in enumerate(text.splitlines()):
        lowered = line.lower()
        if all(token in lowered for token in lowered_tokens):
            return index
    return None


def guess_header_row(text: str) -> int | None:
    for patterns in GENERIC_HEADER_PATTERNS:
        guess = detect_header_row(text, list(patterns))
        if guess is not None:
            return guess
    return None


def read_text_table(
    text: str,
    virtual_path: Path,
    rule: OutputRule | None = None,
    nrows: int | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    metadata: dict[str, Any] = {"header_row": None}
    skip_rows = rule.skip_rows if rule else None
    if skip_rows is None:
        if rule and rule.header_contains_all:
            skip_rows = detect_header_row(text, rule.header_contains_all)
        if skip_rows is None:
            skip_rows = guess_header_row(text)
    metadata["header_row"] = skip_rows
    dataframe = pd.read_csv(
        io.StringIO(text),
        sep=infer_separator(virtual_path),
        low_memory=False,
        skiprows=skip_rows,
        nrows=nrows,
    )
    return dataframe, metadata


def read_table_with_rule(
    path: str | Path,
    rule: OutputRule | None = None,
    nrows: int | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    file_path = Path(path)
    suffix = file_path.suffix.lower()
    metadata: dict[str, Any] = {"archive_member": "", "directory_member": "", "header_row": None, "sheet_name": None}
    if file_path.is_dir():
        text, text_meta = read_text_from_path(file_path, rule=rule)
        member_name = text_meta["directory_member"]
        dataframe, df_meta = read_text_table(text, Path(member_name), rule=rule, nrows=nrows)
        return dataframe, {**metadata, **text_meta, **df_meta}
    if suffix in {".xlsx", ".xls"}:
        sheet_name = 0 if rule is None or rule.sheet_name is None else rule.sheet_name
        dataframe = pd.read_excel(file_path, sheet_name=sheet_name, nrows=nrows)
        metadata["sheet_name"] = sheet_name
        return dataframe, metadata
    if suffix == ".zip":
        text, text_meta = read_text_from_path(file_path, rule=rule)
        member = text_meta["archive_member"]
        dataframe, df_meta = read_text_table(text, Path(member), rule=rule, nrows=nrows)
        return dataframe, {**metadata, **text_meta, **df_meta}
    if suffix in {".csv", ".tsv", ".txt"}:
        text, text_meta = read_text_from_path(file_path, rule=rule)
        dataframe, df_meta = read_text_table(text, file_path, rule=rule, nrows=nrows)
        return dataframe, {**metadata, **text_meta, **df_meta}
    dataframe = pd.read_csv(file_path, sep=None, engine="python", low_memory=False, nrows=nrows)
    return dataframe, metadata
