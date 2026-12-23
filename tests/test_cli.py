"""End-to-end runs of the CLI against a fake adb: selection, acquisition, log and verify."""

import hashlib
import json
import subprocess
from pathlib import Path

import pytest

from android_acquisition import adb as adb_module
from android_acquisition import artifacts, cli
from android_acquisition.acquire import count_rows
from android_acquisition.manifest import read_manifest

IMAGE = b"\xff\xd8\xff fake jpeg"
CONTENT = {
    "content://sms": b"Row: 0 _id=1, address=+46700000001, body=Hej\n",
    "content://mms": b"No result found.\n",
    "content://call_log/calls": b"Row: 0 _id=1, number=+46700000002, duration=42\n",
    "content://media/external/images/media": b"Row: 0 _id=7, _data=/storage/emulated/0/DCIM/Camera/a.jpg\n",
}


def make_fake_run(image_hash=None, devices="R58X409D2EB device model:SM_A155F\n", pull_fails=False):
    """Fake subprocess.run for adb. image_hash overrides what the 'device' reports."""

    def fake_run(command, **kwargs):
        args = command[1:]
        if args[:1] == ["-s"]:
            args = args[2:]
        out = ""
        if args == ["version"]:
            out = "Android Debug Bridge version 1.0.41\nVersion 36.0.0\n"
        elif args == ["devices", "-l"]:
            out = "List of devices attached\n" + devices
        elif args[:2] == ["shell", "getprop"]:
            out = {"ro.product.model": "SM-A155F"}.get(args[2], "x") + "\n"
        elif args[:1] == ["exec-out"]:
            kwargs["stdout"].write(CONTENT[args[-1]])
            return subprocess.CompletedProcess(command, 0, stdout=None, stderr=b"")
        elif args[:1] == ["shell"] and args[1].startswith("find"):
            out = "/sdcard/DCIM/Camera/a.jpg\n/sdcard/DCIM/Camera/notes.txt\n"
        elif args[:1] == ["shell"] and args[1].startswith("sha256sum"):
            out = f"{image_hash or hashlib.sha256(IMAGE).hexdigest()}  /sdcard/DCIM/Camera/a.jpg\n"
        elif args[:2] == ["pull", "-a"] and pull_fails:
            Path(args[3]).write_bytes(IMAGE[:4])  # the cable came loose halfway
            return subprocess.CompletedProcess(command, 1, stdout="", stderr="device <offline>")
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


def test_manifest_lists_every_file_outside_data(fake):
    _, folder = run(fake(), "--all")
    rows = {row["file"]: row for row in read_manifest(folder / "manifest.csv")}
    on_disk = {p.relative_to(folder).as_posix() for p in (folder / "data").rglob("*") if p.is_file()}
    assert set(rows) == on_disk
    for name, row in rows.items():
        content = (folder / name).read_bytes()
        assert row["sha256"] == hashlib.sha256(content).hexdigest()
        assert int(row["bytes"]) == len(content)
        assert row["acquired_utc"].endswith("+00:00") and row["state"] == "complete"
    image = rows["data/images/sdcard/DCIM/Camera/a.jpg"]
    assert image["device_sha256"] == image["sha256"] and image["source"] == "/sdcard/DCIM/Camera/a.jpg"


def test_report_summarises_the_run(fake):
    _, folder = run(fake(), "--sms", "--case-id", "<T1>")
    html = (folder / "report.html").read_text(encoding="utf-8")
    start = log_lines(folder)[0]["timestamp_utc"]
    for text in ("SM-A155F", "R58X409D2EB", "Karin", start, "Finished (UTC)", "Completed without errors"):
        assert text in html
    assert "sms.txt: 1 records; mms.txt: 0 records" in html
    assert "&lt;T1&gt;" in html and "<T1>" not in html  # input is escaped
    assert "<td>calls</td><td>Not chosen for this run</td>" in html
    assert "Chrome history is app-private" in html
    assert "Hej" not in html and "+46700000001" not in html  # no message content


def test_count_rows_ignores_row_text_inside_a_message():
    output = b"Row: 0 _id=1, body=Hej\nRow: 9 inside the message\nRow: 1 _id=2, body=Hej\n"
    assert count_rows(output) == 2
    assert count_rows(b"No result found.\n") == 0


def test_failed_copy_is_in_manifest_and_report(fake, capsys):
    _, folder = run(fake(pull_fails=True), "--images")
    row = next(r for r in read_manifest(folder / "manifest.csv") if r["file"].endswith("a.jpg"))
    assert row["state"] == "incomplete" and row["bytes"] == "4"
    html = (folder / "report.html").read_text(encoding="utf-8")
    assert "Finished with errors" in html and "Copy failed" in html
    assert "device &lt;offline&gt;" in html
    assert cli.main(["--verify", str(folder)]) == 0  # the record itself is intact


def test_report_when_no_device_is_found(fake):
    code, folder = run(fake(devices=""), "--sms")
    assert code == 1
    html = (folder / "report.html").read_text(encoding="utf-8")
    assert "No device was identified" in html and "No device found" in html
    assert "Not completed" in html
    assert read_manifest(folder / "manifest.csv") == []
    assert cli.main(["--verify", str(folder)]) == 0


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("manifest.csv", "manifest.csv was changed"),
        ("report.html", "report.html was changed"),
        ("data/sms/sms.txt", "File changed: data/sms/sms.txt"),
    ],
)
def test_verify_detects_changes(fake, capsys, name, expected):
    _, folder = run(fake(), "--sms")
    (folder / name).chmod(0o600)
    with open(folder / name, "ab") as f:
        f.write(b"x")
    assert cli.main(["--verify", str(folder)]) == 1
    assert expected in capsys.readouterr().out


@pytest.mark.parametrize("name", ["manifest.csv", "report.html", "hashes.sha256", "data/sms/sms.txt"])
def test_verify_detects_missing_files(fake, name):
    _, folder = run(fake(), "--sms")
    (folder / name).chmod(0o600)
    (folder / name).unlink()
    assert cli.main(["--verify", str(folder)]) == 1


def test_verify_detects_added_file(fake, capsys):
    _, folder = run(fake(), "--sms")
    (folder / "data" / "sms" / "planted.txt").write_text("x")
    assert cli.main(["--verify", str(folder)]) == 1
    assert "File not in the log: data/sms/planted.txt" in capsys.readouterr().out
