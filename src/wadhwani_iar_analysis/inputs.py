"""Shared UTF-8 CSV and label handling for batch inputs."""

import csv
from collections.abc import Iterator
from pathlib import Path


def label(value: str) -> str:
    """Trim and collapse whitespace while preserving case and leading zeros."""
    return " ".join(value.split())


def read_rows(path: Path, *, unique: str) -> Iterator[tuple[str, dict[str, str]]]:
    """Check common identifiers and structure without including row data in errors."""
    seen = set()
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        header = [name.strip() for name in next((row for row in reader if row), [])]
        if not header:
            return
        if len(set(header)) != len(header) or "" in header:
            raise ValueError(f"{path.name} needs unique, nonempty column names.")
        keys = {unique, "child_id"}
        if missing := keys.difference(header):
            raise ValueError(f"{path.name} needs " + ", ".join(sorted(missing)))
        for row in reader:
            if not row:
                continue
            where = f"{path.name} line {reader.line_num}"
            if len(row) != len(header):
                raise ValueError(
                    f"{where}: expected {len(header)} fields, got {len(row)}."
                )
            data = dict(zip(header, (cell.strip() for cell in row), strict=True))
            for key in keys:
                if not data[key]:
                    raise ValueError(f"{where}: missing {key}.")
            if data[unique] in seen:
                raise ValueError(f"{where}: duplicate {unique}.")
            seen.add(data[unique])
            yield where, data
