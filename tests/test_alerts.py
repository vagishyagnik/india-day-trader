import datetime
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import alerts  # noqa: E402
import common  # noqa: E402

CAL = {"holidays": {"2026-03-04": "Holi"}, "special": {}, "years": [2026]}
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))


def at(h, m, day=(2026, 3, 2)):
    return datetime.datetime(*day, h, m, tzinfo=IST).astimezone(datetime.timezone.utc)


ORDER = {"symbol": "INFY", "side": "buy", "stop": 1490.0, "target": 1520.0, "flat_by": "15:15",
         "risk": {"result": "PASS"}}


class AlertsTest(unittest.TestCase):
    def test_rules_from_pass_orders_only(self):
        cfg = common.load_config(None)
        rules = alerts.rules_from_orders([ORDER, dict(ORDER, symbol="TCS", risk={"result": "BLOCK"})], cfg)
        self.assertEqual({r["id"] for r in rules}, {"INFY-stop", "INFY-target", "INFY-flat"})

    def test_stop_and_target_rings(self):
        rules = alerts.rules_from_orders([ORDER], common.load_config(None))
        self.assertEqual([r["id"] for r in alerts.evaluate(rules, {"INFY": 1489.5}, at(11, 0), CAL, set())], ["INFY-stop"])
        self.assertEqual([r["id"] for r in alerts.evaluate(rules, {"INFY": 1521.0}, at(11, 0), CAL, set())], ["INFY-target"])
        self.assertEqual(alerts.evaluate(rules, {"INFY": 1500.0}, at(11, 0), CAL, set()), [])

    def test_short_directions_flip(self):
        rules = alerts.rules_from_orders([dict(ORDER, side="sell", stop=1510.0, target=1480.0)], common.load_config(None))
        self.assertEqual(alerts.evaluate(rules, {"INFY": 1511.0}, at(11, 0), CAL, set())[0]["id"], "INFY-stop")

    def test_fires_once(self):
        rules = alerts.rules_from_orders([ORDER], common.load_config(None))
        self.assertEqual(alerts.evaluate(rules, {"INFY": 1489.0}, at(11, 0), CAL, {"INFY-stop"}), [])

    def test_flat_time_window(self):
        rules = alerts.rules_from_orders([ORDER], common.load_config(None))
        self.assertEqual(alerts.evaluate(rules, {}, at(15, 14), CAL, set()), [])
        self.assertEqual(alerts.evaluate(rules, {}, at(15, 16), CAL, set())[0]["id"], "INFY-flat")
        self.assertEqual(alerts.evaluate(rules, {}, at(15, 31), CAL, set()), [])

    def test_silent_on_holiday_and_missing_quote(self):
        rules = alerts.rules_from_orders([ORDER], common.load_config(None))
        self.assertEqual(alerts.evaluate(rules, {"INFY": 1400.0}, at(11, 0, (2026, 3, 4)), CAL, set()), [])
        self.assertEqual(alerts.evaluate(rules, {}, at(11, 0), CAL, set()), [])


if __name__ == "__main__":
    unittest.main()
