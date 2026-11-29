#!/usr/bin/env python3
import argparse
import os
import sys
import time

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "lib"))
import alerts  # noqa: E402
import common  # noqa: E402
import data  # noqa: E402
import kite  # noqa: E402
import market  # noqa: E402

RULES = "trader/alerts.json"
STATE = "trader/alerts_state.json"


def load_rules(path):
    return (common.read_json(path, {}) or {}).get("rules", [])


def save_rules(path, rules):
    common.write_json(path, {"rules": rules})


def fired_today(path, today):
    st = common.read_json(path, {}) or {}
    return set(st.get("fired", [])) if st.get("date") == today else set()


def get_quotes(a, symbols, today):
    if a.quotes:
        return {k: float(v) for k, v in (kv.split("=") for kv in a.quotes.split(","))}
    if not symbols:
        return {}
    client = data.client_from_session(a.session, today)
    return client.ltp(sorted(symbols))


def run_check(a):
    now = common.parse_now(a.now)
    today = market.to_ist(now).date().isoformat()
    rules = load_rules(a.rules)
    fired = fired_today(a.state, today)
    symbols = {r["symbol"] for r in rules if r["type"] == "price" and r["id"] not in fired}
    quotes = get_quotes(a, symbols, today)
    rings = alerts.evaluate(rules, quotes, now, market.load_calendar(a.holidays), fired)
    for r in rings:
        print("\a>>> ALERT: " + r["message"])
        fired.add(r["id"])
    if rings:
        common.write_json(a.state, {"date": today, "fired": sorted(fired)})
    return rings, quotes


def main(argv=None):
    p = argparse.ArgumentParser(description="Price and time alerts for NSE day trading (prints; no orders).")
    p.add_argument("--rules", default=RULES)
    p.add_argument("--state", default=STATE)
    p.add_argument("--session", default="trader/kite_session.json")
    p.add_argument("--config", default="trader/config.json")
    p.add_argument("--orders", default="trader/orders.json")
    p.add_argument("--holidays")
    p.add_argument("--now", help="ISO time, for testing")
    p.add_argument("--quotes", help="SYM=price,... instead of calling Kite, for testing")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("price")
    s.add_argument("symbol")
    s.add_argument("op", choices=["above", "below"])
    s.add_argument("level", type=float)
    s.add_argument("--note", default="")
    s = sub.add_parser("time")
    s.add_argument("at", help="HH:MM IST")
    s.add_argument("--note", default="")
    sub.add_parser("from-orders", help="stop, target and flat-by alerts for every PASSed order")
    sub.add_parser("list")
    s = sub.add_parser("remove")
    s.add_argument("id")
    sub.add_parser("status", help="is the market open")
    sub.add_parser("check", help="evaluate once now")
    s = sub.add_parser("watch", help="check repeatedly until the close")
    s.add_argument("--every", type=int, default=15, help="seconds between checks")
    a = p.parse_args(argv)

    if a.cmd == "status":
        st = market.market_status(common.parse_now(a.now), market.load_calendar(a.holidays))
        print("IST %s (%s): %s%s" % (st["now_ist"], st["weekday"], "OPEN" if st["open"] else st["phase"].upper(),
                                     (", " + st["reason"]) if st["reason"] else ""))
        if "warning" in st:
            print("note: " + st["warning"])
        return 0
    rules = load_rules(a.rules)
    if a.cmd == "price":
        rid = "%s-%s-%s" % (a.symbol.upper(), a.op, a.level)
        rules = [r for r in rules if r["id"] != rid] + [{"id": rid, "type": "price", "symbol": a.symbol.upper(), "op": a.op, "level": a.level, "note": a.note}]
    elif a.cmd == "time":
        market.parse_hhmm(a.at)
        rid = "time-" + a.at
        rules = [r for r in rules if r["id"] != rid] + [{"id": rid, "type": "time", "at": a.at, "note": a.note}]
    elif a.cmd == "from-orders":
        doc = common.read_json(a.orders)
        new = alerts.rules_from_orders((doc or {}).get("orders", []), common.load_config(a.config))
        if not new:
            print("No PASSed orders in %s. Run trader-risk first." % a.orders)
            return 1
        ids = {r["id"] for r in new}
        rules = [r for r in rules if r["id"] not in ids] + new
    elif a.cmd == "remove":
        rules = [r for r in rules if r["id"] != a.id]
    elif a.cmd == "list":
        for r in rules:
            print("%-22s %s" % (r["id"], ("%s %s %s" % (r["symbol"], r["op"], r["level"])) if r["type"] == "price" else "at %s IST" % r["at"]))
        print("%d alerts" % len(rules))
        return 0
    if a.cmd in ("price", "time", "from-orders", "remove"):
        save_rules(a.rules, rules)
        print("%d alerts saved to %s" % (len(rules), a.rules))
        return 0
    try:
        if a.cmd == "check":
            rings, quotes = run_check(a)
            print("Checked %d prices, %d alerts rang." % (len(quotes), len(rings)))
            return 0
        while True:
            now = common.parse_now(a.now)
            st = market.market_status(now, market.load_calendar(a.holidays))
            if st["phase"] == "closed":
                print("Market closed, watch ending.")
                return 0
            run_check(a)
            time.sleep(a.every)
    except (data.DataError, kite.KiteError) as e:
        print("alerts: %s" % e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
