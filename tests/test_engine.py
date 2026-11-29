import datetime
import os
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
for sub in ("lib", "trader-budget", "strategies"):
    sys.path.insert(0, os.path.join(ROOT, sub))
import common  # noqa: E402
import costs  # noqa: E402
import engine  # noqa: E402
import market  # noqa: E402
import orb  # noqa: E402

IST = market.IST


def session(day, path):
    """path: list of 75 (open, high, low, close) tuples."""
    start = datetime.datetime.combine(day, market.OPEN, tzinfo=IST)
    return [{"time": start + datetime.timedelta(minutes=5 * i), "open": o, "high": h, "low": l, "close": c, "volume": 1000}
            for i, (o, h, l, c) in enumerate(path)]


def flat_path(price=100.0):
    return [(price, price + 0.5, price - 0.5, price)] * 75


def cfg(**kw):
    c = common.load_config(None)
    c.update(kw)
    return c


def breakout_path(after):
    path = flat_path()
    path[3] = (100.0, 102.0, 100.0, 102.0)
    path[4:] = [(102.5, 103.0, 102.2, 102.8)] * 71
    path[4:4 + len(after)] = after
    return path


class CostTest(unittest.TestCase):
    def test_known_legs(self):
        self.assertEqual(costs.leg_cost("buy", 100000), 30.34)
        self.assertEqual(costs.leg_cost("sell", 100000), 52.34)

    def test_brokerage_percent_below_cap(self):
        self.assertAlmostEqual(costs.leg_cost("buy", 10000), round(3 + 0.307 + 0.01 + (3 + 0.307 + 0.01) * 0.18 + 0.3, 2), places=2)


class EngineTest(unittest.TestCase):
    D = datetime.date(2026, 3, 2)

    def run_orb(self, path, **c):
        bars = {"TEST": session(self.D, path)}
        return engine.run(bars, orb, dict(orb.META["params"]), cfg(**c), slip_ticks=0)

    def test_entry_is_next_bar_open_and_target_hit(self):
        after = [(102.5, 103.0, 102.2, 102.8), (102.8, 110.0, 102.5, 109.0)]
        trades, _ = self.run_orb(breakout_path(after), max_trades_per_day=1)
        self.assertEqual(len(trades), 1)
        t = trades[0]
        self.assertEqual((t["entry"], t["reason"]), (102.5, "target"))
        self.assertAlmostEqual(t["exit"], 102.5 + 2 * (102.5 - 99.5), places=2)

    def test_stop_hit_first_when_both_in_one_bar(self):
        after = [(102.5, 120.0, 90.0, 100.0)]
        trades, _ = self.run_orb(breakout_path(after))
        self.assertEqual(trades[0]["reason"], "stop")
        self.assertLess(trades[0]["net"], 0)

    def test_flat_by_exit(self):
        trades, _ = self.run_orb(breakout_path([(102.5, 103.0, 102.2, 102.8)]))
        self.assertEqual(trades[0]["reason"], "flat_by")
        self.assertEqual(market.to_ist(trades[0]["exit_time"]).strftime("%H:%M"), "15:15")

    def test_no_signal_no_trades(self):
        trades, _ = self.run_orb(flat_path())
        self.assertEqual(trades, [])

    def test_daily_trade_cap(self):
        path = breakout_path([(102.5, 102.6, 99.0, 99.5)] + [(99.5, 102.5, 99.5, 102.5)] * 30)
        trades, _ = self.run_orb(path, max_trades_per_day=1)
        self.assertEqual(len(trades), 1)

    def test_partial_sessions_skipped(self):
        bars = {"TEST": session(self.D, flat_path())[:40]}
        trades, info = engine.run(bars, orb, orb.META["params"], cfg())
        self.assertEqual((trades, info["skipped_partial_sessions"]), ([], 1))

    def test_metrics_and_verdict(self):
        m = engine.metrics([{"net": 100.0, "gross": 120.0, "costs": 20.0, "entry_time": datetime.datetime(2026, 3, 2, tzinfo=IST)},
                            {"net": -50.0, "gross": -30.0, "costs": 20.0, "entry_time": datetime.datetime(2026, 3, 3, tzinfo=IST)}])
        self.assertEqual((m["trades"], m["net"], m["profit_factor"]), (2, 50.0, 2.0))
        v, notes = engine.verdict(m, m, m)
        self.assertEqual(v, "NOT PROVEN")
        self.assertTrue(any("too few" in n for n in notes))

    def test_verdict_flags_overfit(self):
        good = {"trades": 40, "expectancy": 50.0, "profit_factor": 2.0, "cost_share_of_gross_profit": 10.0}
        weak = {"trades": 20, "expectancy": 5.0}
        v, notes = engine.verdict(good, good, weak)
        self.assertEqual(v, "NOT PROVEN")
        self.assertTrue(any("overfit" in n for n in notes))


if __name__ == "__main__":
    unittest.main()
