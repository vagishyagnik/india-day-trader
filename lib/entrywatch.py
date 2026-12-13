import collections
import datetime

import engine
import market

BAR = datetime.timedelta(minutes=market.BAR_MINUTES)


def bar_end(bar):
    return bar["time"] + BAR


def assess(symbol, bars, strategy, params, cfg, now_utc):
    """Run the strategy on today's completed 5-minute bars and say where the setup stands."""
    today = market.to_ist(now_utc).date()
    by_day = collections.OrderedDict()
    for b in bars:
        by_day.setdefault(market.to_ist(b["time"]).date(), []).append(b)
    prev = None
    for d, bs in by_day.items():
        if d < today and len(bs) == market.SESSION_BARS:
            prev = engine.day_summary(bs)
    day_bars = [b for b in by_day.get(today, []) if bar_end(b) <= now_utc]
    out = {"symbol": symbol, "bars": len(day_bars), "warnings": []}
    if not day_bars:
        out.update(status="WAITING", detail="no completed 5-minute bar yet today")
        return out
    if market.to_ist(day_bars[0]["time"]).time() != market.OPEN:
        out["warnings"].append("today's first bar is not 09:15, so the opening range may be wrong")
    last = day_bars[-1]
    out.update(last_close=last["close"], last_bar_end=market.to_ist(bar_end(last)).strftime("%H:%M"))
    lag = now_utc - bar_end(last)
    ist_now = market.to_ist(now_utc).time()
    if market.OPEN < ist_now < market.CLOSE and lag > datetime.timedelta(minutes=10):
        out["warnings"].append("newest completed bar ended %d minutes ago: data may be lagging" % (lag.total_seconds() // 60))

    lo, hi = market.parse_hhmm(cfg["no_entries_before"]), market.parse_hhmm(cfg["no_entries_after"])
    flat = market.parse_hhmm(cfg["flat_by"])
    first = None
    for i, b in enumerate(day_bars):
        nxt = market.to_ist(bar_end(b)).time()
        if not (lo <= nxt < hi and nxt < flat):
            continue
        sig = strategy.on_bar(engine.Ctx(symbol, day_bars[:i + 1], params, prev))
        if sig and sig.get("action") == "enter" and sig.get("side") in ("buy", "sell"):
            if sig["side"] == "sell" and not cfg["allow_short"]:
                continue
            first = (i, sig)
            break
    if first is None:
        late = ist_now >= hi
        out.update(status="WINDOW CLOSED" if late else "NO SETUP",
                   detail=("past the %s entry cutoff with no setup" % cfg["no_entries_after"]) if late
                   else "the strategy's entry rule has not fired")
        return out
    i, sig = first
    b = day_bars[i]
    stop = float(sig["stop"])
    side = sig["side"]
    risk = abs(b["close"] - stop)
    plan = {"side": side, "signal_bar_end": market.to_ist(bar_end(b)).strftime("%H:%M"),
            "signal_close": b["close"], "stop": stop, "risk_per_share": round(risk, 2)}
    if sig.get("target_r"):
        plan["target"] = round(b["close"] + (1 if side == "buy" else -1) * risk * float(sig["target_r"]), 2)
    out["plan"] = plan
    broke = last["close"] <= stop if side == "buy" else last["close"] >= stop
    if broke:
        out.update(status="INVALIDATED", detail="price has already closed beyond the stop; do not enter")
    elif i == len(day_bars) - 1:
        out.update(status="TRIGGERED", detail="the entry rule fired on the bar that just closed")
    else:
        out.update(status="ACTIVE", detail="the rule fired earlier (%s); entering now means chasing: re-check the stop distance"
                   % plan["signal_bar_end"])
    return out
