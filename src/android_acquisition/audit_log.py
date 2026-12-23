"""Audit log for the chain of custody (issue #11).

Follows the requirements list for the log and hash module (docs/standards):

- every entry has a UTC timestamp, the examiner and the case id
- every adb command is logged with exact arguments, start and end time,
  exit code, number of bytes returned and any error message
- every acquired file is hashed with SHA-256 right after it is written
- file hashes are kept in a separate file (hashes.sha256), apart from the data
- the log itself is hashed when the run ends (audit_log.jsonl.sha256)

The log is JSON Lines: one JSON object per line, appended and flushed to disk
as soon as it happens. Each entry also stores the SHA-256 of the previous
entry, so an entry that is changed, removed or moved later breaks the chain.
``verify_run`` lets a third party check all of this without the device.

Layout of one run folder::

    <serial>_<UTC time>/
        data/                    acquired files (evidence)
        audit_log.jsonl          the log
        audit_log.jsonl.sha256   hash of the finished log
        hashes.sha256            SHA-256 of every file in data/, written file by file
        manifest.csv             every file in data/ with SHA-256, size and time
        report.html              summary of the run

The manifest and the report are written just before the log is closed, and their
hashes are logged. The hash of the finished log therefore covers all of them.
"""

from __future__ import annotations

import csv
import getpass
import hashlib
import json
import os
import platform
import socket
import stat
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from android_acquisition import __version__
from android_acquisition.adb import CommandRecord, utc_now
from android_acquisition.hashing import sha256_file
from android_acquisition.manifest import read_manifest, write_manifest
from android_acquisition.report import build_report

LOG_NAME = "audit_log.jsonl"
LOG_HASH_NAME = "audit_log.jsonl.sha256"
HASHES_NAME = "hashes.sha256"
MANIFEST_NAME = "manifest.csv"
REPORT_NAME = "report.html"
DATA_DIR = "data"
GENESIS = "0" * 64  # "previous hash" of the first entry


def _entry_hash(entry: dict[str, Any]) -> str:
    """SHA-256 of an entry in a fixed form (sorted keys, no spaces), without its own hash."""
    body = {k: v for k, v in entry.items() if k != "entry_sha256"}
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _make_read_only(path: Path) -> None:
    """Protect a finished file against accidental changes (not against intent: see the hash)."""
    path.chmod(stat.S_IREAD | stat.S_IRGRP | stat.S_IROTH)


