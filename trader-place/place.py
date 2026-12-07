#!/usr/bin/env python3
import argparse
import datetime
import os
import sys
import time

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "lib"))
sys.path.insert(0, os.path.join(ROOT, "trader-risk"))
import common  # noqa: E402
import data  # noqa: E402
import kite  # noqa: E402
import market  # noqa: E402
import check  # noqa: E402

DONE = {"COMPLETE"}
DEAD = {"REJECTED", "CANCELLED"}
STOP_TYPE = "SL-M"


def preflight(order, cfg, state, now, cal, placed):
    blocks = []
    risk = order.get("risk")
    today = market.to_ist(now).date().isoformat()
    if not risk:
        blocks.append("no risk check on this order; run trader-risk first")
    else:
        if risk.get("result") != "PASS":
            blocks.append("the saved risk check is %s" % risk.get("result"))
        if risk.get("date") != today:
            blocks.append("the saved risk check is from %s, not today" % risk.get("date"))
        if risk.get("fingerprint") != common.fingerprint(order):
            blocks.append("the order was changed after its risk check; run trader-risk again")
    fresh, _ = check.check_order(order, cfg, state, now, cal)
    blocks += ["now: " + b for b in fresh]
    fp = common.fingerprint(order)
    if fp in placed:
        blocks.append("this exact order was already sent (%s); see `status`" % placed[fp].get("status"))
    if order["qty"] * order["entry"] > cfg["max_order_inr"] + 1e-9:
        blocks.append("order value is over max_order_inr")
    return blocks


def entry_params(order):
    return {"tradingsymbol": order["symbol"], "exchange": order.get("exchange", "NSE"),
            "transaction_type": order["side"].upper(), "order_type": "LIMIT",
            "quantity": order["qty"], "price": order["entry"], "product": order["product"],
            "validity": "DAY", "tag": "idt" + common.fingerprint(order)[:12]}


def stop_params(order, qty):
    opposite = "SELL" if order["side"] == "buy" else "BUY"
    return {"tradingsymbol": order["symbol"], "exchange": order.get("exchange", "NSE"),
            "transaction_type": opposite, "order_type": STOP_TYPE, "quantity": qty,
            "trigger_price": order["stop"], "product": order["product"], "validity": "DAY",
            "tag": "idtstop" + common.fingerprint(order)[:8]}


def record_fill(state_path, state, qty, price):
    state["trades"] += 1
    state["committed_inr"] = round(state["committed_inr"] + qty * price, 2)
    common.write_json(state_path, state)


def paper_place(order, state, state_path, placed, placed_path, log_path, now):
    fp = common.fingerprint(order)
    entries = common.read_json(log_path, {"trades": []})
    entries["trades"].append({"at": now.isoformat(), "symbol": order["symbol"], "side": order["side"],
                              "qty": order["qty"], "entry": order["entry"], "stop": order["stop"],
                              "target": order["target"]})
    common.write_json(log_path, entries)
    placed[fp] = {"status": "paper", "at": now.isoformat()}
    common.write_json(placed_path, placed)
    record_fill(state_path, state, order["qty"], order["entry"])
    print("PAPER: logged %s %d %s at %s, stop %s. Nothing was sent to Zerodha." % (
        order["side"].upper(), order["qty"], order["symbol"], order["entry"], order["stop"]))
    return 0


