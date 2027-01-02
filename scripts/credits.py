#!/usr/bin/env python3
"""Check a ledger of third-party creative assets and write a credits file.

Created by vanimartech. MIT License.
"""
import argparse
import csv
import hashlib
import sys
from pathlib import Path

COLUMNS = ["file", "title", "creator", "source_url", "license", "license_url",
           "retrieved", "source_version", "modified", "changes", "sha256"]

# credit: attribution needed. commercial: commercial use allowed.
# adapt: sharing modified versions allowed. share_alike: same license on adaptations.
LICENSES = {
    "CC0-1.0": dict(credit=False, commercial=True, adapt=True, share_alike=False),
    "CC-BY-4.0": dict(credit=True, commercial=True, adapt=True, share_alike=False),
    "CC-BY-SA-4.0": dict(credit=True, commercial=True, adapt=True, share_alike=True),
    "CC-BY-ND-4.0": dict(credit=True, commercial=True, adapt=False, share_alike=False),
    "CC-BY-NC-4.0": dict(credit=True, commercial=False, adapt=True, share_alike=False),
    "CC-BY-NC-SA-4.0": dict(credit=True, commercial=False, adapt=True, share_alike=True),
    "CC-BY-NC-ND-4.0": dict(credit=True, commercial=False, adapt=False, share_alike=False),
    "MIT": dict(credit=True, commercial=True, adapt=True, share_alike=False),
    "OWN-WORK": dict(credit=False, commercial=True, adapt=True, share_alike=False),
}
YES = {"yes", "y", "true", "1"}
NO = {"no", "n", "false", "0"}


def load(path):
    with open(path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        missing = [c for c in COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError("ledger is missing columns: " + ", ".join(missing))
        return [{c: (row.get(c) or "").strip() for c in COLUMNS} for row in reader]


def digest(path):
    sha = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            sha.update(block)
    return sha.hexdigest()


def check(rows, use="commercial", assets=None):
    """Return a list of (level, file, message). Level is BLOCK or WARN."""
    found = []
    seen = set()

    def add(level, name, message):
        found.append((level, name, message))

    for number, row in enumerate(rows, start=2):
        name = row["file"] or f"row {number}"
        if not row["file"]:
            add("BLOCK", name, "file is empty")
        elif name in seen:
            add("BLOCK", name, "listed more than once")
        seen.add(name)

        modified = row["modified"].lower()
        if modified not in YES | NO:
            add("BLOCK", name, "modified must be yes or no")
        changed = modified in YES

        rule = LICENSES.get(row["license"].upper())
        if rule is None:
            add("BLOCK", name, f"license '{row['license'] or 'empty'}' is not in the "
                               "known list; a person must read the terms")
        else:
            if use == "commercial" and not rule["commercial"]:
                add("BLOCK", name, f"{row['license']} does not allow commercial use")
            if changed and not rule["adapt"]:
                add("BLOCK", name, f"{row['license']} does not allow sharing a modified version")
            if changed and rule["share_alike"]:
                add("WARN", name, "adaptations must be released under the same license")
            if rule["credit"]:
                for field in ("creator", "source_url", "license_url"):
                    if not row[field]:
                        add("BLOCK", name, f"{field} is needed for the credit line "
                                           "(write 'not supplied' if the source gives none)")
                if changed and not row["changes"]:
                    add("BLOCK", name, "say what was changed")
        if not row["retrieved"]:
            add("WARN", name, "no retrieval date, so later license changes cannot be compared")
        if rule is not LICENSES["OWN-WORK"] and not row["source_version"]:
            add("WARN", name, "no source_version, so the exact copy cannot be found again if the library changes")

        if assets and row["file"]:
            target = Path(assets) / row["file"]
            if not target.is_file():
                add("BLOCK", name, "file not found in the asset folder")
            elif row["sha256"] and digest(target) != row["sha256"].lower():
                add("BLOCK", name, "file differs from the recorded sha256")
            elif not row["sha256"]:
                add("WARN", name, "no sha256, so a swapped file would go unnoticed")

    if assets:
        for path in sorted(Path(assets).rglob("*")):
            relative = path.relative_to(assets).as_posix()
            if path.is_file() and not path.name.startswith(".") and relative not in seen:
                add("BLOCK", relative, "in the asset folder but not in the ledger")
    return found


def credits(rows):
    lines = ["# Credits", ""]
    for row in rows:
        rule = LICENSES.get(row["license"].upper())
        if rule and not rule["credit"]:
            continue
        title = row["title"] or row["file"]
        line = (f"- \"{title}\" by {row['creator'] or 'UNKNOWN'}, source: {row['source_url'] or 'UNKNOWN'}, "
                f"license: {row['license'] or 'UNKNOWN'} ({row['license_url'] or 'UNKNOWN'}).")
        line += f" Changes: {row['changes'] or 'UNKNOWN'}." if row["modified"].lower() in YES else " No changes made."
        lines.append(line)
    if len(lines) == 2:
        lines.append("No listed asset needs a credit line.")
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    one = sub.add_parser("check", help="report gaps before publishing")
    one.add_argument("ledger")
    one.add_argument("--assets", help="folder that holds the files")
    one.add_argument("--use", choices=["commercial", "noncommercial"], default="commercial")
    two = sub.add_parser("credits", help="write the credits file")
    two.add_argument("ledger")
    two.add_argument("-o", "--output")
    three = sub.add_parser("new", help="write an empty ledger")
    three.add_argument("ledger")
    args = parser.parse_args(argv)

    try:
        if args.command == "new":
            with open(args.ledger, "x", newline="", encoding="utf-8") as handle:
                csv.writer(handle).writerow(COLUMNS)
            print(f"Created {args.ledger}")
            return 0
        rows = load(args.ledger)
        if args.command == "credits":
            text = credits(rows)
            if args.output:
                Path(args.output).write_text(text, encoding="utf-8")
                print(f"Wrote {args.output}")
            else:
                print(text, end="")
            return 1 if "UNKNOWN" in text else 0
        if args.assets and not Path(args.assets).is_dir():
            raise ValueError(f"asset folder not found: {args.assets}")
        found = check(rows, args.use, args.assets)
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    for level, name, message in found:
        print(f"{level:5}  {name}: {message}")
    blocks = sum(1 for item in found if item[0] == "BLOCK")
    print(f"{len(rows)} assets, {blocks} blocking, {len(found) - blocks} warnings")
    return 1 if blocks else 0


if __name__ == "__main__":
    sys.exit(main())
