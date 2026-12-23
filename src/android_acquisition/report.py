"""Summary report written after each run (issue #13).

The report is built only from the audit log entries, so it cannot say anything
that the log does not. It is one HTML file without scripts or external files:
it opens offline in any browser and can be printed to PDF.

It shows counts and errors, never the content of messages, calls or images.
"""

from __future__ import annotations

from html import escape
from typing import Any

STYLE = """
body { font: 16px/1.5 system-ui, sans-serif; color: #1a1a1a; background: #fff;
       max-width: 60rem; margin: 2rem auto; padding: 0 1rem; }
h1 { font-size: 1.6rem; margin-bottom: .5rem; }
h2 { font-size: 1.15rem; margin-top: 2rem; }
table { border-collapse: collapse; width: 100%; }
th, td { text-align: left; vertical-align: top; padding: .4rem .6rem;
         border-bottom: 1px solid #ccc; overflow-wrap: anywhere; }
th { overflow-wrap: normal; }
table.facts th { width: 14rem; }
.result { padding: .6rem .8rem; border: 2px solid; font-weight: 600; }
.ok { color: #14602b; } .fail { color: #a11212; }
@media print { body { margin: 0; max-width: none; font-size: 11pt; } }
"""


def _text(value: Any) -> str:
    return "–" if value is None or value == "" else escape(str(value))


def _facts(pairs: list[tuple[str, Any]]) -> str:
    rows = "".join(f"<tr><th>{escape(k)}</th><td>{_text(v)}</td></tr>\n" for k, v in pairs)
    return f'<table class="facts">\n{rows}</table>\n'


def _table(headers: list[str], rows: list[list[Any]]) -> str:
    head = "".join(f"<th>{escape(h)}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{_text(c)}</td>" for c in row) + "</tr>\n" for row in rows)
    return f"<table>\n<tr>{head}</tr>\n{body}</table>\n"


def _contents(files: list[dict[str, Any]]) -> str:
    """What the files hold, e.g. "sms.txt: 7 records; mms.txt: 0 records"."""
    parts = [f"{e['file'].rsplit('/', 1)[-1]}: {e['records']} records" for e in files if "records" in e]
    copied = sum("records" not in e for e in files)
    if copied:
        parts.append(f"{copied} copied file(s)")
    return "; ".join(parts)


def _artifact_rows(entries: list[dict[str, Any]], chosen: list[str]) -> list[list[Any]]:
    finished = {e["artifact"]: e for e in entries if e["event"] == "artifact_end"}
    rows = []
    for name in chosen:
        files = [e for e in entries if e["event"] == "file_acquired" and e.get("artifact") == name]
        if name not in finished:
            result = "Not completed"
        elif finished[name]["problems"]:
            result = f"{len(finished[name]['problems'])} problem(s)"
        else:
            result = "OK"
        rows.append([name, _contents(files), len(files), sum(e["bytes"] for e in files), result])
    return rows


def build_report(
    entries: list[dict[str, Any]], finished_utc: str, manifest_name: str, manifest_sha256: str
) -> str:
    """Return the report as an HTML document."""

    def first(event: str) -> dict[str, Any]:
        return next((e for e in entries if e["event"] == event), {})

    start = first("session_start")
    selected = first("artifacts_selected")
    device = first("device_identified").get("device")
    files = [e for e in entries if e["event"] == "file_acquired"]
    errors = [e for e in entries if e["event"] == "error"]
    failed_commands = [e for e in entries if e["event"] == "adb_command" and e["status"] != "SUCCESS"]
    clean = all(e["status"] == "SUCCESS" for e in entries)

    parts = [
        '<p class="result ok">Completed without errors</p>\n'
        if clean
        else '<p class="result fail">Finished with errors, see Errors below</p>\n',
        "<h2>Run</h2>\n",
        _facts(
            [
                ("Case ID", start.get("case_id")),
                ("Examiner", start.get("examiner")),
                ("Started (UTC)", start.get("timestamp_utc")),
                ("Finished (UTC)", finished_utc),
                ("Tool", f"{start.get('tool')} {start.get('tool_version')}"),
                ("adb", first("adb_version").get("adb_version")),
                ("Workstation", f"{start.get('workstation')} ({start.get('os')})"),
            ]
        ),
        "<h2>Device</h2>\n",
    ]
    if device:
        parts.append(
            _facts(
                [
                    ("Manufacturer", device.get("manufacturer")),
                    ("Model", device.get("model")),
                    ("Serial", device.get("serial")),
                    ("Android version", device.get("android_version")),
                    ("Security patch", device.get("security_patch")),
                    ("Build fingerprint", device.get("build_fingerprint")),
                    ("IMEI", device.get("imei")),
                    ("IMEI source", device.get("imei_source")),
                ]
            )
        )
    else:
        parts.append("<p>No device was identified.</p>\n")

    parts.append("<h2>Artifacts</h2>\n")
    parts.append(f"<p>Chosen by the examiner with: {_text(selected.get('selected_by'))}.</p>\n")
    parts.append(
        _table(["Artifact", "Contents", "Files", "Bytes", "Result"], _artifact_rows(entries, selected.get("artifacts", [])))
    )

    not_chosen = selected.get("not_selected", [])
    root_only = selected.get("not_available_without_root", {})
    parts.append("<h2>Not collected</h2>\n")
    parts.append("<p>This data may exist on the device. It is not part of this run.</p>\n")
    parts.append(
        _table(
            ["Artifact", "Reason"],
            [[name, "Not chosen for this run"] for name in not_chosen]
            + [[name, reason] for name, reason in root_only.items()],
        )
    )

    parts.append("<h2>Errors</h2>\n")
    if errors:
        parts.append(
            _table(
                ["Time (UTC)", "Artifact", "Error", "Source"],
                [[e["timestamp_utc"], e.get("artifact"), e["message"], e.get("source")] for e in errors],
            )
        )
    if failed_commands:
        parts.append("<p>adb commands that failed:</p>\n")
        parts.append(
            _table(
                ["Log entry", "Command", "Exit code", "Error"],
                [[e["seq"], " ".join(e["command"]), e["exit_code"], e["error"]] for e in failed_commands],
            )
        )
    if not errors and not failed_commands:
        parts.append("<p>None.</p>\n")

    parts.append("<h2>Integrity</h2>\n")
    parts.append(
        _facts(
            [
                ("Files in manifest", f"{len(files)}" + (" (including device_info.json)" if device else "")),
                ("Manifest", manifest_name),
                ("Manifest SHA-256", manifest_sha256),
            ]
        )
    )
    parts.append(
        "<p>The SHA-256 of this report is in the audit log. Check the whole run with "
        "<code>android-acquisition --verify &lt;run folder&gt;</code>.</p>\n"
    )

    return (
        '<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>Acquisition report</title>\n<style>{STYLE}</style>\n</head>\n<body>\n"
        "<h1>Acquisition report</h1>\n" + "".join(parts) + "</body>\n</html>\n"
    )