def live_place(order, client, cfg, state, state_path, placed, placed_path, now,
               confirm=input, sleep=time.sleep, timeout_s=None):
    fp = common.fingerprint(order)
    timeout_s = cfg.get("fill_timeout_s", 60) if timeout_s is None else timeout_s
    print("LIVE ORDER: %s %d %s, LIMIT %s, stop %s (SL-M), product %s. Max loss %s." % (
        order["side"].upper(), order["qty"], order["symbol"], order["entry"], order["stop"],
        order["product"], common.inr(order["max_loss_inr"])))
    if confirm("Type yes to send this REAL order to Zerodha: ").strip() != "yes":
        print("Not confirmed. Nothing sent.")
        return 1
    placed[fp] = {"status": "sending", "at": now.isoformat()}
    common.write_json(placed_path, placed)
    try:
        oid = client.place_order(entry_params(order))
    except kite.KiteError as e:
        if e.status is None:
            placed[fp]["status"] = "uncertain"
            common.write_json(placed_path, placed)
            print("UNCERTAIN: no clear answer from Kite (%s). The order may or may not exist. "
                  "Check the Kite app or run `status` before doing anything else." % e)
            return 2
        del placed[fp]
        common.write_json(placed_path, placed)
        print("Kite rejected the order: %s" % e)
        return 1
    placed[fp].update(status="sent", order_id=oid)
    common.write_json(placed_path, placed)
    print("Entry order sent: %s. Waiting up to %ss for the fill." % (oid, timeout_s))

    waited, last = 0, {}
    while True:
        hist = client.order_history(oid)
        last = hist[-1] if hist else {}
        if last.get("status") in DONE | DEAD or waited >= timeout_s:
            break
        sleep(2)
        waited += 2
    if last.get("status") not in DONE | DEAD:
        try:
            client.cancel_order(oid)
        except kite.KiteError as e:
            print("Could not cancel (it may have just filled): %s" % e)
        hist = client.order_history(oid)
        last = hist[-1] if hist else last
        print("Not filled in time; cancel requested.")
    filled = int(last.get("filled_quantity") or 0)
    if filled <= 0:
        placed[fp]["status"] = last.get("status", "unfilled")
        common.write_json(placed_path, placed)
        print("No shares filled (%s %s). No position, no stop needed." % (
            last.get("status"), last.get("status_message") or ""))
        return 1
    price = float(last.get("average_price") or order["entry"])
    record_fill(state_path, state, filled, price)
    print("FILLED %d of %d %s at %s." % (filled, order["qty"], order["symbol"], price))
    try:
        sid = client.place_order(stop_params(order, filled))
    except kite.KiteError as e:
        placed[fp]["status"] = "filled-NO-STOP"
        common.write_json(placed_path, placed)
        print("URGENT: you hold %d %s with NO stop-loss. Zerodha said: %s. "
              "Place the stop at %s in the Kite app NOW." % (filled, order["symbol"], e, order["stop"]))
        return 2
    placed[fp].update(status="filled+stop", stop_order_id=sid)
    common.write_json(placed_path, placed)
    print("Stop-loss placed: %s at trigger %s. Target %s and the %s exit are yours: "
          "alerts ring, you exit in the Kite app (cancel the stop when you do)." % (
              sid, order["stop"], order.get("target"), order["flat_by"]))
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description="Send one risk-checked order. Paper by default.")
    sub = p.add_subparsers(dest="cmd", required=True)
    pl = sub.add_parser("place")
    pl.add_argument("symbol")
    pl.add_argument("--live", action="store_true", help="really send to Zerodha (also needs paper:false)")
    sub.add_parser("status")
    ca = sub.add_parser("cancel")
    ca.add_argument("order_id")
    for sp in (pl, ca, sub.choices["status"]):
        sp.add_argument("--orders", default="trader/orders.json")
        sp.add_argument("--config", default="trader/config.json")
        sp.add_argument("--state", default="trader/state.json")
        sp.add_argument("--placed", default="trader/placed.json")
        sp.add_argument("--session", default="trader/kite_session.json")
        sp.add_argument("--holidays", default=None)
        sp.add_argument("--now", help="ISO time, for testing")
    a = p.parse_args(argv)
    try:
        return run(a)
    except (data.DataError, kite.KiteError) as e:
        print("place: %s" % e)
        return 1


def run(a):
    cfg = common.load_config(a.config)
    now = common.parse_now(a.now)
    today = market.to_ist(now).date().isoformat()

    if a.cmd in ("status", "cancel"):
        client = data.client_from_session(a.session, today)
        if a.cmd == "cancel":
            print("cancelled %s" % client.cancel_order(a.order_id))
            return 0
        for o in client.orders():
            print("%s %s %s %s qty %s filled %s: %s" % (o["order_id"], o["transaction_type"], o["tradingsymbol"],
                  o["order_type"], o["quantity"], o["filled_quantity"], o["status"]))
        return 0

    doc = common.read_json(a.orders)
    order = next((o for o in (doc or {}).get("orders", []) if o["symbol"] == a.symbol.upper()), None)
    if not order:
        print("place: no %s in %s" % (a.symbol.upper(), a.orders))
        return 1
    state = check.load_state(a.state, today)
    placed = common.read_json(a.placed, {}) or {}
    blocks = preflight(order, cfg, state, now, market.load_calendar(a.holidays), placed)
    if blocks:
        print("REFUSED:")
        for b in blocks:
            print("  - " + b)
        return 1
    if a.live and cfg["paper"]:
        print("REFUSED: --live given but config has paper: true. Only the user may change that.")
        return 1
    if a.live:
        client = data.client_from_session(a.session, today)
        return live_place(order, client, cfg, state, a.state, placed, a.placed, now)
    return paper_place(order, state, a.state, placed, a.placed, "trader/paper_trades.json", now)


if __name__ == "__main__":
    sys.exit(main())
