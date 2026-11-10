"""Compare declared environment variable names without printing their values."""

import argparse
import json
from pathlib import Path
import re
import sys


ASSIGNMENT = re.compile(r"(?:export[ \t]+)?([A-Za-z_][A-Za-z0-9_]*)[ \t]*=")


def read_keys(path: Path) -> set[str]:
    keys = set()
    for number, line in enumerate(path.read_text(encoding="utf-8-sig").split("\n"), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        match = ASSIGNMENT.match(line)
        if match is None:
            raise ValueError(f"{path}:{number}: expected KEY=value")
        key = match[1]
        if key in keys:
            raise ValueError(f"{path}:{number}: duplicate key {key}")
        keys.add(key)
    return keys


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("template", type=Path)
    parser.add_argument("environment", type=Path)
    args = parser.parse_args(argv)
    try:
        expected = read_keys(args.template)
        actual = read_keys(args.environment)
    except UnicodeError:
        print("Both files must use UTF-8.", file=sys.stderr)
        return 2
    except (OSError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 2
    missing = sorted(expected - actual)
    unexpected = sorted(actual - expected)
    print(json.dumps({"missing": missing, "unexpected": unexpected}))
    return int(bool(missing or unexpected))


if __name__ == "__main__":
    raise SystemExit(main())
