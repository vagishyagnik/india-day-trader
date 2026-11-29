RATES = {
    "brokerage_pct": 0.03,
    "brokerage_cap_inr": 20.0,
    "stt_sell_pct": 0.025,
    "txn_pct": 0.00307,
    "sebi_per_crore": 10.0,
    "stamp_buy_pct": 0.003,
    "gst_pct": 18.0,
}


def leg_cost(side, value, rates=None):
    r = dict(RATES, **(rates or {}))
    brokerage = min(value * r["brokerage_pct"] / 100, r["brokerage_cap_inr"])
    txn = value * r["txn_pct"] / 100
    sebi = value * r["sebi_per_crore"] / 1e7
    gst = (brokerage + txn + sebi) * r["gst_pct"] / 100
    stt = value * r["stt_sell_pct"] / 100 if side == "sell" else 0.0
    stamp = value * r["stamp_buy_pct"] / 100 if side == "buy" else 0.0
    return round(brokerage + txn + sebi + gst + stt + stamp, 2)


def round_trip(side, qty, entry, exit_, rates=None):
    buy_price, sell_price = (entry, exit_) if side == "buy" else (exit_, entry)
    return round(leg_cost("buy", buy_price * qty, rates) + leg_cost("sell", sell_price * qty, rates), 2)
