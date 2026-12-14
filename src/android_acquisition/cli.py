"""Command-line interface: parses arguments and runs an acquisition."""

import argparse

from android_acquisition import __version__


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="android-acquisition",
        description="Selectively acquire Android artifacts via ADB with SHA-256 hashing and audit logging.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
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


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    # TODO (#5, #6, #11, #12, #13): connect, acquire, hash, log, write manifest.
    print(f"Not implemented yet. Arguments: {args}")
    return 0
