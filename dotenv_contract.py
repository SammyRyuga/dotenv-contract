"""Compare declared environment variable names without printing their values."""

import argparse
import json
import os
from pathlib import Path
import re
import sys


ASSIGNMENT = re.compile(r"(?:export[ \t]+)?([A-Za-z_][A-Za-z0-9_]*)[ \t]*=")
# Match the opening quote again, skipping escaped characters within the value.
QUOTED_VALUE = re.compile(r"""(['"])(?:\\.|(?!\1)[^\\])*\1""")


def read_keys(path: Path) -> set[str]:
    try:
        contents = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError(f"{path}: expected UTF-8 text") from None
    keys = set()
    for number, line in enumerate(contents.split("\n"), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        match = ASSIGNMENT.match(line)
        if match is None:
            raise ValueError(f"{path}:{number}: expected KEY=value")
        value = line[match.end():].lstrip()
        if value.startswith(("'", '"')):
            quoted = QUOTED_VALUE.match(value)
            if quoted is None:
                raise ValueError(f"{path}:{number}: expected a closing quote on the same line")
            trailing = value[quoted.end():].lstrip()
            if trailing and not trailing.startswith("#"):
                raise ValueError(f"{path}:{number}: expected a comment or end of line after quoted value")
        key = match[1]
        if key in keys:
            raise ValueError(f"{path}:{number}: duplicate key {key}")
        keys.add(key)
    return keys


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("template", type=Path)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("environment", type=Path, nargs="?")
    source.add_argument("--process-env", action="store_true",
                        help="Check required keys in the current process environment.")
    parser.add_argument("--optional", action="append", default=[], metavar="KEY",
                        help="Allow a template key to be absent. Repeat for each key.")
    parser.add_argument("--allow-extra", action="store_true",
                        help="Allow keys that are absent from the template.")
    args = parser.parse_args(argv)
    try:
        expected = read_keys(args.template)
        if args.process_env:
            actual = {key for key in expected if key in os.environ}
        else:
            actual = read_keys(args.environment)
        optional = set(args.optional)
        if optional - expected:
            raise ValueError("--optional keys must be declared in the template")
    except (OSError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 2
    missing = sorted(expected - optional - actual)
    unexpected = [] if args.allow_extra else sorted(actual - expected)
    print(json.dumps({"missing": missing, "unexpected": unexpected}))
    return int(bool(missing or unexpected))


if __name__ == "__main__":
    raise SystemExit(main())
