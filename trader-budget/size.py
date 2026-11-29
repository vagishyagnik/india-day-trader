#!/usr/bin/env python3
import argparse
import os
import sys
from decimal import Decimal, ROUND_FLOOR

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import common  # noqa: E402


class SizeError(Exception):
    pass


def floor_div(amount, per):
    return int((amount / per).to_integral_value(rounding=ROUND_FLOOR))


def size_order(symbol, entry, stop, target, cfg, cash=None):
    entry, stop = common.dec(entry), common.dec(stop)
    if entry <= 0 or stop <= 0:
        raise SizeError("entry and stop must be positive prices")
    if entry == stop:
        raise SizeError("stop equals entry: there is no risk distance to size from")
    side = "buy" if stop < entry else "sell"
    if side == "sell" and not cfg["allow_short"]:
        raise SizeError("stop is above entry, which is a short; allow_short is false")
    risk = abs(entry - stop)

    budget = common.dec(cfg["budget_inr"])
    available = common.dec(cash) if cash is not None else budget * (1 - common.dec(cfg["cash_buffer_pct"]) / 100)
    limits = [
        ("max loss", floor_div(common.dec(cfg["max_loss_per_trade_inr"]), risk)),
        ("position cap", floor_div(budget * common.dec(cfg["max_position_pct"]) / 100, entry)),
        ("max order", floor_div(common.dec(cfg["max_order_inr"]), entry)),
        ("cash", floor_div(available, entry)),
    ]
    bound_by, qty = min(limits, key=lambda kv: kv[1])
    warnings = []
    tick = common.dec(cfg["tick_size"])
    for name, price in (("entry", entry), ("stop", stop), ("target", common.dec(target) if target else None)):
        if price is not None and price % tick != 0:
            warnings.append("%s %s is not a multiple of the %s tick" % (name, price, tick))

    cost = entry * qty
    if qty < 1:
        raise SizeError("not even one share fits: %s" % ", ".join("%s allows %d" % kv for kv in limits))
    if cost < common.dec(cfg["min_order_inr"]):
        raise SizeError("order of %s is under the %s minimum" % (common.inr(cost), common.inr(cfg["min_order_inr"])))

    order = {
        "symbol": symbol.upper(),
        "exchange": "NSE",
        "side": side,
        "qty": qty,
        "entry": float(entry),
        "stop": float(stop),
        "target": float(target) if target else None,
        "product": cfg["product"],
        "flat_by": cfg["flat_by"],
        "cost_inr": float(cost),
        "max_loss_inr": float(risk * qty),
        "bound_by": bound_by,
        "limits": [{"name": n, "qty": q} for n, q in limits],
    }
    return order, warnings


def main(argv=None):
    p = argparse.ArgumentParser(description="Size one NSE intraday order in whole shares.")
    p.add_argument("--symbol", required=True)
    p.add_argument("--entry", required=True)
    p.add_argument("--stop", required=True)
    p.add_argument("--target")
    p.add_argument("--cash", help="cash available now, instead of budget minus buffer")
    p.add_argument("--config", default="trader/config.json")
    p.add_argument("--out", default="trader/orders.json")
    a = p.parse_args(argv)
    cfg = common.load_config(a.config)
    try:
        order, warnings = size_order(a.symbol, a.entry, a.stop, a.target, cfg, a.cash)
    except (SizeError, ArithmeticError) as e:
        print("size: %s" % e)
        return 1
    doc = common.read_json(a.out, {"orders": []})
    doc["orders"] = [o for o in doc["orders"] if o["symbol"] != order["symbol"]] + [order]
    common.write_json(a.out, doc)
    print("%s %d %s at %s, stop %s: cost %s, max loss %s, limited by %s." % (
        order["side"].upper(), order["qty"], order["symbol"], order["entry"], order["stop"],
        common.inr(order["cost_inr"]), common.inr(order["max_loss_inr"]), order["bound_by"]))
    for w in warnings:
        print("warning: " + w)
    print("Written to %s. Next: trader-risk." % a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
