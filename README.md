# android-selective-acquisition

Python tool for selective, forensically sound acquisition of Android data via ADB,
with SHA-256 hashing and audit logging. Evaluated against ISO/IEC 27037 and ACPO
principles. Degree project, IT Security Engineering (ITS25).

**Authors:** Karin Ekenberg, David Lindskog

## Repository structure

```
src/android_acquisition/   the tool
  cli.py                   command-line interface
  adb.py                   wrapper around adb
  artifacts.py             which artifacts exist and where they live
  hashing.py               SHA-256 hashing
  audit_log.py             chain-of-custody log
  manifest.py              hash manifest after each run
tests/                     automated tests
  protocols/               written test protocols
docs/                      standards, legal notes, artifact mapping
report/                    report and presentation drafts
results/                   timing and test results (numbers only)
```

## Getting started

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest
android-acquisition --help
```

Requires Python 3.10+ and [Android platform-tools](https://developer.android.com/tools/releases/platform-tools) (`adb`).

## Run an acquisition

1. Turn on USB debugging on the phone, connect the cable, unlock the phone
   and accept the "Allow USB debugging?" prompt.
2. Run the tool. `--examiner` is required. If `adb` is not on PATH, point to the
   platform-tools folder with `--adb`:

```powershell
android-acquisition --adb E:\platform-tools-latest-windows\platform-tools --serial R58X409D2EB --examiner "Karin Ekenberg" --case-id TEST-01
```

The tool checks that adb exists and that the device is connected and authorized,
then reads manufacturer, model, serial, Android version, SDK level, security patch
and build fingerprint with `adb shell getprop` (read-only).

Every step and every adb command is written to an audit log, and every acquired
file is hashed with SHA-256. The output goes to `extractions/<serial>_<UTC time>/`
(never committed to git). See [docs/audit-log.md](docs/audit-log.md) for the
fields and how they map to the requirements.

The IMEI cannot be read over adb without root on Android 10+. Dial `*#06#` on the
phone and add `--imei <number>` if it should be in the log.

Without `--serial` the tool uses the only connected device and stops if there are several.
The ADB environment variable can be used instead of `--adb`.

## Verify a run

```powershell
android-acquisition --verify extractions\R58X409D2EB_20261221T140000Z
```

Checks the log against its stored hash, the hash chain between entries, and every
acquired file against `hashes.sha256`. Anyone with the folder can run it.

## Rules

- `main` must always run. One branch per issue, e.g. `us-06-hash`.
- Link pull requests to issues with `Closes #6`. The other person reviews before merge.
- **Never commit acquired data, images or logs from real devices.** They are evidence
  and personal data. `.gitignore` blocks the common file types, but check before you commit.
