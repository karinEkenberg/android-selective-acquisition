"""Hash manifest written after each run, stored separately from the data (issue #13).

One CSV row per file in ``data/``. The manifest sits next to ``data/``, never
inside it. It opens in a spreadsheet, and in PowerShell with ``Import-Csv``.
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any, Iterable

FIELDS = ("file", "sha256", "bytes", "acquired_utc", "state", "artifact", "source", "device_sha256")


def write_manifest(path: Path, file_entries: Iterable[dict[str, Any]]) -> int:
    """Write one row per ``file_acquired`` log entry. Returns the number of rows."""
    rows = 0
    # utf-8-sig: Excel and Windows PowerShell then read å, ä and ö correctly.
    with open(path, "x", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, FIELDS, lineterminator="\n")
        writer.writeheader()
        for entry in file_entries:
            writer.writerow(
                {
                    "file": entry["file"],
                    "sha256": entry["sha256"],
                    "bytes": entry["bytes"],
                    "acquired_utc": entry["finished_utc"],
                    "state": entry.get("state", "complete"),
                    "artifact": entry.get("artifact", ""),
                    "source": entry["source"],
                    "device_sha256": entry.get("device_sha256") or "",
                }
            )
            rows += 1
    return rows


def read_manifest(path: Path) -> list[dict[str, str]]:
    """Read a manifest. Raises ValueError if it is not a valid one."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if tuple(reader.fieldnames or ()) != FIELDS:
            raise ValueError("unexpected columns")
        rows = list(reader)
    if any(None in row or None in row.values() or not row["bytes"].isdigit() for row in rows):
        raise ValueError("damaged row")
    return rows
