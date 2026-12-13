#!/usr/bin/env python3
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import common  # noqa: E402
import market  # noqa: E402
import news  # noqa: E402


def main(argv=None):
    p = argparse.ArgumentParser(description="Recent Indian market headlines from Mint and Economic Times RSS.")
    p.add_argument("terms", nargs="*", help="symbol and/or company name; shows items mentioning any. Empty: all recent.")
    p.add_argument("--hours", type=float, default=24)
    p.add_argument("--limit", type=int, default=15)
    a = p.parse_args(argv)
    now = common.now_utc()
    items, errors = news.collect(news.FEEDS, now, a.hours, a.terms or None)
    for e in errors:
        print("feed problem: " + e)
    if not items:
        print("No headlines in the last %g hours%s." % (a.hours, " mentioning " + ", ".join(a.terms) if a.terms else ""))
        return 0 if not errors else 1
    for it in items[:a.limit]:
        t = market.to_ist(it["time"]).strftime("%d %b %H:%M IST") if it["time"] else "time unknown"
        print("[%s] %s (%s)\n  %s\n  %s" % (t, it["title"], it["source"], it["summary"][:200], it["link"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
