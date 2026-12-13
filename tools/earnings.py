#!/usr/bin/env python3
import argparse
import datetime
import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "lib"))
import common  # noqa: E402
import market  # noqa: E402
import nse  # noqa: E402


def cmd_filings(s, a, today):
    items = nse.pick(s.announcements(a.symbol, today - datetime.timedelta(days=a.days), today), a.kind)
    if not items:
        print("No %s filings for %s in the last %d days." % (a.kind, a.symbol, a.days))
        return 0
    for i in items[:a.limit]:
        print("%s | %s | %s\n  %s\n  %s" % (i["an_dt"], i["desc"], nse.kind_of(i),
                                          (i.get("attchmntText") or "")[:220], i.get("attchmntFile")))
    return 0


def cmd_get(s, a, today):
    items = nse.pick(s.announcements(a.symbol, today - datetime.timedelta(days=a.days), today), a.kind)
    items = [i for i in items if i.get("attchmntFile")]
    if not items:
        print("No %s filing with a PDF for %s in the last %d days." % (a.kind, a.symbol, a.days))
        return 1
    i = items[0]
    os.makedirs(a.out, exist_ok=True)
    dest = os.path.join(a.out, "%s_%s" % (a.symbol, os.path.basename(i["attchmntFile"])))
    size = s.download(i["attchmntFile"], dest)
    print("Saved %s (%d KB)\n%s | %s\n%s" % (dest, size // 1024, i["an_dt"], i["desc"], (i.get("attchmntText") or "")[:220]))
    return 0


def cmd_table(s, a, today):
    rows = nse.table_summary(s.results_table(a.symbol))
    if not rows:
        print("NSE's results table has nothing for %s." % a.symbol)
        return 1
    newest = nse.parse_nse_date(rows[0]["to"])
    age = (today - newest).days
    if age > 150:
        print("WARNING: NSE's structured table is OUT OF DATE. Its newest quarter ended %s (%d days ago). "
              "Do not treat it as current: use `get` for the latest results filing instead.\n" % (rows[0]["to"], age))
    print("Quarter ended | published | revenue | net profit | EPS   (amounts as NSE gives them, unit unconfirmed)")
    for r in rows:
        print("%s | %s | %s | %s | %s" % (r["to"], r["published"], r["revenue"], r["net_profit"], r["eps"]))
    if len(rows) >= 2:
        print("Latest vs previous quarter: revenue %s, net profit %s" % tuple(
            "n/a" if p is None else "%+.1f%%" % p for p in (
                nse.pct(rows[0]["revenue"], rows[1]["revenue"]), nse.pct(rows[0]["net_profit"], rows[1]["net_profit"]))))
    if len(rows) >= 5:
        print("Latest vs same quarter last year: revenue %s, net profit %s" % tuple(
            "n/a" if p is None else "%+.1f%%" % p for p in (
                nse.pct(rows[0]["revenue"], rows[4]["revenue"]), nse.pct(rows[0]["net_profit"], rows[4]["net_profit"]))))
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description="NSE company filings: results, investor calls, structured table.")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("filings", "get", "table"):
        sp = sub.add_parser(name)
        sp.add_argument("symbol")
        if name != "table":
            sp.add_argument("--kind", choices=("results", "calls", "all"), default="results")
            sp.add_argument("--days", type=int, default=200)
        if name == "filings":
            sp.add_argument("--limit", type=int, default=10)
        if name == "get":
            sp.add_argument("--out", default="trader/filings")
    a = p.parse_args(argv)
    a.symbol = a.symbol.upper()
    today = market.to_ist(common.now_utc()).date()
    try:
        return {"filings": cmd_filings, "get": cmd_get, "table": cmd_table}[a.cmd](nse.Session(), a, today)
    except nse.NseError as e:
        print("earnings: %s" % e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
