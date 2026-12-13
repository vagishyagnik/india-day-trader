#!/usr/bin/env python3
import argparse
import datetime
import json
import os
import sys
import time

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "lib"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import data  # noqa: E402
import entrywatch  # noqa: E402
import kite  # noqa: E402
import market  # noqa: E402
from backtest import load_strategy  # noqa: E402

HISTORY_DAYS = 8


def fetch_bars(client, token, now):
    day = market.to_ist(now).date()
    start = datetime.datetime.combine(day - datetime.timedelta(days=HISTORY_DAYS), market.OPEN)
    end = datetime.datetime.combine(day, market.CLOSE)
    return client.historical(token, "5minute", start, end)


def show(res, a):
    head = "%s: %s" % (res["symbol"], res["status"])
    if "last_close" in res:
        head += " (last 5-min bar ended %s, close Rs %s)" % (res["last_bar_end"], res["last_close"])
    print(head)
    print("  " + res["detail"])
    for w in res["warnings"]:
        print("  note: " + w)
    p = res.get("plan")
    if p and res["status"] in ("TRIGGERED", "ACTIVE"):
        print("  %s signal at %s: signal close %s, stop %s (risk Rs %s a share)%s" % (
            p["side"].upper(), p["signal_bar_end"], p["signal_close"], p["stop"], p["risk_per_share"],
            ", target %s" % p["target"] if "target" in p else ""))
        print("  Next: size it with entry = the current price: python3 trader-budget/size.py --symbol %s "
              "--entry %s --stop %s%s" % (res["symbol"], res["last_close"], p["stop"],
                                          " --target %s" % p["target"] if "target" in p else ""))
        print("  This only says the rule fired. It is not an order, and the risk check still decides.")


def main(argv=None):
    p = argparse.ArgumentParser(description="Tell me when my strategy's entry rule fires on a stock (notifies only).")
    p.add_argument("cmd", choices=("check", "watch"))
    p.add_argument("symbol")
    p.add_argument("--strategy", required=True)
    p.add_argument("--param", action="append", default=[], help="name=value")
    p.add_argument("--config", default="trader/config.json")
    p.add_argument("--session", default="trader/kite_session.json")
    p.add_argument("--holidays", default=None)
    p.add_argument("--delay", type=int, default=8, help="seconds to wait after a bar closes before asking Kite")
    p.add_argument("--now", help="ISO time, for testing")
    p.add_argument("--bars-file", help="JSON of 5-minute bars instead of Kite, for testing")
    a = p.parse_args(argv)
    symbol = a.symbol.upper()
    cfg = common.load_config(a.config)
    strat = load_strategy(a.strategy)
    params = dict(strat.META.get("params", {}))
    for kv in a.param:
        k, v = kv.split("=", 1)
        try:
            params[k] = json.loads(v)
        except ValueError:
            params[k] = v
    cal = market.load_calendar(a.holidays)
    try:
        client, token = None, None
        if not a.bars_file:
            client = data.client_from_session(a.session, market.to_ist(common.parse_now(a.now)).date().isoformat())
            tokens = client.equity_tokens("NSE")
            if symbol not in tokens:
                print("entry: %s is not an NSE equity symbol (no .NS suffix)" % symbol)
                return 1
            token = tokens[symbol]
        seen = None
        while True:
            now = common.parse_now(a.now)
            st = market.market_status(now, cal)
            if not st["trading_day"] or st["phase"] == "closed":
                print("Market is closed (%s). Nothing to watch." % (st.get("reason") or st["phase"]))
                return 0
            if a.bars_file:
                bars = data._rows_to_bars(common.read_json(a.bars_file))
            else:
                bars = fetch_bars(client, token, now)
            res = entrywatch.assess(symbol, bars, strat, params, cfg, now)
            key = (res["status"], res.get("last_bar_end"))
            if a.cmd == "check" or key != seen:
                show(res, a)
                seen = key
            if a.cmd == "check" or res["status"] in ("TRIGGERED", "INVALIDATED", "WINDOW CLOSED"):
                print("\a" if res["status"] == "TRIGGERED" else "", end="")
                return 0
            if a.now:
                return 0
            ist = market.to_ist(now)
            wait = market.BAR_MINUTES * 60 - (ist.minute % market.BAR_MINUTES) * 60 - ist.second + a.delay
            time.sleep(max(wait, 5))
    except (data.DataError, kite.KiteError) as e:
        print("entry: %s" % e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
