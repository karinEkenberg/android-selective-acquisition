"""End-to-end run of the CLI against a fake adb: the whole log is written and verifies."""

import json
import subprocess

from android_acquisition import adb as adb_module
from android_acquisition import cli


def fake_run(command, **kwargs):
    args = command[1:]
    if args[:1] == ["-s"]:
        args = args[2:]
    if args == ["version"]:
        out = "Android Debug Bridge version 1.0.41\nVersion 36.0.0\n"
    elif args == ["devices", "-l"]:
        out = "List of devices attached\nR58X409D2EB device model:SM_A155F\n"
    elif args[:2] == ["shell", "getprop"]:
        out = {"ro.product.model": "SM-A155F", "ro.serialno": "R58X409D2EB"}.get(args[2], "x") + "\n"
    else:
        out = ""
    return subprocess.CompletedProcess(command, 0, stdout=out, stderr="")


def test_full_run_writes_verifiable_log(tmp_path, monkeypatch, capsys):
    exe = tmp_path / "adb"
    exe.write_text("")
    monkeypatch.setenv("ADB", str(exe))
    monkeypatch.setattr(adb_module.subprocess, "run", fake_run)

    code = cli.main(
        ["--serial", "R58X409D2EB", "--examiner", "Karin", "--case-id", "T1", "--output", str(tmp_path / "out")]
    )
    assert code == 0
    folder = next((tmp_path / "out").iterdir())
    lines = [json.loads(x) for x in (folder / "audit_log.jsonl").read_text(encoding="utf-8").splitlines()]
    events = [e["event"] for e in lines]
    assert events[0] == "session_start" and events[-1] == "session_end"
    assert "device_identified" in events and "file_acquired" in events
    assert events.count("adb_command") >= 8  # version, devices, every getprop
    device = next(e for e in lines if e["event"] == "device_identified")["device"]
    assert device["imei"] is None and "root" in device["imei_source"]

    assert cli.main(["--verify", str(folder)]) == 0
    assert "RESULT: OK" in capsys.readouterr().out


def test_examiner_is_required(capsys):
    assert cli.main([]) == 2
    assert "--examiner" in capsys.readouterr().err


def test_imei_entered_by_hand(tmp_path, monkeypatch):
    exe = tmp_path / "adb"
    exe.write_text("")
    monkeypatch.setenv("ADB", str(exe))
    monkeypatch.setattr(adb_module.subprocess, "run", fake_run)
    cli.main(["--examiner", "K", "--imei", "350000000000001", "--output", str(tmp_path / "o")])
    folder = next((tmp_path / "o").iterdir())
    device = json.loads((folder / "data" / "device_info.json").read_text(encoding="utf-8"))
    assert device["imei"] == "350000000000001" and "examiner" in device["imei_source"]
