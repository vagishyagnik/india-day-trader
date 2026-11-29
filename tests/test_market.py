import datetime
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import market  # noqa: E402

UTC = datetime.timezone.utc
CAL = {"holidays": {"2026-01-26": "Republic Day"}, "special": {}, "years": [2026]}


def utc(y, mo, d, h, mi):
    return datetime.datetime(y, mo, d, h, mi, tzinfo=UTC)


class MarketTest(unittest.TestCase):
    def test_ist_offset_has_no_dst(self):
        self.assertEqual(market.to_ist(utc(2026, 7, 1, 0, 0)).strftime("%H:%M"), "05:30")
        self.assertEqual(market.to_ist(utc(2026, 12, 1, 0, 0)).strftime("%H:%M"), "05:30")

    def test_session_has_75_bars(self):
        bars = market.session_bar_starts(datetime.date(2026, 3, 2))
        self.assertEqual(len(bars), 75)
        self.assertEqual(bars[0].strftime("%H:%M"), "09:15")
        self.assertEqual(bars[-1].strftime("%H:%M"), "15:25")

    def test_open_and_close_edges(self):
        self.assertTrue(market.market_status(utc(2026, 3, 2, 3, 45), CAL)["open"])      # 09:15 IST Mon
        self.assertEqual(market.market_status(utc(2026, 3, 2, 3, 44), CAL)["phase"], "pre-open")
        self.assertFalse(market.market_status(utc(2026, 3, 2, 10, 0), CAL)["open"])     # 15:30 IST

    def test_weekend_and_holiday(self):
        self.assertFalse(market.market_status(utc(2026, 3, 7, 5, 0), CAL)["trading_day"])
        st = market.market_status(utc(2026, 1, 26, 5, 0), CAL)
        self.assertFalse(st["trading_day"])
        self.assertIn("Republic Day", st["reason"])

    def test_unknown_year_warns(self):
        st = market.market_status(utc(2027, 3, 1, 5, 0), CAL)
        self.assertFalse(st["calendar_known"])
        self.assertIn("warning", st)

    def test_parse_hhmm(self):
        self.assertEqual(market.parse_hhmm("15:15"), datetime.time(15, 15))
        with self.assertRaises(ValueError):
            market.parse_hhmm("3pm")


if __name__ == "__main__":
    unittest.main()
