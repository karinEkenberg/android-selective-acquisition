"""Acquire the chosen artifacts and hash every file as soon as it is written.

- Content providers (SMS, call log, MediaStore index): ``adb exec-out content query``,
  saved byte for byte as text. Read-only.
- Files on shared storage (images): the device computes SHA-256 first
  (``sha256sum`` on the phone), then the file is copied with ``adb pull -a``
  (keeps the modification time) and hashed again on the computer. The two
  hashes must match: this proves the copy is identical to the source.

Everything goes through the audit log (audit_log.py), so each command, file and
hash is recorded.
"""

from __future__ import annotations

import re
import shlex
from dataclasses import dataclass, field
from pathlib import Path

from android_acquisition.adb import Adb, AdbError
from android_acquisition.artifacts import ARTIFACTS, Artifact
from android_acquisition.audit_log import AuditLog

# "content query" prints errors on stdout with exit code 0, so look at the text too.
CONTENT_ERROR = re.compile(rb"^(Error|.*Exception)", re.MULTILINE)
ROW_START = re.compile(rb"^Row: (\d+) ", re.MULTILINE)
WINDOWS_BAD_CHARS = re.compile(r'[<>:"\\|?*]')


@dataclass
class ArtifactResult:
    name: str
    files: int = 0
    bytes: int = 0
    problems: list[str] = field(default_factory=list)


def uri_file_name(uri: str) -> str:
    """content://call_log/calls -> call_log_calls.txt"""
    return re.sub(r"[^A-Za-z0-9]+", "_", uri.removeprefix("content://")).strip("_") + ".txt"


def count_rows(output: bytes) -> int:
    """Number of records in "content query" output, where each starts with "Row: <n> ".

    Rows are numbered from 0. Only the next expected number counts, so a message
    that happens to contain a line like "Row: 3 " is normally not counted.
    """
    count = 0
    for match in ROW_START.finditer(output):
        if int(match.group(1)) == count:
            count += 1
    return count


def local_path(base: Path, remote: str) -> Path:
    """Mirror the device path under base, with characters Windows does not allow replaced."""
    parts = [WINDOWS_BAD_CHARS.sub("_", p) for p in remote.strip("/").split("/") if p]
    return base.joinpath(*parts)


def acquire_content(adb: Adb, log: AuditLog, artifact: Artifact, uri: str, result: ArtifactResult) -> None:
    path = log.data_dir / artifact.name / uri_file_name(uri)
    code = adb.run_to_file(path, "exec-out", "content", "query", "--uri", uri)
    entry = log.add_file(path, source=uri, artifact=artifact.name, records=count_rows(path.read_bytes()))
    result.files += 1
    result.bytes += entry["bytes"]
    head = path.read_bytes()[:2000]
    if code != 0 or CONTENT_ERROR.search(head):
        message = f"{uri}: the device returned an error (see {entry['file']})"
        result.problems.append(message)
        log.error(message, artifact=artifact.name)


def list_files(adb: Adb, artifact: Artifact) -> list[str]:
    """Files under the artifact's folders on the device, filtered by extension."""
    folders = " ".join(shlex.quote(f) for f in artifact.folders)
    output = adb.run("shell", f"find {folders} -type f 2>/dev/null", check=False)
    files = [line.strip() for line in output.splitlines() if line.strip()]
    return sorted(f for f in files if f.lower().endswith(artifact.extensions))


def acquire_file(adb: Adb, log: AuditLog, artifact: Artifact, remote: str, result: ArtifactResult) -> None:
    # 1. Hash on the device, before the copy.
    out = adb.run("shell", f"sha256sum {shlex.quote(remote)}", check=False).split()
    device_hash = out[0].lower() if out and len(out[0]) == 64 else None

    # 2. Copy, keeping the modification time (-a).
    local = local_path(log.data_dir / artifact.name, remote)
    local.parent.mkdir(parents=True, exist_ok=True)
    try:
        adb.run("pull", "-a", remote, str(local))
    except AdbError as exc:
        result.problems.append(f"{remote}: copy failed")
        log.error(f"Copy failed: {exc}", artifact=artifact.name, source=remote)
        return

    # 3. Hash on the computer and compare.
    entry = log.add_file(local, source=remote, artifact=artifact.name, device_sha256=device_hash)
    result.files += 1
    result.bytes += entry["bytes"]
    if device_hash is None:
        result.problems.append(f"{remote}: could not hash on the device")
        log.error("Could not hash the file on the device (sha256sum)", source=remote)
    elif device_hash != entry["sha256"]:
        result.problems.append(f"{remote}: hash differs from the device")
        log.error("SHA-256 on the computer differs from SHA-256 on the device", source=remote)


def acquire(adb: Adb, log: AuditLog, name: str) -> ArtifactResult:
    artifact = ARTIFACTS[name]
    result = ArtifactResult(name)
    log.record("artifact_start", artifact=name, label=artifact.label)

    for uri in artifact.uris:
        acquire_content(adb, log, artifact, uri, result)

    if artifact.folders:
        remote_files = list_files(adb, artifact)
        log.record("files_found", artifact=name, folders=list(artifact.folders), count=len(remote_files))
        for remote in remote_files:
            acquire_file(adb, log, artifact, remote, result)

    log.record(
        "artifact_end",
        status="SUCCESS" if not result.problems else "FAIL",
        artifact=name,
        files=result.files,
        bytes=result.bytes,
        problems=result.problems,
    )
    return result
