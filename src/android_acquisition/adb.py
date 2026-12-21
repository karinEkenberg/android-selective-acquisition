"""Thin wrapper around the adb command-line tool.

Every command that is run is recorded in ``Adb.history`` so that the audit log
(see audit_log.py, issue #11) can show exactly what was done to the device.

Only read-only commands are used here: ``adb devices`` and ``getprop``.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_TIMEOUT = 30  # seconds

# Device properties read with "adb shell getprop <name>".
DEVICE_PROPERTIES = {
    "manufacturer": "ro.product.manufacturer",
    "model": "ro.product.model",
    "android_version": "ro.build.version.release",
    "sdk_level": "ro.build.version.sdk",
    "security_patch": "ro.build.version.security_patch",
    "build_fingerprint": "ro.build.fingerprint",
}


class AdbError(Exception):
    """A problem with adb or the device, with a message meant for the examiner."""


@dataclass
class CommandRecord:
    """One adb command that was run, kept for the audit log."""

    timestamp_utc: str
    command: list[str]
    returncode: int


@dataclass
class DeviceInfo:
    """Basic identity of the device an acquisition comes from."""

    serial: str
    manufacturer: str
    model: str
    android_version: str
    sdk_level: str
    security_patch: str
    build_fingerprint: str
    collected_at_utc: str

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


@dataclass
class Device:
    """One line from "adb devices -l"."""

    serial: str
    state: str  # "device", "unauthorized", "offline", ...
    details: dict[str, str] = field(default_factory=dict)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def find_adb(adb_path: str | None = None) -> str:
    """Return the path to adb, or raise AdbError if it cannot be found.

    Order: the given path, the ADB environment variable, then PATH.
    """
    candidate = adb_path or os.environ.get("ADB")
    if candidate:
        path = Path(candidate)
        if path.is_dir():
            path = path / ("adb.exe" if os.name == "nt" else "adb")
        if path.is_file():
            return str(path)
        raise AdbError(f"adb was not found at: {candidate}")

    found = shutil.which("adb")
    if found:
        return found
    raise AdbError(
        "adb was not found. Install Android platform-tools and either add the folder "
        "to PATH, set the ADB environment variable, or use --adb <path to adb>."
    )


def parse_devices(output: str) -> list[Device]:
    """Parse the output of "adb devices -l"."""
    devices = []
    for line in output.splitlines():
        line = line.strip()
        if not line or line.startswith("List of devices") or line.startswith("*"):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        details = dict(p.split(":", 1) for p in parts[2:] if ":" in p)
        devices.append(Device(serial=parts[0], state=parts[1], details=details))
    return devices


class Adb:
    """Runs adb commands against one device and remembers every command."""

    def __init__(self, adb_path: str | None = None, timeout: int = DEFAULT_TIMEOUT):
        self.adb = find_adb(adb_path)
        self.timeout = timeout
        self.serial: str | None = None
        self.history: list[CommandRecord] = []

    def run(self, *args: str, check: bool = True) -> str:
        """Run adb with the given arguments and return stdout as text."""
        command = [self.adb]
        if self.serial:
            command += ["-s", self.serial]
        command += list(args)

        started = utc_now()
        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=self.timeout,
            )
        except subprocess.TimeoutExpired as exc:
            self.history.append(CommandRecord(started, command, -1))
            raise AdbError(f"adb did not answer within {self.timeout} s: {' '.join(args)}") from exc
        except OSError as exc:
            raise AdbError(f"Could not start adb ({self.adb}): {exc}") from exc

        self.history.append(CommandRecord(started, command, result.returncode))
        if check and result.returncode != 0:
            message = (result.stderr or result.stdout).strip()
            raise AdbError(f"adb {' '.join(args)} failed: {message}")
        return result.stdout

    def list_devices(self) -> list[Device]:
        # Run without -s so all connected devices are listed.
        serial, self.serial = self.serial, None
        try:
            return parse_devices(self.run("devices", "-l"))
        finally:
            self.serial = serial

    def connect(self, serial: str | None = None) -> Device:
        """Pick the target device and check that it is ready to use.

        Raises AdbError with a clear message if no device is connected, the
        device has not authorized this computer, or several devices are
        connected and no serial was given.
        """
        devices = self.list_devices()
        if not devices:
            raise AdbError(
                "No device found. Check the USB cable, that USB debugging is on, "
                "and that the phone is unlocked."
            )

        if serial:
            matches = [d for d in devices if d.serial == serial]
            if not matches:
                listed = ", ".join(d.serial for d in devices)
                raise AdbError(f"Device {serial} is not connected. Connected: {listed}")
            device = matches[0]
        elif len(devices) > 1:
            listed = ", ".join(d.serial for d in devices)
            raise AdbError(f"Several devices are connected ({listed}). Choose one with --serial.")
        else:
            device = devices[0]

        if device.state == "unauthorized":
            raise AdbError(
                f"Device {device.serial} has not authorized this computer. Unlock the phone "
                "and accept the 'Allow USB debugging?' prompt, then try again."
            )
        if device.state != "device":
            raise AdbError(
                f"Device {device.serial} is '{device.state}', not ready. "
                "Reconnect the cable or run 'adb kill-server' and try again."
            )

        self.serial = device.serial
        return device

    def getprop(self, name: str) -> str:
        return self.run("shell", "getprop", name).strip()

    def device_info(self) -> DeviceInfo:
        """Read basic device identity with getprop (read-only)."""
        if not self.serial:
            raise AdbError("No device selected. Call connect() first.")
        values = {key: self.getprop(prop) for key, prop in DEVICE_PROPERTIES.items()}
        return DeviceInfo(serial=self.serial, collected_at_utc=utc_now(), **values)
