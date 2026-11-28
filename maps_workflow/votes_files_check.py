"""Validate that generated vote files only contain supported characters."""

import sys
from pathlib import Path

ALLOWED_NON_ASCII = frozenset(("★", "☆", " ", "☒", "☐"))


def find_invalid_characters(folder_path: str | Path = "votes") -> list[str]:
    """Return actionable violations for every invalid character or unreadable file."""
    violations = []
    for path in sorted(Path(folder_path).iterdir()):
        if not path.is_file():
            continue
        try:
            content = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as error:
            violations.append(f"{path}: could not read UTF-8 text: {error}")
            continue

        for line_number, line in enumerate(content.splitlines(), start=1):
            for column, character in enumerate(line, start=1):
                if ord(character) > 127 and character not in ALLOWED_NON_ASCII:
                    violations.append(
                        f"{path}:{line_number}:{column}: unsupported character {character!r} (U+{ord(character):04X})"
                    )
    return violations


def check_ascii_files(folder_path: str | Path = "votes") -> bool:
    """Print violations and report whether all files are valid."""
    violations = find_invalid_characters(folder_path)
    for violation in violations:
        print(violation, file=sys.stderr)
    return not violations


if __name__ == "__main__":
    raise SystemExit(0 if check_ascii_files() else 1)
