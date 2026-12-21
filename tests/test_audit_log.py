"""Tests for the audit log: fields, hashing, separate hash files and tamper detection."""

import hashlib
import json
import stat

import pytest

from android_acquisition.adb import CommandRecord
from android_acquisition.audit_log import AuditLog, verify_run


def make_run(tmp_path):
    log = AuditLog(tmp_path / "run", examiner="Karin Ekenberg", case_id="TEST-1")
    log.start(["android-acquisition", "--examiner", "Karin Ekenberg"])
    log.command(
        CommandRecord(
            "2026-12-21T13:00:00.000+00:00",
            "2026-12-21T13:00:00.120+00:00",
            ["adb", "-s", "R58X409D2EB", "shell", "getprop", "ro.product.model"],
            0,
            9,
        )
    )
    log.command(
        CommandRecord("t1", "t2", ["adb", "shell", "content", "query"], 1, 0, "Permission denied")
    )
    f = log.data_dir / "sms.json"
    f.write_text('{"body": "Hej åäö"}', encoding="utf-8")
    log.add_file(f, source="content://sms")
    digest = log.close()
    return log, digest


def entries(log):
    return [json.loads(line) for line in log.path.read_text(encoding="utf-8").splitlines()]


def unlock(path):
    path.chmod(stat.S_IREAD | stat.S_IWRITE)


def test_every_entry_has_required_fields(tmp_path):
    log, _ = make_run(tmp_path)
    for e in entries(log):
        assert e["timestamp_utc"].endswith("+00:00")
        assert e["examiner"] == "Karin Ekenberg"
        assert e["case_id"] == "TEST-1"
        assert e["status"] in ("SUCCESS", "FAIL")
        assert len(e["entry_sha256"]) == 64


def test_command_entry(tmp_path):
    log, _ = make_run(tmp_path)
    ok, failed = [e for e in entries(log) if e["event"] == "adb_command"]
    assert ok["command"][-1] == "ro.product.model"
    assert ok["exit_code"] == 0 and ok["bytes_returned"] == 9
    assert ok["started_utc"] and ok["finished_utc"]
    assert failed["status"] == "FAIL" and failed["error"] == "Permission denied"


def test_file_hash_in_log_and_separate_file(tmp_path):
    log, _ = make_run(tmp_path)
    expected = hashlib.sha256('{"body": "Hej åäö"}'.encode("utf-8")).hexdigest()
    entry = next(e for e in entries(log) if e["event"] == "file_acquired")
    assert entry["sha256"] == expected and entry["source"] == "content://sms"
    assert log.hashes_path.read_text(encoding="utf-8") == f"{expected}  data/sms.json\n"


def test_log_hash_file_and_read_only(tmp_path):
    log, digest = make_run(tmp_path)
    assert digest == hashlib.sha256(log.path.read_bytes()).hexdigest()
    assert (log.folder / "audit_log.jsonl.sha256").read_text() == f"{digest}  audit_log.jsonl\n"
    assert not log.path.stat().st_mode & stat.S_IWUSR  # read-only
    last = entries(log)[-1]
    assert last["event"] == "session_end" and last["failures"] == 1


def test_verify_untouched_run(tmp_path):
    log, _ = make_run(tmp_path)
    result = verify_run(log.folder)
    assert result.ok, result.problems


def test_verify_detects_changed_entry(tmp_path):
    log, _ = make_run(tmp_path)
    unlock(log.path)
    text = log.path.read_text(encoding="utf-8").replace("Karin Ekenberg", "Someone Else", 1)
    log.path.write_text(text, encoding="utf-8", newline="\n")
    problems = " ".join(verify_run(log.folder).problems)
    assert "Log hash differs" in problems and "content was changed" in problems


def test_verify_detects_removed_entry(tmp_path):
    log, _ = make_run(tmp_path)
    unlock(log.path)
    lines = log.path.read_text(encoding="utf-8").splitlines(keepends=True)
    log.path.write_text("".join(lines[:2] + lines[3:]), encoding="utf-8", newline="\n")
    assert "chain broken" in " ".join(verify_run(log.folder).problems)


def test_verify_detects_changed_file(tmp_path):
    log, _ = make_run(tmp_path)
    unlock(log.data_dir / "sms.json")
    (log.data_dir / "sms.json").write_text("changed", encoding="utf-8")
    assert "File changed: data/sms.json" in verify_run(log.folder).problems


def test_examiner_required(tmp_path):
    with pytest.raises(ValueError):
        AuditLog(tmp_path / "run", examiner=" ")


def test_never_overwrites_a_log(tmp_path):
    log, _ = make_run(tmp_path)
    with pytest.raises(FileExistsError):
        AuditLog(log.folder, examiner="Karin")
