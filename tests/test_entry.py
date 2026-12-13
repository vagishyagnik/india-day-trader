import datetime
import os
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
for sub in ("lib", "trader-budget", "strategies"):
    sys.path.insert(0, os.path.join(ROOT, sub))
import common  # noqa: E402
import entrywatch  # noqa: E402
import market  # noqa: E402
import orb  # noqa: E402

IST = market.IST
DAY = datetime.date(2026, 3, 3)
PREV = datetime.date(2026, 3, 2)


def bars_for(day, path):
    start = datetime.datetime.combine(day, market.OPEN, tzinfo=IST)
    return [{"time": start + datetime.timedelta(minutes=5 * i), "open": o, "high": h, "low": l, "close": c, "volume": 1}
            for i, (o, h, l, c) in enumerate(path)]


FLAT = (100.0, 100.5, 99.5, 100.0)
UP = (102.0, 103.0, 102.0, 102.5)
CFG = common.load_config(None)
PARAMS = dict(orb.META["params"])


def at(h, m):
    return datetime.datetime(DAY.year, DAY.month, DAY.day, h, m, tzinfo=IST).astimezone(datetime.timezone.utc)


def run(today_path, now, prev=True, cfg=CFG):
    bars = (bars_for(PREV, [FLAT] * 75) if prev else []) + bars_for(DAY, today_path)
    return entrywatch.assess("X", bars, orb, PARAMS, cfg, now)


class EntryTest(unittest.TestCase):
    def test_waiting_before_first_bar_closes(self):
        self.assertEqual(run([FLAT] * 3, at(9, 16))["status"], "WAITING")

    def test_no_setup_when_rule_has_not_fired(self):
        r = run([FLAT] * 6, at(9, 50))
        self.assertEqual(r["status"], "NO SETUP")
        self.assertEqual(r["last_bar_end"], "09:45")

    def test_triggered_when_signal_is_on_the_latest_bar(self):
        r = run([FLAT] * 3 + [UP], at(9, 36))
        self.assertEqual(r["status"], "TRIGGERED")
        self.assertEqual(r["plan"]["side"], "buy")
        self.assertEqual(r["plan"]["stop"], 99.5)
        self.assertEqual(r["plan"]["risk_per_share"], 3.0)
        self.assertEqual(r["plan"]["target"], round(102.5 + 3.0 * 2.0, 2))

    def test_forming_bar_is_ignored(self):
        self.assertEqual(run([FLAT] * 3 + [UP], at(9, 33))["status"], "NO SETUP")

    def test_active_means_chasing_not_fresh(self):
        r = run([FLAT] * 3 + [UP, UP, UP], at(9, 46))
        self.assertEqual(r["status"], "ACTIVE")
        self.assertEqual(r["plan"]["signal_bar_end"], "09:35")

    def test_invalidated_when_price_closes_below_stop(self):
        r = run([FLAT] * 3 + [UP, (99.0, 99.2, 98.0, 98.5)], at(9, 41))
        self.assertEqual(r["status"], "INVALIDATED")

    def test_window_closed_after_cutoff(self):
        r = run([FLAT] * 66, at(14, 46), cfg=dict(CFG, no_entries_after="14:45"))
        self.assertEqual(r["status"], "WINDOW CLOSED")

    def test_signal_outside_entry_window_is_not_counted(self):
        r = run([FLAT] * 3 + [UP], at(9, 36), cfg=dict(CFG, no_entries_before="10:00"))
        self.assertEqual(r["status"], "NO SETUP")

    def test_lagging_data_is_flagged(self):
        r = run([FLAT] * 4, at(10, 30))
        self.assertTrue(any("lagging" in w for w in r["warnings"]))


if __name__ == "__main__":
    unittest.main()
