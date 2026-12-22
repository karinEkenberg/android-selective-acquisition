"""Which artifacts can be acquired without root, and how (from the artifact map, issue #4).

See docs/artifact-map.md for the sources behind every entry. Only artifacts that
the adb ``shell`` user can read without root are offered. Artifacts that need
root are listed in ROOT_ONLY so the tool can say why it will not collect them,
instead of skipping them silently.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Artifact:
    name: str
    label: str
    # Content providers queried with "adb exec-out content query --uri <uri>".
    uris: tuple[str, ...] = ()
    # Folders on shared storage copied with "adb pull -a".
    folders: tuple[str, ...] = ()
    # Only files with these extensions are copied from the folders.
    extensions: tuple[str, ...] = field(default_factory=tuple)


ARTIFACTS: dict[str, Artifact] = {
    "sms": Artifact(
        name="sms",
        label="SMS and MMS (content://sms, content://mms)",
        uris=("content://sms", "content://mms"),
    ),
    "calls": Artifact(
        name="calls",
        label="Call log (content://call_log/calls)",
        uris=("content://call_log/calls",),
    ),
    "images": Artifact(
        name="images",
        label="Images in DCIM and Pictures, plus the MediaStore image index",
        uris=("content://media/external/images/media",),
        folders=("/sdcard/DCIM", "/sdcard/Pictures"),
        extensions=(".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp", ".gif", ".dng"),
    ),
}

# Known artifacts that cannot be acquired without root (see docs/artifact-map.md).
ROOT_ONLY: dict[str, str] = {
    "chrome": "Chrome history is app-private (/data/data/com.android.chrome), needs root",
    "browser": "Browser history (Chrome, Samsung Internet) is app-private, needs root",
    "rcs": "RCS chat in Google Messages (bugle_db) is app-private, needs root",
}


class SelectionError(ValueError):
    """An invalid artifact choice, with a message meant for the examiner."""


def validate(names: list[str]) -> list[str]:
    """Return the chosen names in a fixed order, or raise SelectionError with a clear reason."""
    chosen: list[str] = []
    for raw in names:
        name = raw.strip().lower()
        if name in ("all", "alla"):
            return list(ARTIFACTS)
        if name in ARTIFACTS:
            if name not in chosen:
                chosen.append(name)
        elif name in ROOT_ONLY:
            raise SelectionError(f"'{name}' cannot be acquired: {ROOT_ONLY[name]}.")
        else:
            raise SelectionError(
                f"Unknown artifact '{raw}'. Choose from: {', '.join(ARTIFACTS)} (or all)."
            )
    if not chosen:
        raise SelectionError(f"No artifact chosen. Choose from: {', '.join(ARTIFACTS)} (or all).")
    return [n for n in ARTIFACTS if n in chosen]


def menu_text() -> str:
    lines = ["Which artifacts should be acquired?"]
    for i, artifact in enumerate(ARTIFACTS.values(), start=1):
        lines.append(f"  {i}. {artifact.name:<7} {artifact.label}")
    lines.append("Not available without root: " + ", ".join(ROOT_ONLY))
    lines.append("Type numbers or names separated by commas (e.g. 1,3), 'all', or 'q' to quit.")
    return "\n".join(lines)


def parse_menu_answer(answer: str) -> list[str]:
    """Turn a menu answer like '1,3' or 'sms calls' into artifact names."""
    keys = list(ARTIFACTS)
    names = []
    for part in answer.replace(",", " ").split():
        if part.isdigit():
            index = int(part) - 1
            if not 0 <= index < len(keys):
                raise SelectionError(f"There is no number {part}. Choose 1–{len(keys)}.")
            names.append(keys[index])
        else:
            names.append(part)
    return validate(names)


def ask(input_fn=input, print_fn=print) -> list[str] | None:
    """Show the menu until the answer is valid. Returns None if the examiner quits."""
    print_fn(menu_text())
    while True:
        answer = input_fn("> ").strip()
        if answer.lower() in ("q", "quit", "exit"):
            return None
        try:
            return parse_menu_answer(answer)
        except SelectionError as exc:
            print_fn(f"  {exc}")
