"""Command-line entry point for EvalLens."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .core import InputError, compare
from .report import console, write_reports


def main(args=None):
    parser = argparse.ArgumentParser(description="Compare two saved prediction runs without calling a model.")
    parser.add_argument("--version", action="version", version=f"EvalLens {__version__}")
    parser.add_argument("gold", type=Path, help="reference cases (UTF-8 JSONL)")
    parser.add_argument("baseline", type=Path, help="baseline predictions (UTF-8 JSONL)")
    parser.add_argument("candidate", type=Path, help="candidate predictions (UTF-8 JSONL)")
    parser.add_argument("--out", type=Path, help="write JSON, CSV and static HTML into a NEW directory")
    parser.add_argument("--gate", choices=("regressions", "all-pass", "none"), default="regressions",
                        help="when to return status 1 (default: regressions)")
    options = parser.parse_args(args)
    try:
        result = compare(options.gold, options.baseline, options.candidate)
        if options.out is not None:
            write_reports(result, options.out)
    except FileExistsError:
        print("evallens: output already exists; choose a NEW directory", file=sys.stderr)
        return 2
    except (OSError, InputError) as exc:
        print(f"evallens: {exc}", file=sys.stderr)
        return 2
    print(console(result))
    if options.out is not None:
        print(f"\nReport: {options.out / 'index.html'}")
    s = result["summary"]
    return int((options.gate == "regressions" and s["change"]["regressed"] > 0) or
               (options.gate == "all-pass" and s["candidate"]["pass"] < s["total"]))


if __name__ == "__main__":
    sys.exit(main())
