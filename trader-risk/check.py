#!/usr/bin/env python3
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import common  # noqa: E402
import market  # noqa: E402


def check_order(order, cfg, state, now_utc, cal):
    blocks, warns = [], []
    st = market.market_status(now_utc, cal)
    t = market.to_ist(now_utc).time()
    sym = order["symbol"].upper()

    if sym in {s.upper() for s in cfg["blocked"]}:
        blocks.append("%s is on your blocked list" % sym)
    if not st["trading_day"]:
        blocks.append("market closed: %s" % st["reason"])
    elif not st["open"]:
        blocks.append("market is %s (%s IST)" % (st["phase"], st["now_ist"]))
    else:
        if t < market.parse_hhmm(cfg["no_entries_before"]):
            blocks.append("before no_entries_before %s IST" % cfg["no_entries_before"])
        if t >= market.parse_hhmm(cfg["no_entries_after"]):
            blocks.append("after no_entries_after %s IST" % cfg["no_entries_after"])
    if "warning" in st:
        warns.append(st["warning"])

    flat = market.parse_hhmm(order.get("flat_by") or cfg["flat_by"])
    if flat > market.CLOSE:
        blocks.append("flat_by %s is after the %s close" % (flat.strftime("%H:%M"), market.CLOSE.strftime("%H:%M")))
    elif st["open"] and t >= flat:
        blocks.append("flat_by %s IST has already passed" % flat.strftime("%H:%M"))

    stop, entry, target = order.get("stop"), order.get("entry"), order.get("target")
    if stop is None:
        if cfg["require_stop"]:
            blocks.append("no stop-loss on the order")
    else:
        wrong = stop >= entry if order["side"] == "buy" else stop <= entry
        if wrong:
            blocks.append("stop %s is on the wrong side of entry %s for a %s" % (stop, entry, order["side"]))
    if order["side"] == "sell" and not cfg["allow_short"]:
        blocks.append("short selling is off (allow_short is false)")
    if target is not None and stop is not None and entry != stop:
        rr = abs(target - entry) / abs(entry - stop)
        if rr < cfg["min_reward_risk"]:
            blocks.append("reward/risk %.2f is under min_reward_risk %s" % (rr, cfg["min_reward_risk"]))

    if order["max_loss_inr"] > cfg["max_loss_per_trade_inr"] + 1e-9:
        blocks.append("max loss %s exceeds the per-trade limit %s" % (
            common.inr(order["max_loss_inr"]), common.inr(cfg["max_loss_per_trade_inr"])))
    if state["realised_loss_inr"] + order["max_loss_inr"] > cfg["max_daily_loss_inr"] + 1e-9:
        blocks.append("today's loss %s plus this order's max loss %s would pass the daily limit %s" % (
            common.inr(state["realised_loss_inr"]), common.inr(order["max_loss_inr"]), common.inr(cfg["max_daily_loss_inr"])))
    if state["trades"] >= cfg["max_trades_per_day"]:
        blocks.append("already %d trades today (limit %d)" % (state["trades"], cfg["max_trades_per_day"]))
    room = cfg["budget_inr"] * (1 - cfg["cash_buffer_pct"] / 100.0) - state["committed_inr"]
    if order["cost_inr"] > room + 1e-9:
        blocks.append("cost %s is more than the %s of cash left after the buffer" % (common.inr(order["cost_inr"]), common.inr(room)))
    if not cfg["paper"]:
        warns.append("LIVE mode: paper is false")
    return blocks, warns


def load_state(path, today):
    st = common.read_json(path, {}) or {}
    if st.get("date") != today:
        return {"date": today, "trades": 0, "realised_loss_inr": 0.0, "committed_inr": 0.0}
    return {"date": today, "trades": st.get("trades", 0),
            "realised_loss_inr": st.get("realised_loss_inr", 0.0), "committed_inr": st.get("committed_inr", 0.0)}


def main(argv=None):
    p = argparse.ArgumentParser(description="Check sized orders against your rules: PASS or BLOCK.")
    p.add_argument("--orders", default="trader/orders.json")
    p.add_argument("--config", default="trader/config.json")
    p.add_argument("--state", default="trader/state.json")
    p.add_argument("--holidays", default=None)
    p.add_argument("--now", help="ISO time, for testing")
    a = p.parse_args(argv)
    doc = common.read_json(a.orders)
    if not doc or not doc.get("orders"):
        print("risk: no orders in %s; run trader-budget first" % a.orders)
        return 1
    cfg = common.load_config(a.config)
    now = common.parse_now(a.now)
    today = market.to_ist(now).date().isoformat()
    state = load_state(a.state, today)
    cal = market.load_calendar(a.holidays)
    any_block = False
    for i, order in enumerate(doc["orders"], 1):
        blocks, warns = check_order(order, cfg, state, now, cal)
        order["risk"] = {"result": "BLOCK" if blocks else "PASS", "reasons": blocks, "warnings": warns,
                         "fingerprint": common.fingerprint(order), "checked_at": now.isoformat(), "date": today}
        any_block = any_block or bool(blocks)
        print("%d. %s %d %s: %s" % (i, order["side"].upper(), order["qty"], order["symbol"], order["risk"]["result"]))
        for r in blocks:
            print("   BLOCK: " + r)
        for w in warns:
            print("   note: " + w)
    common.write_json(a.orders, doc)
    return 1 if any_block else 0


if __name__ == "__main__":
    sys.exit(main())
