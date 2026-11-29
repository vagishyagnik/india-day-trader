import datetime

import market

TIME_WINDOW = datetime.timedelta(minutes=30)


def rules_from_orders(orders, cfg):
    rules = []
    for o in orders:
        if (o.get("risk") or {}).get("result") != "PASS":
            continue
        sym, buy = o["symbol"], o["side"] == "buy"
        rules.append({"id": "%s-stop" % sym, "type": "price", "symbol": sym, "op": "below" if buy else "above",
                      "level": o["stop"], "note": "STOP level reached for %s: exit now" % sym})
        if o.get("target"):
            rules.append({"id": "%s-target" % sym, "type": "price", "symbol": sym, "op": "above" if buy else "below",
                          "level": o["target"], "note": "TARGET reached for %s: take profit" % sym})
        rules.append({"id": "%s-flat" % sym, "type": "time", "at": o.get("flat_by") or cfg["flat_by"],
                      "note": "flat-by time: close %s now, no overnight positions" % sym})
    return rules


def _time_due(rule, local):
    at = market.parse_hhmm(rule["at"])
    start = datetime.datetime.combine(local.date(), at, tzinfo=market.IST)
    return start <= local < min(start + TIME_WINDOW, datetime.datetime.combine(local.date(), market.CLOSE, tzinfo=market.IST))


def evaluate(rules, quotes, now_utc, cal, fired):
    local = market.to_ist(now_utc)
    trading, _, _ = market.is_trading_day(local.date(), cal)
    rings = []
    for r in rules:
        if r["id"] in fired:
            continue
        if r["type"] == "price":
            px = quotes.get(r["symbol"])
            if px is None or not trading:
                continue
            hit = px >= r["level"] if r["op"] == "above" else px <= r["level"]
            if hit:
                side = "at or above" if r["op"] == "above" else "at or below"
                msg = "%s is %s, %s %s." % (r["symbol"], px, side, r["level"])
                rings.append({"id": r["id"], "message": (msg + " " + r.get("note", "")).strip()})
        elif r["type"] == "time" and trading and _time_due(r, local):
            rings.append({"id": r["id"], "message": "%s IST: %s" % (local.strftime("%H:%M"), r.get("note", r["at"]))})
    return rings
