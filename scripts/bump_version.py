"""Prepare a version/changelog change for review; never publish or deploy."""
import argparse
from pathlib import Path
import re

VERSION = re.compile(r"(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})")


def next_version(current, kind):
    if not VERSION.fullmatch(current):
        raise ValueError("Expected stable X.Y.Z in core/VERSION")
    a, b, c = map(int, current.split("."))
    if kind == "major":
        a, b, c = a + 1, 0, 0
    elif kind == "minor":
        b, c = b + 1, 0
    elif kind == "patch":
        c += 1
    else:
        raise ValueError("Choose patch, minor or major")
    result = f"{a}.{b}.{c}"
    if not VERSION.fullmatch(result):
        raise ValueError("Version exceeds supported range")
    return result


def prepare_bump(root, kind, *, apply=False):
    root = Path(root)
    version_file = root / "core/VERSION"
    changelog_file = root / "CHANGELOG.md"
    current = version_file.read_text(encoding="utf-8").strip()
    target = next_version(current, kind)
    changelog = changelog_file.read_text(encoding="utf-8")
    headings = list(re.finditer(r"(?m)^## ([^\n]+?)\s*$", changelog))
    if not headings or headings[0].group(1) != "Unreleased":
        raise ValueError("Add an Unreleased section at the top of CHANGELOG.md")
    if len(headings) < 2 or headings[1].group(1) != current:
        raise ValueError("Current version and first released changelog section differ")
    if any(m.group(1) in {target, "Unreleased"} for m in headings[1:]):
        raise ValueError("Duplicate release or Unreleased heading")
    notes = changelog[headings[0].end():headings[1].start()].strip()
    if not notes or not any(line.startswith("- ") and line[2:].strip() for line in notes.splitlines()):
        raise ValueError("Write at least one release note under Unreleased")
    updated = changelog[:headings[0].start()] + "## " + target + "\n" + notes + "\n\n" + changelog[headings[1].start():]
    if apply:
        # All input validation precedes writes. Review and commit both files together.
        changelog_file.write_text(updated, encoding="utf-8")
        version_file.write_text(target + "\n", encoding="utf-8")
    return current, target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=("patch", "minor", "major"))
    parser.add_argument("--apply", action="store_true", help="Write both files; default is preview")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    try:
        current, target = prepare_bump(args.root, args.kind, apply=args.apply)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(f"{current} -> {target} ({'prepared; review both files' if args.apply else 'preview only'})")


if __name__ == "__main__":
    main()
