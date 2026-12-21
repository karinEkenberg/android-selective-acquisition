"""Command-line interface: parses arguments and runs an acquisition."""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from android_acquisition import __version__
from android_acquisition.adb import Adb, AdbError, DeviceInfo


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="android-acquisition",
        description="Selectively acquire Android artifacts via ADB with SHA-256 hashing and audit logging.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--adb", help="Path to adb or the platform-tools folder (if adb is not on PATH)")
    parser.add_argument("--serial", help="ADB serial of the target device (if more than one is connected)")
    parser.add_argument("--examiner", help="Name of the person running the acquisition (written to the log)")
    parser.add_argument("--case-id", help="Case or investigation identifier (written to the log)")
    parser.add_argument(
        "--artifacts",
        nargs="+",
        default=[],
        help="Artifacts to acquire, e.g. sms calls images browser (see artifacts.py)",
    )
    parser.add_argument("--output", default="extractions", help="Output folder (never committed to git)")
    return parser


def print_device_info(info: DeviceInfo) -> None:
    print("Connected device:")
    for key, value in info.to_dict().items():
        print(f"  {key:<18} {value}")


def save_device_info(info: DeviceInfo, adb: Adb, output: str | Path) -> Path:
    """Write device info and the adb commands used to a JSON file for the log."""
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    folder = Path(output) / f"{info.serial}_{run_id}"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "device_info.json"
    data = {
        "device": info.to_dict(),
        "adb_commands": [
            {"timestamp_utc": c.timestamp_utc, "command": c.command, "returncode": c.returncode}
            for c in adb.history
        ],
    }
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        adb = Adb(args.adb)
        adb.connect(args.serial)
        info = adb.device_info()
    except AdbError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print_device_info(info)
    path = save_device_info(info, adb, args.output)
    print(f"Device info saved to {path}")
    # TODO (#6, #11, #12, #13): acquire, hash, log, write manifest.
    return 0
