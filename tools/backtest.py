#!/usr/bin/env python3
import argparse
import datetime
import importlib.util
import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "lib"))
import common  # noqa: E402
import data  # noqa: E402
import engine  # noqa: E402
import market  # noqa: E402


def load_strategy(path):
    spec = importlib.util.spec_from_file_location("user_strategy", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if not hasattr(mod, "on_bar") or not hasattr(mod, "META"):
        raise SystemExit("%s must define META and on_bar(ctx); see strategies/TEMPLATE.py" % path)
    return mod


def show(title, m):
    if not m.get("trades"):
        print("  %s: no trades" % title)
        return
    pf = "n/a" if m["profit_factor"] is None else "%.2f" % m["profit_factor"]
    print("  %-14s %4d trades  win %5.1f%%  net %s  expectancy %s/trade  profit factor %s  max drawdown %s" % (
        title, m["trades"], m["win_rate"], common.inr(m["net"]), common.inr(m["expectancy"]), pf, common.inr(m["max_drawdown"])))


def parse_sweep(text):
    name, vals = text.split("=", 1)
    out = []
    for v in vals.split(","):
        try:
            out.append(int(v))
        except ValueError:
            try:
                out.append(float(v))
            except ValueError:
                out.append({"true": True, "false": False}.get(v.lower(), v))
    return name, out


def main(argv=None):
    p = argparse.ArgumentParser(description="Backtest a strategy file on NSE 5-minute bars with Zerodha costs.")
    p.add_argument("--strategy", required=True)
    p.add_argument("--symbols", required=True, help="NSE symbols, comma separated, no .NS (e.g. RELIANCE,INFY)")
    p.add_argument("--from", dest="start", required=True)
    p.add_argument("--to", dest="end", required=True)
    p.add_argument("--param", action="append", default=[], help="override a strategy parameter, name=value")
    p.add_argument("--sweep", help="try several values of one parameter, name=v1,v2,v3")
    p.add_argument("--split", type=float, default=0.7, help="share of days used as in-sample (rest is out-of-sample)")
    p.add_argument("--slippage-ticks", type=int, default=1)
    p.add_argument("--config", default="trader/config.json")
    p.add_argument("--data", help="folder of SYMBOL.json candle files instead of Kite")
    p.add_argument("--session", default="trader/kite_session.json")
    a = p.parse_args(argv)

    strat = load_strategy(a.strategy)
    cfg = common.load_config(a.config)
    symbols = [s.strip().upper() for s in a.symbols.split(",") if s.strip()]
    start, end = datetime.date.fromisoformat(a.start), datetime.date.fromisoformat(a.end)
    try:
        if a.data:
            bars = data.load_offline(a.data, symbols)
        else:
            today = market.to_ist(common.now_utc()).date().isoformat()
            bars = data.load_live(data.client_from_session(a.session, today), symbols, start, end, "trader/cache")
    except (data.DataError, __import__("kite").KiteError) as e:
        print("backtest: %s" % e)
        return 1

    params = dict(strat.META.get("params", {}))
    for kv in a.param:
        k, v = parse_sweep(kv)
        params[k] = v[0]
    print("Strategy: %s" % strat.META.get("name", a.strategy))
    print("Hypothesis: %s" % strat.META.get("hypothesis", "(none written)"))
    print("Symbols: %s   %s to %s   5-minute bars, 1 tick slippage each side, Zerodha intraday costs\n" % (", ".join(symbols), start, end))

    runs = [(None, params)]
    if a.sweep:
        name, vals = parse_sweep(a.sweep)
        runs = [("%s=%s" % (name, v), dict(params, **{name: v})) for v in vals]
    results = []
    for label, prm in runs:
        trades, info = engine.run(bars, strat, prm, cfg, a.slippage_ticks)
        ins, oos = engine.split_by_date(trades, a.split)
        am, im, om = engine.metrics(trades), engine.metrics(ins), engine.metrics(oos)
        results.append((label, am, im, om, info))
        if label:
            print("Parameters %s" % label)
        else:
            print("Parameters %s" % params)
        print("  sessions used %d, partial sessions skipped %d" % (info["sessions"], info["skipped_partial_sessions"]))
        show("all", am)
        show("in-sample", im)
        show("out-of-sample", om)
        if am.get("trades"):
            print("  costs %s, which is %s of gross profit; best day %s, worst day %s" % (
                common.inr(am["costs"]), "n/a" if am["cost_share_of_gross_profit"] is None else "%.0f%%" % am["cost_share_of_gross_profit"],
                common.inr(am["best_day"]), common.inr(am["worst_day"])))
        v, notes = engine.verdict(am, im, om)
        print("  VERDICT: %s" % v)
        for n in notes:
            print("    - " + n)
        print()
    if a.sweep:
        print("Sweep warning: picking the best of several tries is how overfitting happens. Trust a value only if its neighbours also work.")
    return 0 if all(r[1].get("trades") for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
