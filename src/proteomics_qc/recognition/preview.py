from __future__ import annotations

import io
from pathlib import Path
from typing import Any
from zipfile import ZipFile

import pandas as pd

from .._rules.loader import TABLE_SUFFIXES, guess_header_row
from ..utils import infer_separator


PREVIEW_BYTES = 128 * 1024
PREVIEW_ROWS = 8


def choose_directory_member(path: Path) -> Path:
    members = [
        member
        for member in path.iterdir()
        if member.is_file() and member.suffix.lower() in TABLE_SUFFIXES
    ]
    if not members:
        raise ValueError(f"No table-like members found inside directory: {path}")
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


def choose_archive_member(path: Path) -> str:
    with ZipFile(path) as archive:
        members = [
            info.filename
            for info in archive.infolist()
            if not info.is_dir() and Path(info.filename).suffix.lower() in TABLE_SUFFIXES
        ]
    if not members:
        raise ValueError(f"No table-like members found inside archive: {path}")
    preferred = sorted(
        members,
        key=lambda member: (
            "protein" not in member.lower(),
            "report" not in member.lower(),
            len(member),
        ),
    )
    return preferred[0]


def preview_text(path: Path) -> tuple[str, dict[str, Any]]:
    metadata: dict[str, Any] = {
        "archive_member": "",
        "directory_member": "",
        "sheet_name": None,
        "header_row": None,
    }
    if path.is_dir():
        member = choose_directory_member(path)
        metadata["directory_member"] = member.name
        with member.open("r", encoding="utf-8", errors="replace") as handle:
            return handle.read(PREVIEW_BYTES), metadata
    if path.suffix.lower() == ".zip":
        member = choose_archive_member(path)
        metadata["archive_member"] = member
        with ZipFile(path) as archive:
            with archive.open(member) as handle:
                return handle.read(PREVIEW_BYTES).decode("utf-8", errors="replace"), metadata
    with path.open("r", encoding="utf-8", errors="replace") as handle:
        return handle.read(PREVIEW_BYTES), metadata


def preview_dataframe(path: Path) -> tuple[pd.DataFrame, dict[str, Any], list[str]]:
    suffix = path.suffix.lower()
    metadata: dict[str, Any] = {
        "archive_member": "",
        "directory_member": "",
        "sheet_name": None,
        "header_row": None,
    }
    raw_preview_lines: list[str] = []
    if path.is_dir():
        text, text_meta = preview_text(path)
        raw_preview_lines = text.splitlines()[:10]
        skip_rows = guess_header_row(text)
        metadata.update(text_meta)
        metadata["header_row"] = skip_rows
        virtual_path = Path(metadata["directory_member"] or path.name)
        dataframe = pd.read_csv(
            io.StringIO(text),
            sep=infer_separator(virtual_path),
            low_memory=False,
            skiprows=skip_rows,
            nrows=PREVIEW_ROWS,
        )
        return dataframe, metadata, raw_preview_lines
    if suffix in {".xlsx", ".xls"}:
        dataframe = pd.read_excel(path, nrows=PREVIEW_ROWS)
        metadata["sheet_name"] = 0
        return dataframe, metadata, raw_preview_lines
    if suffix in {".csv", ".tsv", ".txt", ".zip"}:
        text, text_meta = preview_text(path)
        raw_preview_lines = text.splitlines()[:10]
        skip_rows = guess_header_row(text)
        metadata.update(text_meta)
        metadata["header_row"] = skip_rows
        virtual_path = path if suffix != ".zip" else Path(metadata["archive_member"] or path.name)
        dataframe = pd.read_csv(
            io.StringIO(text),
            sep=infer_separator(virtual_path),
            low_memory=False,
            skiprows=skip_rows,
            nrows=PREVIEW_ROWS,
        )
        return dataframe, metadata, raw_preview_lines
    dataframe = pd.read_csv(path, sep=None, engine="python", low_memory=False, nrows=PREVIEW_ROWS)
    return dataframe, metadata, raw_preview_lines
