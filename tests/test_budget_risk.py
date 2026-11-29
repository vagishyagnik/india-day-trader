import datetime
import os
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
for sub in ("lib", "trader-budget", "trader-risk"):
    sys.path.insert(0, os.path.join(ROOT, sub))
import check  # noqa: E402
import common  # noqa: E402
import size  # noqa: E402

UTC = datetime.timezone.utc
CAL = {"holidays": {"2026-03-04": "Holi"}, "special": {}, "years": [2026]}
STATE = {"date": "2026-03-02", "trades": 0, "realised_loss_inr": 0.0, "committed_inr": 0.0}


def at_ist(h, m, day=(2026, 3, 2)):
    ist = datetime.datetime(*day, h, m, tzinfo=market_ist())
    return ist.astimezone(UTC)


def market_ist():
    return datetime.timezone(datetime.timedelta(hours=5, minutes=30))


def cfg(**kw):
    c = common.load_config(None)
    c.update(kw)
    return c


class SizeTest(unittest.TestCase):
    def test_max_loss_binds(self):
        o, _ = size.size_order("reliance", 200, 190, 230, cfg())
        self.assertEqual((o["symbol"], o["qty"], o["bound_by"], o["max_loss_inr"]), ("RELIANCE", 100, "max loss", 1000.0))

    def test_position_cap_binds_first(self):
        o, _ = size.size_order("X", 1000, 990, None, cfg())
        self.assertEqual((o["qty"], o["bound_by"]), (75, "position cap"))

    def test_position_cap_binds(self):
        o, _ = size.size_order("X", 1000, 990, None, cfg(max_order_inr=30000))
        self.assertEqual((o["qty"], o["bound_by"]), (30, "max order"))

    def test_short_rejected_by_default(self):
        with self.assertRaises(size.SizeError):
            size.size_order("X", 100, 105, None, cfg())

    def test_unaffordable(self):
        with self.assertRaises(size.SizeError):
            size.size_order("MRF", 130000, 129000, None, cfg())

    def test_tick_warning(self):
        _, w = size.size_order("X", 100.03, 99.5, None, cfg())
        self.assertTrue(any("tick" in x for x in w))


class RiskTest(unittest.TestCase):
    def order(self, **kw):
        o, _ = size.size_order("INFY", 1500, 1490, 1520, cfg())
        o.update(kw)
        return o

    def run_check(self, o, now, state=STATE, **c):
        return check.check_order(o, cfg(**c), state, now, CAL)

    def test_pass_midmorning(self):
        blocks, _ = self.run_check(self.order(), at_ist(10, 30))
        self.assertEqual(blocks, [])

    def test_before_window_and_after_window(self):
        self.assertTrue(self.run_check(self.order(), at_ist(9, 20))[0])
        self.assertTrue(self.run_check(self.order(), at_ist(14, 45))[0])

    def test_holiday_weekend_closed(self):
        self.assertTrue(self.run_check(self.order(), at_ist(10, 30, (2026, 3, 4)))[0])
        self.assertTrue(self.run_check(self.order(), at_ist(10, 30, (2026, 3, 7)))[0])
        self.assertTrue(self.run_check(self.order(), at_ist(16, 0))[0])

    def test_daily_loss_and_trade_count(self):
        s = dict(STATE, realised_loss_inr=2600.0)
        self.assertTrue(any("daily limit" in b for b in self.run_check(self.order(), at_ist(10, 30), s)[0]))
        s = dict(STATE, trades=2)
        self.assertTrue(any("trades today" in b for b in self.run_check(self.order(), at_ist(10, 30), s)[0]))

    def test_wrong_side_stop_and_low_reward(self):
        self.assertTrue(any("wrong side" in b for b in self.run_check(self.order(stop=1510.0), at_ist(10, 30))[0]))
        self.assertTrue(any("reward/risk" in b for b in self.run_check(self.order(target=1505.0), at_ist(10, 30))[0]))

    def test_blocked_symbol_and_flat_by_after_close(self):
        self.assertTrue(self.run_check(self.order(), at_ist(10, 30), blocked=["infy"])[0])
        self.assertTrue(self.run_check(self.order(flat_by="15:45"), at_ist(10, 30))[0])

    def test_fingerprint_changes_with_qty(self):
        a, b = self.order(), self.order(qty=1)
        self.assertNotEqual(common.fingerprint(a), common.fingerprint(b))

    def test_unknown_year_is_warning_not_block(self):
        _, warns = check.check_order(self.order(), cfg(), STATE, at_ist(10, 30, (2027, 3, 1)), CAL)
        self.assertTrue(warns)


if __name__ == "__main__":
    unittest.main()
