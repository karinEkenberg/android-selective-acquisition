"""Thin wrapper around the adb command-line tool.

Every command that is run is recorded in ``Adb.history`` and, if set, passed to
``Adb.on_command`` straight away, so the audit log (audit_log.py, issue #11)
shows exactly what was done to the device.

Only read-only commands are used here: ``adb version``, ``adb devices`` and ``getprop``.

IMEI: on Android 10 and later the IMEI is protected by the privileged
permission READ_PRIVILEGED_PHONE_STATE, which the adb shell user does not have.
Without root it cannot be read over adb, so the examiner enters it by hand
(dial *#06#) and the log marks it as entered by the examiner.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

DEFAULT_TIMEOUT = 30  # seconds
NO_SERIAL = "(no serial number)"

# Device properties read with "adb shell getprop <name>".
DEVICE_PROPERTIES = {
    "manufacturer": "ro.product.manufacturer",
    "hardware_serial": "ro.serialno",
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

    started_utc: str
    finished_utc: str
    command: list[str]
    returncode: int | None  # None if adb could not be started at all
    stdout_bytes: int = 0
    error: str | None = None


@dataclass
class DeviceInfo:
    """Basic identity of the device an acquisition comes from."""

    serial: str
    manufacturer: str
    hardware_serial: str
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
    """Current time in UTC, ISO 8601 with milliseconds, e.g. 2026-12-21T13:40:01.123+00:00."""
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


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
            return str(path.resolve())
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
        if line.startswith(NO_SERIAL):
            # USB hiccup: the device answered without its serial number.
            line = "?" + line[len(NO_SERIAL):]
        parts = line.split()
        if parts and parts[0] == "?":
            parts[0] = NO_SERIAL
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
        self.on_command: Callable[[CommandRecord], object] | None = None

    def _remember(self, record: CommandRecord) -> None:
        self.history.append(record)
        if self.on_command:
            self.on_command(record)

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
            message = f"adb did not answer within {self.timeout} s: {' '.join(args)}"
            self._remember(CommandRecord(started, utc_now(), command, -1, 0, message))
            raise AdbError(message) from exc
        except OSError as exc:
            message = f"Could not start adb ({self.adb}): {exc}"
            self._remember(CommandRecord(started, utc_now(), command, None, 0, message))
            raise AdbError(message) from exc

        error = None
        if result.returncode != 0:
            error = (result.stderr or result.stdout).strip() or f"exit code {result.returncode}"
        self._remember(
            CommandRecord(
                started_utc=started,
                finished_utc=utc_now(),
                command=command,
                returncode=result.returncode,
                stdout_bytes=len(result.stdout.encode("utf-8")),
                error=error,
            )
        )
        if check and error:
            raise AdbError(f"adb {' '.join(args)} failed: {error}")
        return result.stdout

    def run_to_file(self, path: str | Path, *args: str) -> int:
        """Run adb and write its stdout byte for byte to a file. Returns the exit code.

        Used with "exec-out", which passes data through unchanged (no line-ending
        conversion), so the file holds exactly what the device returned.
        """
        command = [self.adb]
        if self.serial:
            command += ["-s", self.serial]
        command += list(args)
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)

        started = utc_now()
        try:
            with open(path, "wb") as out:
                result = subprocess.run(command, stdout=out, stderr=subprocess.PIPE, timeout=self.timeout)
        except subprocess.TimeoutExpired as exc:
            message = f"adb did not answer within {self.timeout} s: {' '.join(args)}"
            self._remember(CommandRecord(started, utc_now(), command, -1, 0, message))
            raise AdbError(message) from exc
        except OSError as exc:
            message = f"Could not start adb ({self.adb}): {exc}"
            self._remember(CommandRecord(started, utc_now(), command, None, 0, message))
            raise AdbError(message) from exc

        stderr = result.stderr.decode("utf-8", errors="replace").strip()
        error = (stderr or f"exit code {result.returncode}") if result.returncode != 0 else None
        self._remember(
            CommandRecord(started, utc_now(), command, result.returncode, path.stat().st_size, error)
        )
        return result.returncode

    def version(self) -> str:
        """First line of "adb version", e.g. "Android Debug Bridge version 1.0.41"."""
        serial, self.serial = self.serial, None
        try:
            lines = self.run("version").strip().splitlines()
            return " / ".join(line.strip() for line in lines[:2])
        finally:
            self.serial = serial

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
            if not matches and any(d.serial == NO_SERIAL for d in devices):
                raise AdbError(
                    "A device is connected but did not report its serial number (USB problem). "
                    "Unplug and reconnect the cable, try another USB port, or run 'adb kill-server'."
                )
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
