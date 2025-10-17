from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path
from typing import List

from .base import ScrapeContext
from .registry import registry


def parse_date(s: str) -> date:
    return date.fromisoformat(s)


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Webb-site scrapers to produce local CSV batches")
    sub = parser.add_subparsers(dest="cmd", required=True)

    run = sub.add_parser("run", help="Run scrapers")
    run.add_argument("--out", required=True, type=Path, help="Output directory for CSV files")
    grp = run.add_mutually_exclusive_group(required=True)
    grp.add_argument("--all", action="store_true", help="Run all scrapers")
    grp.add_argument("--only", choices=list(registry().keys()), help="Run a single scraper by key")
    run.add_argument("--from", dest="from_", type=parse_date, help="From date (YYYY-MM-DD)")
    run.add_argument("--to", dest="to", type=parse_date, help="To date (YYYY-MM-DD)")
    run.add_argument("--mock", action="store_true", help="Run in mock mode (no HTTP)")

    args = parser.parse_args(argv)

    ctx = ScrapeContext(out_dir=args.out, from_date=args.from_, to_date=args.to, mock=args.mock)
    reg = registry()

    ran = []
    if args.all:
        for key, s in reg.items():
            ran.append((key, s.run(ctx)))
    else:
        s = reg[args.only]
        ran.append((args.only, s.run(ctx)))

    for key, files in ran:
        for f in files:
            print(f"[{key}] wrote {f}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
