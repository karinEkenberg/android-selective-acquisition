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
  report.py                summary report after each run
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
android-acquisition --adb E:\platform-tools-latest-windows\platform-tools --serial R58X409D2EB --examiner "Karin Ekenberg" --case-id TEST-01 --sms --calls
```

### Choose artifacts

Only what the case needs is acquired. Choose with flags, or leave them out to get a menu:

| Flag | Artifact | How (no root) |
|---|---|---|
| `--sms` | SMS and MMS | `adb exec-out content query --uri content://sms` and `content://mms` |
| `--calls` | Call log | `content://call_log/calls` |
| `--images` | Images in `/sdcard/DCIM` and `/sdcard/Pictures` + MediaStore index | `sha256sum` on the phone, `adb pull -a`, SHA-256 again on the computer |
| `--all` | All of the above | |

`--artifacts sms calls` does the same by name. Unknown names and artifacts that
need root (`chrome`, `browser`, `rcs`) are refused with a clear message. The
choice, and how it was made (flags or menu), is written to the audit log.

For images the hash on the phone and the hash of the copy must match; a
difference is logged as an error. Content provider output is saved byte for byte
as text under `data/<artifact>/`.

The tool checks that adb exists and that the device is connected and authorized,
then reads manufacturer, model, serial, Android version, SDK level, security patch
and build fingerprint with `adb shell getprop` (read-only).

Every step and every adb command is written to an audit log, and every acquired
file is hashed with SHA-256. The output goes to `extractions/<serial>_<UTC time>/`
(never committed to git). See [docs/audit-log.md](docs/audit-log.md) for the
fields and how they map to the requirements.

After each run, also when it fails, two files are written next to `data/`:

- `manifest.csv`: every acquired file with SHA-256, size and time
- `report.html`: device, artifacts, start and end time, what was not collected and
  any errors. Opens in any browser, offline, and can be printed to PDF.

The IMEI cannot be read over adb without root on Android 10+. Dial `*#06#` on the
phone and add `--imei <number>` if it should be in the log.

Without `--serial` the tool uses the only connected device and stops if there are several.
The ADB environment variable can be used instead of `--adb`.

## Verify a run

```powershell
android-acquisition --verify extractions\R58X409D2EB_20261221T140000Z
```

Checks the log against its stored hash, the hash chain between entries, the
manifest and the report against their hashes in the log, and every file in
`data/` against the manifest. Changed, missing and added files are reported.
Anyone with the folder can run it.

## Rules

- `main` must always run. One branch per issue, e.g. `us-06-hash`.
- Link pull requests to issues with `Closes #6`. The other person reviews before merge.
- **Never commit acquired data, images or logs from real devices.** They are evidence
  and personal data. `.gitignore` blocks the common file types, but check before you commit.
