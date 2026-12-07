"""Bounded POSIX file/stdin reader and text/JSON output."""

import argparse
import json
import os
import stat
import sys

from .model import MAX_BYTES, ManifestError, Report, audit


def _read(path: str) -> bytes:
    if path == "-":
        return sys.stdin.buffer.read(MAX_BYTES + 1)
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
            raise ManifestError("input must be a regular file")
        return f.read(MAX_BYTES + 1)


def _text(report: Report) -> str:
    def route(path: list[str] | None) -> str:
        return "(missing)" if path is None else " > ".join(path)

    lines = []
    for row in report["rows"]:
        old, new = route(row["before_route"]), route(row["after_route"])
        lines.append(f"{row['locale']} {row['key']}: {row['kind']} [{old}] -> [{new}]")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit the before/after source of localized strings.")
    parser.add_argument("manifest", help="UTF-8 JSON regular file or - for stdin")
    parser.add_argument("--json", action="store_true", help="show versioned structured results")
    args = parser.parse_args()
    try:
        report = audit(_read(args.manifest))
    except OSError:
        print("locale-origin-diff: could not read manifest as a regular file", file=sys.stderr)
        return 2
    except ManifestError as exc:
        print(f"locale-origin-diff: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2) if args.json else _text(report))
    return 1 if report["changed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
