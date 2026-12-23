"""Command-line interface: parses arguments and runs an acquisition."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from android_acquisition import __version__
from android_acquisition import artifacts
from android_acquisition.acquire import acquire
from android_acquisition.adb import Adb, AdbError, DeviceInfo
from android_acquisition.artifacts import ARTIFACTS, SelectionError
from android_acquisition.audit_log import MANIFEST_NAME, REPORT_NAME, AuditLog, verify_run

IMEI_NOT_READ = "not read: needs root on Android 10+ (dial *#06# and use --imei)"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="android-acquisition",
        description="Selectively acquire Android artifacts via ADB with SHA-256 hashing and audit logging.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--adb", help="Path to adb or the platform-tools folder (if adb is not on PATH)")
    parser.add_argument("--serial", help="ADB serial of the target device (if more than one is connected)")
    parser.add_argument("--examiner", help="Name or ID of the person running the acquisition (required, logged)")
    parser.add_argument("--case-id", help="Case or investigation identifier (written to the log)")
    parser.add_argument("--imei", help="IMEI read by the examiner from the phone (*#06#), logged as entered by hand")
    group = parser.add_argument_group("artifacts (without any of these, a menu is shown)")
    for artifact in ARTIFACTS.values():
        group.add_argument(f"--{artifact.name}", action="store_true", help=artifact.label)
    group.add_argument("--all", action="store_true", help="All artifacts above")
    group.add_argument(
        "--artifacts",
        nargs="+",
        default=[],
        metavar="NAME",
        help=f"Same as the flags, by name: {' '.join(ARTIFACTS)} or all",
    )
    parser.add_argument("--output", default="extractions", help="Output folder (never committed to git)")
    parser.add_argument(
        "--verify",
        metavar="RUN_FOLDER",
        help="Check a finished run folder (log, hash chain, manifest, report, files) and exit",
    )
    return parser


def print_device_info(info: DeviceInfo) -> None:
    print("Connected device:")
    for key, value in info.to_dict().items():
        print(f"  {key:<18} {value}")


def device_record(info: DeviceInfo, imei: str | None) -> dict[str, str]:
    """Device identity for the log, with where the IMEI came from."""
    data = info.to_dict()
    if imei:
        data["imei"] = imei.strip()
        data["imei_source"] = "entered by examiner (--imei)"
    else:
        data["imei"] = None
        data["imei_source"] = IMEI_NOT_READ
    return data


def choose_artifacts(args: argparse.Namespace) -> tuple[list[str] | None, str]:
    """Return (chosen names, how they were chosen). Raises SelectionError on a bad choice."""
    names = [n for n in ARTIFACTS if getattr(args, n)] + list(args.artifacts)
    if args.all:
        names.append("all")
    if names:
        return artifacts.validate(names), "flags"
    if not sys.stdin.isatty():
        raise SelectionError(f"No artifact chosen. Use flags such as --sms --calls, or --all.")
    return artifacts.ask(), "menu"


def run_verify(folder: str) -> int:
    result = verify_run(folder)
    for line in result.ok_lines:
        print(f"OK    {line}")
    for line in result.problems:
        print(f"FAIL  {line}")
    print("RESULT: OK, nothing has changed" if result.ok else "RESULT: FAIL, see above")
    return 0 if result.ok else 1


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.verify:
        return run_verify(args.verify)

    if not args.examiner:
        print("Error: --examiner is required, the audit log must say who ran the acquisition.", file=sys.stderr)
        return 2

    try:
        chosen, how = choose_artifacts(args)
    except SelectionError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    if chosen is None:
        print("Nothing chosen, nothing was done.")
        return 0

    try:
        adb = Adb(args.adb)
    except AdbError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    # One folder per run. Named after the device once it is known.
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    folder = Path(args.output) / f"{args.serial or 'device'}_{run_id}"
    log = AuditLog(folder, examiner=args.examiner, case_id=args.case_id)
    log.start(sys.argv if argv is None else ["android-acquisition", *argv])
    log.record(
        "artifacts_selected",
        artifacts=chosen,
        selected_by=how,
        not_selected=[name for name in ARTIFACTS if name not in chosen],
        not_available_without_root=artifacts.ROOT_ONLY,
    )
    adb.on_command = log.command  # every adb command goes straight into the log

    try:
        log.record("adb_version", adb_version=adb.version())
        adb.connect(args.serial)
        info = adb.device_info()
    except AdbError as exc:
        log.error(str(exc))
        log_hash = log.finish()
        print(f"Error: {exc}", file=sys.stderr)
        print(f"Audit log: {log.path}  (SHA-256 {log_hash})")
        print(f"Report:    {folder / REPORT_NAME}")
        return 1

    device = device_record(info, args.imei)
    log.device(device)
    print_device_info(info)
    print(f"  {'imei':<18} {device['imei'] or device['imei_source']}")

    # Device info is the first acquired file: written to data/ and hashed at once.
    info_path = log.data_dir / "device_info.json"
    info_path.write_text(json.dumps(device, indent=2, ensure_ascii=False), encoding="utf-8")
    log.add_file(info_path, source="adb shell getprop")

    print()
    for name in chosen:
        print(f"Acquiring {name} ...")
        try:
            result = acquire(adb, log, name)
        except AdbError as exc:
            log.error(str(exc), artifact=name)
            print(f"  Error: {exc}", file=sys.stderr)
            continue
        print(f"  {result.files} file(s), {result.bytes} bytes")
        for problem in result.problems:
            print(f"  Problem: {problem}")

    log_hash = log.finish()
    print()
    print(f"Run folder:     {folder}")
    print(f"Audit log:      {log.path.name}")
    print(f"Manifest:       {MANIFEST_NAME}")
    print(f"Report:         {REPORT_NAME}")
    print(f"Log SHA-256:    {log_hash}")
    print("Write the log SHA-256 in your case notes. Check the run later with:")
    print(f"  android-acquisition --verify {folder}")
    return 0
