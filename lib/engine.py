import collections
import datetime
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "trader-budget"))
import costs  # noqa: E402
import market  # noqa: E402
import size  # noqa: E402

BAR = datetime.timedelta(minutes=market.BAR_MINUTES)


class Ctx:
    def __init__(self, symbol, bars, params, prev_day):
        self.symbol, self.bars, self.params, self.prev_day = symbol, bars, params, prev_day

    @property
    def bar(self):
        return self.bars[-1]


def split_sessions(bars):
    days = collections.OrderedDict()
    for b in bars:
        days.setdefault(market.to_ist(b["time"]).date(), []).append(b)
    full, skipped = collections.OrderedDict(), 0
    for d, bs in days.items():
        if len(bs) == market.SESSION_BARS:
            full[d] = bs
        else:
            skipped += 1
    return full, skipped


def day_summary(bs):
    return {"open": bs[0]["open"], "high": max(b["high"] for b in bs),
            "low": min(b["low"] for b in bs), "close": bs[-1]["close"]}


def _t(bar):
    return market.to_ist(bar["time"]).time()


def _add(t, delta):
    return (datetime.datetime.combine(datetime.date(2000, 1, 1), t) + delta).time()


def run_day(symbol, bars, strategy, params, cfg, prev_day, slip_ticks=1, rates=None):
    flat = market.parse_hhmm(cfg["flat_by"])
    lo, hi = market.parse_hhmm(cfg["no_entries_before"]), market.parse_hhmm(cfg["no_entries_after"])
    tick = float(cfg["tick_size"]) * slip_ticks
    trades, pos, pending, day_net = [], None, None, 0.0

    def close_pos(price, bar, reason):
        nonlocal pos, day_net
        d = 1 if pos["side"] == "buy" else -1
        gross = round((price - pos["entry"]) * d * pos["qty"], 2)
        c = costs.round_trip(pos["side"], pos["qty"], pos["entry"], price, rates)
        trade = {"symbol": symbol, "side": pos["side"], "qty": pos["qty"], "entry": pos["entry"], "exit": price,
                 "entry_time": pos["time"], "exit_time": bar["time"], "reason": reason,
                 "gross": gross, "costs": c, "net": round(gross - c, 2)}
        trades.append(trade)
        day_net += trade["net"]
        pos = None

    for i, bar in enumerate(bars):
        t = _t(bar)
        if pending and pos is None:
            d = 1 if pending["side"] == "buy" else -1
            fill = round(bar["open"] + d * tick, 2)
            risk = (fill - pending["stop"]) * d
            if risk > 0:
                target = round(fill + d * risk * pending["target_r"], 2) if pending.get("target_r") else None
                try:
                    order, _ = size.size_order(symbol, fill, pending["stop"], target, cfg)
                except size.SizeError:
                    order = None
                if order:
                    pos = {"side": pending["side"], "qty": order["qty"], "entry": fill,
                           "stop": pending["stop"], "target": target, "time": bar["time"]}
            pending = None
        if pos:
            d = 1 if pos["side"] == "buy" else -1
            stop, target = pos["stop"], pos["target"]
            if t >= flat:
                close_pos(round(bar["open"] - d * tick, 2), bar, "flat_by")
            elif (bar["low"] <= stop) if d == 1 else (bar["high"] >= stop):
                px = min(stop, bar["open"]) if d == 1 else max(stop, bar["open"])
                close_pos(round(px - d * tick, 2), bar, "stop")
            elif target is not None and ((bar["high"] >= target) if d == 1 else (bar["low"] <= target)):
                close_pos(target, bar, "target")
            elif i == len(bars) - 1:
                close_pos(bar["close"], bar, "session_end")
        if pos is None and pending is None and i < len(bars) - 1:
            nxt = _add(t, BAR)
            capped = len(trades) >= cfg["max_trades_per_day"] or day_net <= -cfg["max_daily_loss_inr"]
            if not capped and lo <= nxt < hi and nxt < flat:
                sig = strategy.on_bar(Ctx(symbol, bars[:i + 1], params, prev_day))
                if sig and sig.get("action") == "enter" and sig.get("side") in ("buy", "sell"):
                    if sig["side"] == "sell" and not cfg["allow_short"]:
                        continue
                    pending = {"side": sig["side"], "stop": float(sig["stop"]), "target_r": sig.get("target_r")}
    return trades


