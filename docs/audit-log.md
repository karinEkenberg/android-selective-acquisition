# Audit log and hashing

How the tool meets the requirements list for the log and hash module
(`docs/standards/KravlistaÖverLoggenOchHash.pdf`, issue #7). Implemented in
`src/android_acquisition/audit_log.py` (issue #11).

## Files in one run

```
extractions/<serial>_<UTC time>/
    data/                    acquired files (evidence), read-only after hashing
    audit_log.jsonl          the log, one JSON object per line
    audit_log.jsonl.sha256   SHA-256 of the finished log
    hashes.sha256            SHA-256 of every file in data/, written file by file
    manifest.csv             every file in data/ with SHA-256, size and time
    report.html              summary of the run
```

The `.sha256` files use the same format as `sha256sum`, so they can also be
checked without this tool (`sha256sum -c` on Linux, `Get-FileHash` in PowerShell).

## Manifest and report

Implemented in `manifest.py` and `report.py` (issue #13). Both are written at the
end of every run that has started, also when no device was found.

| Column in `manifest.csv` | Meaning |
|---|---|
| `file` | Path inside the run folder |
| `sha256`, `bytes` | Hash and size right after the file was written |
| `acquired_utc` | When the file had been written and hashed (UTC). Not the file's own date on the phone. |
| `state` | `complete`, or `incomplete` if a failed command left part of a file |
| `artifact`, `source` | What it belongs to and where on the phone it came from |
| `device_sha256` | Hash calculated on the phone before the copy (images only) |

`report.html` is built only from the log entries. It shows counts and errors, not
the content of messages or images. SMS, MMS and calls are one text file each, so the
report also gives the number of records in the file. It also lists what was **not** collected and
why, so nobody reads a missing artifact as "there was nothing there".

**One hash covers everything.** The hashes of the manifest and the report are
written to the log before it is closed. The log SHA-256 therefore protects the
log, the manifest, the report and every file. That is the one to write down.
The report cannot contain the log hash itself, because it is finished first.

`hashes.sha256` is kept as well: it grows file by file, so it exists even if a run
is cut off, and `sha256sum -c` can read it.

## Requirement → implementation

| Requirement (source) | Where in the log |
|---|---|
| Timestamp in UTC, start and end of each action (RFC 3227, SWGDE) | `timestamp_utc` on every entry; `started_utc` / `finished_utc` on every adb command and file. ISO 8601 with milliseconds and `+00:00`. |
| Examiner ID (RFC 3227, ACPO 3, SWGDE) | `examiner` on every entry, from `--examiner` (required). Also `case_id`, `os_user`, `workstation`. |
| Device and media ID: model, serial, IMEI (SWGDE, RFC 3227) | `device_identified` entry: serial, hardware serial, manufacturer, model, Android version, build fingerprint. Source path per file in `source`. IMEI: see below. |
| Exact command with all parameters (ACPO 3) | `command` as a list of every argument, incl. the full adb path and `-s <serial>`. The tool's own command line is in `tool_command`. |
| Status and result: SUCCESS/FAIL, exit code, bytes, error (ACPO 3, RFC 3227) | `status`, `exit_code`, `bytes_returned`, `error` per adb command. `bytes` per file. Errors that stop the run get an `error` entry. |
| Hash value per acquired file (NIST IR 8387, ISO/IEC 27037) | `file_acquired` entry with `sha256`, computed right after the file is written. |
| Log integrity / audit hash (NIST IR 8387) | Each entry stores the SHA-256 of the previous one (`prev_entry_sha256`) and of itself (`entry_sha256`). When the run ends the whole log is hashed to `audit_log.jsonl.sha256`. |
| Algorithm SHA-256, not MD5/SHA-1 alone | SHA-256 only (`hashlib`). |
| Hash as close to acquisition as possible | `add_file()` hashes immediately after the file is written, before the next command. |
| Hashes stored separately from the evidence | `manifest.csv`, `hashes.sha256` and `audit_log.jsonl.sha256` sit outside `data/`. |
| A third party can review and get the same result | `android-acquisition --verify <run folder>` re-checks the log hash, the chain, the manifest, the report and every file. Tool version, Python version, OS and adb version are logged. |

## IMEI

On Android 10 and later the IMEI needs the permission
`READ_PRIVILEGED_PHONE_STATE`, which only system apps have. The adb shell user
does not, so without root the IMEI cannot be read over adb. The examiner dials
`*#06#`, reads it from the screen and passes it with `--imei`. The log then says
`"imei_source": "entered by examiner (--imei)"`. Without `--imei` the field is
`null` with the reason.

## Limits

- The hash chain and log hash show **that** something changed, not who changed
  it. Someone who can rewrite the whole folder can also rewrite all hashes. That
  is why the examiner writes the log SHA-256 in the case notes, outside the
  computer, as soon as the run ends. A trusted timestamp (RFC 3161 / eIDAS)
  would close this gap but needs an external service and is out of scope.
- Read-only files protect against mistakes, not against intent.
- Timestamps come from the workstation clock. The clock should be checked
  against a reliable source before the run and the difference noted.
