"""End-to-end runs of the CLI against a fake adb: selection, acquisition, log and verify."""

import hashlib
import json
import subprocess
from pathlib import Path

import pytest

from android_acquisition import adb as adb_module
from android_acquisition import artifacts, cli

IMAGE = b"\xff\xd8\xff fake jpeg"
CONTENT = {
    "content://sms": b"Row: 0 _id=1, address=+46700000001, body=Hej\n",
    "content://mms": b"No result found.\n",
    "content://call_log/calls": b"Row: 0 _id=1, number=+46700000002, duration=42\n",
    "content://media/external/images/media": b"Row: 0 _id=7, _data=/storage/emulated/0/DCIM/Camera/a.jpg\n",
}


def make_fake_run(image_hash=None):
    """Fake subprocess.run for adb. image_hash overrides what the 'device' reports."""

    def fake_run(command, **kwargs):
        args = command[1:]
        if args[:1] == ["-s"]:
            args = args[2:]
        out = ""
        if args == ["version"]:
            out = "Android Debug Bridge version 1.0.41\nVersion 36.0.0\n"
        elif args == ["devices", "-l"]:
            out = "List of devices attached\nR58X409D2EB device model:SM_A155F\n"
        elif args[:2] == ["shell", "getprop"]:
            out = {"ro.product.model": "SM-A155F"}.get(args[2], "x") + "\n"
        elif args[:1] == ["exec-out"]:
            kwargs["stdout"].write(CONTENT[args[-1]])
            return subprocess.CompletedProcess(command, 0, stdout=None, stderr=b"")
        elif args[:1] == ["shell"] and args[1].startswith("find"):
            out = "/sdcard/DCIM/Camera/a.jpg\n/sdcard/DCIM/Camera/notes.txt\n"
        elif args[:1] == ["shell"] and args[1].startswith("sha256sum"):
            out = f"{image_hash or hashlib.sha256(IMAGE).hexdigest()}  /sdcard/DCIM/Camera/a.jpg\n"
        elif args[:2] == ["pull", "-a"]:
            Path(args[3]).write_bytes(IMAGE)
        return subprocess.CompletedProcess(command, 0, stdout=out, stderr="")

    return fake_run


@pytest.fixture
def fake(tmp_path, monkeypatch):
    exe = tmp_path / "adb"
    exe.write_text("")
    monkeypatch.setenv("ADB", str(exe))

    def setup(**kw):
        monkeypatch.setattr(adb_module.subprocess, "run", make_fake_run(**kw))
        return tmp_path / "out"

    return setup


def run(out, *extra):
    code = cli.main(["--serial", "R58X409D2EB", "--examiner", "Karin", "--output", str(out), *extra])
    return code, next(out.iterdir())


def log_lines(folder):
    return [json.loads(x) for x in (folder / "audit_log.jsonl").read_text(encoding="utf-8").splitlines()]


def test_full_run_writes_verifiable_log(fake, capsys):
    code, folder = run(fake(), "--all", "--case-id", "T1")
    assert code == 0
    lines = log_lines(folder)
    events = [e["event"] for e in lines]
    assert events[0] == "session_start" and events[-1] == "session_end"
    selected = next(e for e in lines if e["event"] == "artifacts_selected")
    assert selected["artifacts"] == ["sms", "calls", "images"] and selected["selected_by"] == "flags"
    device = next(e for e in lines if e["event"] == "device_identified")["device"]
    assert device["imei"] is None and "root" in device["imei_source"]

    files = {e["file"] for e in lines if e["event"] == "file_acquired"}
    assert "data/sms/sms.txt" in files and "data/calls/call_log_calls.txt" in files
    assert "data/images/sdcard/DCIM/Camera/a.jpg" in files
    assert "data/images/sdcard/DCIM/Camera/notes.txt" not in files  # not an image
    assert (folder / "data/sms/sms.txt").read_bytes() == CONTENT["content://sms"]
    image = next(e for e in lines if e.get("file", "").endswith("a.jpg"))
    assert image["device_sha256"] == image["sha256"]
    assert lines[-1]["status"] == "SUCCESS"

    assert cli.main(["--verify", str(folder)]) == 0
    assert "RESULT: OK" in capsys.readouterr().out


def test_only_chosen_artifacts(fake):
    code, folder = run(fake(), "--sms")
    assert code == 0
    artifacts_done = {e["artifact"] for e in log_lines(folder) if e["event"] == "artifact_end"}
    assert artifacts_done == {"sms"}
    assert not (folder / "data" / "images").exists()


def test_hash_mismatch_is_logged(fake):
    code, folder = run(fake(image_hash="0" * 64), "--images")
    lines = log_lines(folder)
    assert any("differs" in e.get("message", "") for e in lines if e["event"] == "error")
    assert lines[-1]["status"] == "FAIL"


def test_root_only_choice_is_refused(capsys):
    assert cli.main(["--examiner", "K", "--artifacts", "chrome"]) == 2
    assert "needs root" in capsys.readouterr().err


def test_unknown_choice_is_refused(capsys):
    assert cli.main(["--examiner", "K", "--artifacts", "smss"]) == 2
    assert "Unknown artifact 'smss'" in capsys.readouterr().err


def test_examiner_is_required(capsys):
    assert cli.main(["--sms"]) == 2
    assert "--examiner" in capsys.readouterr().err


def test_imei_entered_by_hand(fake):
    _, folder = run(fake(), "--calls", "--imei", "350000000000001")
    device = json.loads((folder / "data" / "device_info.json").read_text(encoding="utf-8"))
    assert device["imei"] == "350000000000001" and "examiner" in device["imei_source"]


def test_menu_retries_until_valid():
    answers = iter(["9", "chrome", "1,3"])
    printed = []
    assert artifacts.ask(lambda _: next(answers), printed.append) == ["sms", "images"]
    assert any("no number 9" in p for p in printed)
    assert any("needs root" in p for p in printed)


def test_menu_quit():
    assert artifacts.ask(lambda _: "q", lambda _: None) is None


def test_validate_order_and_duplicates():
    assert artifacts.validate(["images", "SMS", "sms"]) == ["sms", "images"]
    assert artifacts.validate(["all"]) == ["sms", "calls", "images"]
