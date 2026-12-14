"""Generate fictional test data and a ground-truth file.

All names are fictional. Phone numbers are in the range 070-1740605..070-1740699,
which the Swedish PTS reserves for use in fiction, so they belong to no one.

Run:  python tests/testdata/generate.py   (needs Pillow for the test image)
"""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import quoteattr

OUT = Path(__file__).parent
FILES = OUT / "files"


def ms(text: str) -> int:
    """'2026-12-10 09:15' (UTC) -> epoch milliseconds."""
    dt = datetime.strptime(text, "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc)
    return int(dt.timestamp() * 1000)


CONTACTS = [
    ("Anna Testsson", "+46701740605", "anna.testsson@example.com"),
    ("Bertil Provsson", "+46701740606", "bertil.provsson@example.com"),
    ("Cecilia Exempel", "+46701740607", "cecilia.exempel@example.com"),
    ("Daniel Fiktiv", "+46701740608", "daniel.fiktiv@example.com"),
    ("Eva Labb", "+46701740609", "eva.labb@example.com"),
]

# (address, type 1=received 2=sent, time UTC, body)
SMS = [
    ("+46701740605", 1, "2026-12-10 09:15", "Hi! Are we meeting at 12?"),
    ("+46701740605", 2, "2026-12-10 09:17", "Yes, see you at the cafe."),
    ("+46701740606", 1, "2026-12-11 14:02", "The package code is 4711."),
    ("+46701740607", 2, "2026-12-11 18:30", "Send me the pictures from Saturday please"),
    ("+46701740607", 1, "2026-12-11 18:45", "Sent them by mail now."),
    ("+46701740608", 1, "2026-12-12 08:05", "Meeting moved to Monday."),
    ("+46701740699", 1, "2026-12-12 22:41", "Unknown sender test message (not a contact)."),
    ("+46701740609", 2, "2026-12-13 10:10", "Test with special characters: åäö ÅÄÖ & <tag> \"quotes\""),
]

# (number, type 1=incoming 2=outgoing 3=missed, time UTC, duration seconds)
CALLS = [
    ("+46701740605", 2, "2026-12-10 11:00", 125),
    ("+46701740606", 1, "2026-12-11 13:30", 47),
    ("+46701740607", 3, "2026-12-11 19:00", 0),
    ("+46701740608", 1, "2026-12-12 09:20", 312),
    ("+46701740699", 3, "2026-12-12 23:05", 0),
    ("+46701740609", 2, "2026-12-13 10:30", 61),
]


# Visited by hand in Chrome on the device (cannot be imported).
BROWSER_VISITS = [
    "https://example.com/",
    "https://en.wikipedia.org/wiki/Digital_forensics",
    "https://www.iso.org/standard/44381.html",
]


def write_contacts() -> None:
    cards = []
    for name, phone, email in CONTACTS:
        first, last = name.split(" ", 1)
        cards.append(
            "BEGIN:VCARD\r\nVERSION:3.0\r\n"
            f"N:{last};{first};;;\r\nFN:{name}\r\n"
            f"TEL;TYPE=CELL:{phone}\r\nEMAIL:{email}\r\nEND:VCARD\r\n"
        )
    (OUT / "contacts.vcf").write_text("".join(cards), encoding="utf-8")


def write_sms() -> None:
    names = {p: n for n, p, _ in CONTACTS}
    rows = [
        f'  <sms protocol="0" address="{a}" date="{ms(t)}" type="{ty}" subject="null" '
        f'body={quoteattr(b)} toa="null" sc_toa="null" service_center="null" read="1" status="-1" '
        f'locked="0" date_sent="{ms(t)}" readable_date="{t}" contact_name={quoteattr(names.get(a, "(Unknown)"))} />'
        for a, ty, t, b in SMS
    ]
    xml = (
        "<?xml version='1.0' encoding='UTF-8' standalone='yes' ?>\n"
        f'<smses count="{len(rows)}">\n' + "\n".join(rows) + "\n</smses>\n"
    )
    (OUT / "sms.xml").write_text(xml, encoding="utf-8")


def write_calls() -> None:
    names = {p: n for n, p, _ in CONTACTS}
    rows = [
        f'  <call number="{n}" duration="{d}" date="{ms(t)}" type="{ty}" presentation="1" '
        f'readable_date="{t}" contact_name={quoteattr(names.get(n, "(Unknown)"))} />'
        for n, ty, t, d in CALLS
    ]
    xml = (
        "<?xml version='1.0' encoding='UTF-8' standalone='yes' ?>\n"
        f'<calls count="{len(rows)}">\n' + "\n".join(rows) + "\n</calls>\n"
    )
    (OUT / "calls.xml").write_text(xml, encoding="utf-8")


def write_files() -> None:
    (FILES / "Download").mkdir(parents=True, exist_ok=True)
    (FILES / "DCIM").mkdir(parents=True, exist_ok=True)
    (FILES / "Download" / "meeting_notes.txt").write_text(
        "Test file for the degree project.\nMeeting Monday 10:00.\n", encoding="utf-8"
    )
    (FILES / "Download" / "budget.csv").write_text(
        "item,amount\nrent,8000\nfood,3000\n", encoding="utf-8"
    )
    from PIL import Image  # only needed here

    img = Image.new("RGB", (640, 480), (40, 120, 200))
    exif = Image.Exif()
    exif[0x010F] = "TestMaker"            # Make
    exif[0x0110] = "TestPhone 1"           # Model
    exif[0x0132] = "2026:12:12 15:30:00"   # DateTime
    gps = {1: "N", 2: (59.0, 38.0, 0.0), 3: "E", 4: (17.0, 4.0, 0.0)}  # Enköping area
    exif[0x8825] = gps
    img.save(FILES / "DCIM" / "IMG_20261212_153000.jpg", exif=exif.tobytes(), quality=90)


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def write_ground_truth() -> None:
    files = sorted(p for p in FILES.rglob("*") if p.is_file())
    truth = {
        "description": "Exactly what is loaded onto the test device. Compare acquisition output with this.",
        "contacts": [{"name": n, "phone": p, "email": e} for n, p, e in CONTACTS],
        "sms": [{"address": a, "type": {1: "received", 2: "sent"}[ty], "time_utc": t, "body": b} for a, ty, t, b in SMS],
        "calls": [{"number": n, "type": {1: "incoming", 2: "outgoing", 3: "missed"}[ty], "time_utc": t, "duration_s": d} for n, ty, t, d in CALLS],
        "browser_visits_manual": BROWSER_VISITS,
        "files": [
            {"device_path": "/sdcard/" + p.relative_to(FILES).as_posix(), "size": p.stat().st_size, "sha256": sha256(p)}
            for p in files
        ],
    }
    (OUT / "ground_truth.json").write_text(json.dumps(truth, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    write_contacts()
    write_sms()
    write_calls()
    write_files()
    write_ground_truth()
    print("Test data written to", OUT)
