#!/usr/bin/env python3
"""CLI: seed FAQs, process fixtures, print the joined routing report."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from smartroute.pipeline import format_report, run_fixtures  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Run SmartRoute ETL fixtures")
    parser.add_argument(
        "--db",
        default=os.environ.get("DATABASE_PATH", "data/smartroute.db"),
        help="SQLite database path",
    )
    parser.add_argument(
        "--fixtures",
        default=os.environ.get("FIXTURES_PATH", "data/fixtures.json"),
    )
    parser.add_argument(
        "--faq",
        default=os.environ.get("FAQ_PATH", "data/faq_seed.json"),
    )
    parser.add_argument(
        "--out",
        default="",
        help="Optional path to write the report (e.g. evidence/routes.txt)",
    )
    args = parser.parse_args()

    cases = run_fixtures(db_path=args.db, fixtures_path=args.fixtures, faq_path=args.faq)
    report = format_report(cases)
    print(report, end="")
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(report, encoding="utf-8")
        print(f"Wrote {out_path}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