class AuditLog:
    """Append-only, hash-chained log for one acquisition run."""

    def __init__(self, folder: str | Path, examiner: str, case_id: str | None = None):
        if not examiner or not examiner.strip():
            raise ValueError("An examiner is required for the audit log.")
        self.folder = Path(folder)
        self.data_dir = self.folder / DATA_DIR
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.folder / LOG_NAME
        self.hashes_path = self.folder / HASHES_NAME
        if self.path.exists():
            raise FileExistsError(f"An audit log already exists in {self.folder}; never overwrite one.")
        self.examiner = examiner.strip()
        self.case_id = case_id
        self.seq = 0
        self.prev_hash = GENESIS
        self.closed = False
        self.failures = 0
        self.entries: list[dict[str, Any]] = []  # same as on disk, used for manifest and report

    # --- writing -------------------------------------------------------------

    def record(self, event: str, status: str = "SUCCESS", **fields: Any) -> dict[str, Any]:
        """Append one entry and flush it to disk at once."""
        if self.closed:
            raise RuntimeError("The audit log is closed.")
        self.seq += 1
        entry: dict[str, Any] = {
            "seq": self.seq,
            "timestamp_utc": utc_now(),
            "event": event,
            "status": status,
            "examiner": self.examiner,
            "case_id": self.case_id,
            **fields,
            "prev_entry_sha256": self.prev_hash,
        }
        entry["entry_sha256"] = _entry_hash(entry)
        line = json.dumps(entry, ensure_ascii=False, sort_keys=False)
        with open(self.path, "a", encoding="utf-8", newline="\n") as f:
            f.write(line + "\n")
            f.flush()
            os.fsync(f.fileno())
        self.prev_hash = entry["entry_sha256"]
        self.entries.append(entry)
        if status != "SUCCESS":
            self.failures += 1
        return entry

    def start(self, argv: list[str] | None = None) -> dict[str, Any]:
        """First entry: who ran what, with which tool, on which workstation."""
        return self.record(
            "session_start",
            tool="android-selective-acquisition",
            tool_version=__version__,
            tool_command=argv if argv is not None else sys.argv,
            python_version=platform.python_version(),
            os=platform.platform(),
            workstation=socket.gethostname(),
            os_user=getpass.getuser(),
        )

    def command(self, rec: CommandRecord) -> dict[str, Any]:
        """Log one adb command (used as Adb.on_command)."""
        ok = rec.returncode == 0 and rec.error is None
        return self.record(
            "adb_command",
            status="SUCCESS" if ok else "FAIL",
            started_utc=rec.started_utc,
            finished_utc=rec.finished_utc,
            command=rec.command,
            exit_code=rec.returncode,
            bytes_returned=rec.stdout_bytes,
            error=rec.error,
        )

    def device(self, device: dict[str, Any]) -> dict[str, Any]:
        return self.record("device_identified", device=device)

    def error(self, message: str, **fields: Any) -> dict[str, Any]:
        return self.record("error", status="FAIL", message=message, **fields)

    def add_file(self, path: str | Path, source: str, **extra: Any) -> dict[str, Any]:
        """Hash a file in data/ right after it was written, log it and add it to hashes.sha256.

        The file is made read-only once it is hashed.

        ``source`` says where on the device the data came from (path or content:// URI).
        """
        path = Path(path)
        rel = path.resolve().relative_to(self.folder.resolve()).as_posix()
        started = utc_now()
        digest = sha256_file(path)
        size = path.stat().st_size
        _make_read_only(path)
        with open(self.hashes_path, "a", encoding="utf-8", newline="\n") as f:
            f.write(f"{digest}  {rel}\n")
            f.flush()
            os.fsync(f.fileno())
        return self.record(
            "file_acquired",
            started_utc=started,
            finished_utc=utc_now(),
            source=source,
            file=rel,
            bytes=size,
            sha256=digest,
            **extra,
        )

    def _add_leftover_files(self) -> None:
        """Hash files that an interrupted copy left in data/, and mark them as incomplete.

        Nothing is deleted, and no file in data/ is left out of the manifest.
        """
        known = {e["file"] for e in self.entries if e["event"] == "file_acquired"}
        for path in sorted(p for p in self.data_dir.rglob("*") if p.is_file()):
            rel = path.relative_to(self.folder).as_posix()
            if rel not in known:
                self.error("Incomplete file left by a failed command", file=rel)
                self.add_file(path, source="unknown (failed command, see log)", state="incomplete")

    def finish(self) -> str:
        """Write the manifest and the report, log their hashes and close the log.

        Returns the SHA-256 of the log (see close).
        """
        self._add_leftover_files()
        finished = utc_now()

        manifest_path = self.folder / MANIFEST_NAME
        files = [e for e in self.entries if e["event"] == "file_acquired"]
        count = write_manifest(manifest_path, files)
        manifest_hash = sha256_file(manifest_path)

        report_path = self.folder / REPORT_NAME
        report = build_report(self.entries, finished, MANIFEST_NAME, manifest_hash)
        report_path.write_text(report, encoding="utf-8", newline="\n")

        self.record("manifest_written", file=MANIFEST_NAME, sha256=manifest_hash, files=count)
        self.record("report_written", file=REPORT_NAME, sha256=sha256_file(report_path))
        for p in (manifest_path, report_path):
            _make_read_only(p)
        return self.close()

    def close(self) -> str:
        """Write the last entry, hash the whole log to a separate file and make both read-only.

        Returns the SHA-256 of the log, which the examiner should also write down
        in the case notes, outside the computer.
        """
        self.record(
            "session_end",
            status="SUCCESS" if self.failures == 0 else "FAIL",
            entries=self.seq + 1,
            failures=self.failures,
        )
        self.closed = True
        digest = sha256_file(self.path)
        hash_path = self.folder / LOG_HASH_NAME
        hash_path.write_text(f"{digest}  {LOG_NAME}\n", encoding="utf-8", newline="\n")
        for p in (self.path, hash_path, self.hashes_path):
            if p.exists():
                _make_read_only(p)
        return digest


# --- verification (for a third party) ----------------------------------------


@dataclass
class VerifyResult:
    ok_lines: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.problems


def _read_hash_file(path: Path) -> list[tuple[str, str]]:
    pairs = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            digest, name = line.split(maxsplit=1)
            pairs.append((digest.lower(), name.strip()))
    return pairs