def run(symbol_bars, strategy, params, cfg, slip_ticks=1, rates=None):
    trades, skipped_total, sessions = [], 0, 0
    for symbol, bars in symbol_bars.items():
        days, skipped = split_sessions(bars)
        skipped_total += skipped
        prev = None
        for d, bs in days.items():
            sessions += 1
            trades += run_day(symbol, bs, strategy, params, cfg, prev, slip_ticks, rates)
            prev = day_summary(bs)
    trades.sort(key=lambda x: x["entry_time"])
    return trades, {"sessions": sessions, "skipped_partial_sessions": skipped_total}


def metrics(trades):
    n = len(trades)
    if n == 0:
        return {"trades": 0}
    nets = [t["net"] for t in trades]
    wins, losses = [x for x in nets if x > 0], [x for x in nets if x <= 0]
    peak = cum = dd = 0.0
    for x in nets:
        cum += x
        peak = max(peak, cum)
        dd = max(dd, peak - cum)
    by_day = collections.defaultdict(float)
    for t in trades:
        by_day[market.to_ist(t["entry_time"]).date()] += t["net"]
    gross_profit = sum(t["gross"] for t in trades if t["gross"] > 0)
    return {
        "trades": n, "win_rate": round(len(wins) / n * 100, 1),
        "net": round(sum(nets), 2), "gross": round(sum(t["gross"] for t in trades), 2),
        "costs": round(sum(t["costs"] for t in trades), 2),
        "expectancy": round(sum(nets) / n, 2),
        "avg_win": round(sum(wins) / len(wins), 2) if wins else 0.0,
        "avg_loss": round(sum(losses) / len(losses), 2) if losses else 0.0,
        "profit_factor": round(sum(wins) / -sum(losses), 2) if losses and sum(losses) < 0 else None,
        "max_drawdown": round(dd, 2), "worst_day": round(min(by_day.values()), 2),
        "best_day": round(max(by_day.values()), 2), "cost_share_of_gross_profit": round(sum(t["costs"] for t in trades) / gross_profit * 100, 1) if gross_profit else None,
    }


def split_by_date(trades, frac):
    days = sorted({market.to_ist(t["entry_time"]).date() for t in trades})
    if len(days) < 2:
        return trades, []
    cut = days[max(1, min(len(days) - 1, int(len(days) * frac)))]
    ins = [t for t in trades if market.to_ist(t["entry_time"]).date() < cut]
    oos = [t for t in trades if market.to_ist(t["entry_time"]).date() >= cut]
    return ins, oos


def verdict(all_m, ins_m, oos_m, min_trades=30):
    notes, ok = [], True
    if all_m.get("trades", 0) < min_trades:
        notes.append("only %d trades: too few to conclude anything (want %d+)" % (all_m.get("trades", 0), min_trades))
        ok = False
    if oos_m.get("trades", 0) == 0:
        notes.append("no out-of-sample trades")
        ok = False
    else:
        if oos_m["expectancy"] <= 0:
            notes.append("out-of-sample expectancy is not positive (%.2f per trade)" % oos_m["expectancy"])
            ok = False
        if ins_m.get("trades") and ins_m["expectancy"] > 0 and oos_m["expectancy"] < 0.5 * ins_m["expectancy"]:
            notes.append("out-of-sample edge is less than half the in-sample edge: likely overfit")
            ok = False
    if all_m.get("cost_share_of_gross_profit") and all_m["cost_share_of_gross_profit"] > 40:
        notes.append("costs eat %.0f%% of gross profit: fragile to slippage" % all_m["cost_share_of_gross_profit"])
        ok = False
    if all_m.get("profit_factor") is not None and all_m["profit_factor"] < 1.2:
        notes.append("profit factor %.2f is under 1.2" % all_m["profit_factor"])
        ok = False
    return ("PASS" if ok else "NOT PROVEN"), notes
