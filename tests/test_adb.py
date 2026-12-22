"""Tests for adb.py without a real device: subprocess.run is replaced by a fake."""

import subprocess

import pytest

from android_acquisition import adb as adb_module
from android_acquisition.adb import Adb, AdbError, parse_devices

PROPS = {
    "ro.product.manufacturer": "samsung",
    "ro.product.model": "SM-A155F",
    "ro.build.version.release": "16",
    "ro.build.version.sdk": "36",
    "ro.build.version.security_patch": "2026-11-01",
    "ro.build.fingerprint": "samsung/a15/a15:16/TEST/1:user/release-keys",
}


def make_fake_run(devices_output):
    def fake_run(command, **kwargs):
        args = command[1:]
        if args[:1] == ["-s"]:
            args = args[2:]
        if args == ["devices", "-l"]:
            out = devices_output
        elif args[:2] == ["shell", "getprop"]:
            out = PROPS.get(args[2], "") + "\n"
        else:
            out = ""
        return subprocess.CompletedProcess(command, 0, stdout=out, stderr="")

    return fake_run


@pytest.fixture
def fake_adb(tmp_path, monkeypatch):
    exe = tmp_path / "adb"
    exe.write_text("")
    monkeypatch.setenv("ADB", str(exe))

    def factory(devices_output):
        monkeypatch.setattr(adb_module.subprocess, "run", make_fake_run(devices_output))
        return Adb()

    return factory


def test_parse_devices():
    out = (
        "List of devices attached\n"
        "R58X409D2EB            device usb:1-1 product:a15nsxx model:SM_A155F transport_id:1\n"
        "emulator-5554          unauthorized\n"
    )
    devices = parse_devices(out)
    assert [(d.serial, d.state) for d in devices] == [
        ("R58X409D2EB", "device"),
        ("emulator-5554", "unauthorized"),
    ]
    assert devices[0].details["model"] == "SM_A155F"


def test_missing_adb(monkeypatch, tmp_path):
    monkeypatch.setenv("ADB", str(tmp_path / "nope"))
    with pytest.raises(AdbError, match="not found"):
        Adb()


def test_no_device(fake_adb):
    with pytest.raises(AdbError, match="No device found"):
        fake_adb("List of devices attached\n\n").connect()


def test_unauthorized(fake_adb):
    with pytest.raises(AdbError, match="not authorized"):
        fake_adb("List of devices attached\nR58X409D2EB unauthorized\n").connect()


def test_several_devices_need_serial(fake_adb):
    out = "List of devices attached\nAAA device\nBBB device\n"
    with pytest.raises(AdbError, match="--serial"):
        fake_adb(out).connect()
    assert fake_adb(out).connect("BBB").serial == "BBB"


def test_device_info(fake_adb):
    adb = fake_adb("List of devices attached\nR58X409D2EB device\n")
    adb.connect()
    info = adb.device_info()
    assert info.serial == "R58X409D2EB"
    assert info.manufacturer == "samsung"
    assert info.model == "SM-A155F"
    assert info.android_version == "16"
    # Every getprop call targets the chosen device with -s.
    getprops = [r.command for r in adb.history if "getprop" in r.command]
    assert all(c[1:3] == ["-s", "R58X409D2EB"] for c in getprops)


def test_no_serial_number_gives_clear_message(fake_adb):
    out = (
        "List of devices attached\n"
        "(no serial number)     device product:a15nseea model:SM_A155F device:a15 transport_id:1\n"
        "emulator-5554          offline transport_id:14\n"
    )
    devices = parse_devices(out)
    assert devices[0].serial == "(no serial number)" and devices[0].state == "device"
    with pytest.raises(AdbError, match="did not report its serial number"):
        fake_adb(out).connect("R58X409D2EB")