def verify_run(folder: str | Path) -> VerifyResult:
    """Check a finished run folder: log, hash chain, manifest, report and every file."""
    folder = Path(folder)
    result = VerifyResult()
    log_path = folder / LOG_NAME

    if not log_path.exists():
        result.problems.append(f"{LOG_NAME} is missing")
        return result

    # 1. The whole log against its stored hash.
    hash_path = folder / LOG_HASH_NAME
    if not hash_path.exists():
        result.problems.append(f"{LOG_HASH_NAME} is missing (run not closed?)")
    else:
        expected = _read_hash_file(hash_path)[0][0]
        actual = sha256_file(log_path)
        if expected == actual:
            result.ok_lines.append(f"Log hash matches: {actual}")
        else:
            result.problems.append(f"Log hash differs: stored {expected}, now {actual}")

    # 2. Every entry and the chain between them.
    chain_problems = []
    prev: str | None = GENESIS
    last_event = None
    entries: list[dict[str, Any]] = []
    lines = log_path.read_text(encoding="utf-8").splitlines()
    for n, line in enumerate(lines, start=1):
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            chain_problems.append(f"Line {n} is not valid JSON")
            prev = last_event = None
            continue
        entries.append(entry)
        if entry.get("seq") != n:
            chain_problems.append(f"Line {n}: seq is {entry.get('seq')}, expected {n}")
        if entry.get("entry_sha256") != _entry_hash(entry):
            chain_problems.append(f"Line {n} ({entry.get('event')}): content was changed")
        if prev is not None and entry.get("prev_entry_sha256") != prev:
            chain_problems.append(f"Line {n}: chain broken (entry removed, added or moved)")
        prev = entry.get("entry_sha256")
        last_event = entry.get("event")
    if last_event != "session_end":
        chain_problems.append("Last entry is not session_end (log incomplete or cut)")
    if chain_problems:
        result.problems += chain_problems
    else:
        result.ok_lines.append(f"Hash chain intact: {len(lines)} entries")

    # 3. The manifest and the report against their hashes in the log.
    written = {e["event"]: e for e in entries if e.get("event") in ("manifest_written", "report_written")}
    for event, name in (("manifest_written", MANIFEST_NAME), ("report_written", REPORT_NAME)):
        if event not in written:
            continue  # runs made before issue #13 have neither
        path = folder / name
        if not path.exists():
            result.problems.append(f"{name} is missing")
        elif sha256_file(path) != written[event].get("sha256"):
            result.problems.append(f"{name} was changed")
        else:
            result.ok_lines.append(f"{name} matches its hash in the log")

    # 4. Every file in data/ against hashes.sha256, and against the manifest if there is one.
    logged = {
        e["file"]: e["sha256"]
        for e in entries
        if e.get("event") == "file_acquired" and "file" in e and "sha256" in e
    }
    _verify_files(folder, logged, "manifest_written" in written, result)
    return result


def _verify_files(folder: Path, logged: dict[str, str], has_manifest: bool, result: VerifyResult) -> None:
    """Compare the hash lists with the log, and every file in data/ with its hash and size."""
    problems: list[str] = []

    def compare(list_name: str, listed: dict[str, str]) -> None:
        for name in sorted(listed.keys() | logged.keys()):
            if name not in listed:
                problems.append(f"{list_name} does not list {name}, which is in the log")
            elif listed[name] != logged.get(name):
                problems.append(f"{list_name} and the log disagree on {name}")

    hashes_path = folder / HASHES_NAME
    if hashes_path.exists():
        listed = {name: digest for digest, name in _read_hash_file(hashes_path)}
        compare(HASHES_NAME, listed)
    elif logged:
        problems.append(f"{HASHES_NAME} is missing")

    sizes: dict[str, int] = {}
    manifest_path = folder / MANIFEST_NAME
    if has_manifest and manifest_path.exists():
        try:
            rows = read_manifest(manifest_path)
        except (ValueError, csv.Error) as exc:
            problems.append(f"{MANIFEST_NAME} cannot be read: {exc}")
        else:
            compare(MANIFEST_NAME, {row["file"]: row["sha256"] for row in rows})
            sizes = {row["file"]: int(row["bytes"]) for row in rows}

    for name, digest in logged.items():
        path = folder / name
        if not path.is_file():
            problems.append(f"File missing: {name}")
        elif sha256_file(path) != digest or path.stat().st_size != sizes.get(name, path.stat().st_size):
            problems.append(f"File changed: {name}")

    on_disk = {p.relative_to(folder).as_posix() for p in (folder / DATA_DIR).rglob("*") if p.is_file()}
    problems += [f"File not in the log: {name}" for name in sorted(on_disk - logged.keys())]

    if not problems and logged:
        result.ok_lines.append(f"All {len(logged)} file hashes match")
        if sizes:
            result.ok_lines.append(f"All {len(sizes)} files match {MANIFEST_NAME} (SHA-256 and size)")
    result.problems += problems
