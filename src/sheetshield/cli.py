"""CLI for local scan and sanitize tasks."""
from __future__ import annotations
import argparse
import json
import sys
from .core import ShieldError, scan, sanitize, write_report

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sheetshield", description="CellCurtain Local (formerly SheetShield Local): local data minimization. Private review always required.")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("scan", "sanitize"):
        p = sub.add_parser(name)
        p.add_argument("input")
        p.add_argument("--mask-column", action="append", default=[], help="Additional column header to mask entirely; repeat as needed.")
        p.add_argument("--report", help="Write a new counts-only JSON report.")
        if name == "sanitize":
            p.add_argument("output", help="New CSV or XLSX file, same type as input. No overwrite.")
    args = parser.parse_args(argv)
    try:
        report = scan(args.input, extra_columns=args.mask_column) if args.command == "scan" else sanitize(args.input, args.output, extra_columns=args.mask_column)
        if args.report:
            write_report(report, args.report)
        print(json.dumps(report, indent=2))
        return 0
    except (ShieldError, OSError):
        # No exception traceback or sensitive filenames/contents on stderr.
        print("CellCurtain Local refused or could not complete the operation. Check input format, limits and that output/report paths are new and writable.", file=sys.stderr)
        return 2
