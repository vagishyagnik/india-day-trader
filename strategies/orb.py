META = {
    "name": "Opening range breakout",
    "hypothesis": "A close beyond the first-N-minute range with the day's momentum tends to continue for at least 2R before the afternoon.",
    "params": {"or_minutes": 15, "target_r": 2.0, "long_only": True},
}


def on_bar(ctx):
    p = ctx.params
    n = p["or_minutes"] // 5
    bars = ctx.bars
    if len(bars) <= n:
        return None
    rng = bars[:n]
    hi, lo = max(b["high"] for b in rng), min(b["low"] for b in rng)
    close = bars[-1]["close"]
    if close > hi:
        return {"action": "enter", "side": "buy", "stop": lo, "target_r": p["target_r"]}
    if close < lo and not p["long_only"]:
        return {"action": "enter", "side": "sell", "stop": hi, "target_r": p["target_r"]}
    return None
