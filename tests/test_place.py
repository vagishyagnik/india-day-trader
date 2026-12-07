import datetime
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
for sub in ("lib", "trader-budget", "trader-risk", "trader-place"):
    sys.path.insert(0, os.path.join(ROOT, sub))
import check  # noqa: E402
import common  # noqa: E402
import kite  # noqa: E402
import place  # noqa: E402
import size  # noqa: E402

IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
NOW = datetime.datetime(2026, 3, 2, 10, 30, tzinfo=IST).astimezone(datetime.timezone.utc)
CAL = {"holidays": {}, "special": {}, "years": [2026]}
STATE = {"date": "2026-03-02", "trades": 0, "realised_loss_inr": 0.0, "committed_inr": 0.0}


def good_order(cfg):
    o, _ = size.size_order("RELIANCE", "1000", "990", "1020", cfg)
    blocks, warns = check.check_order(o, cfg, dict(STATE), NOW, CAL)
    assert not blocks, blocks
    o["risk"] = {"result": "PASS", "reasons": [], "warnings": [], "fingerprint": common.fingerprint(o),
                 "checked_at": NOW.isoformat(), "date": "2026-03-02"}
    return o


class FakeKite:
    def __init__(self, history, place_error=None, stop_error=None):
        self.history, self.place_error, self.stop_error = history, place_error, stop_error
        self.placed, self.cancelled = [], []

    def place_order(self, params):
        if params["order_type"] == "SL-M" and self.stop_error:
            raise self.stop_error
        if params["order_type"] == "LIMIT" and self.place_error:
            raise self.place_error
        self.placed.append(params)
        return "OID%d" % len(self.placed)

    def order_history(self, oid):
        return self.history

    def cancel_order(self, oid):
        self.cancelled.append(oid)


class PlaceTest(unittest.TestCase):
    def setUp(self):
        self.cfg = common.load_config(None)
        self.order = good_order(self.cfg)
        self.d = tempfile.mkdtemp()
        self.sp = os.path.join(self.d, "state.json")
        self.pp = os.path.join(self.d, "placed.json")

    def live(self, client, confirm="yes", timeout_s=4):
        return place.live_place(self.order, client, self.cfg, dict(STATE), self.sp, {}, self.pp, NOW,
                                confirm=lambda _: confirm, sleep=lambda s: None, timeout_s=timeout_s)

    def test_preflight_passes_good_order(self):
        self.assertEqual(place.preflight(self.order, self.cfg, dict(STATE), NOW, CAL, {}), [])

    def test_preflight_blocks_edited_order(self):
        self.order["qty"] += 1
        self.assertTrue(any("changed after" in b for b in place.preflight(self.order, self.cfg, dict(STATE), NOW, CAL, {})))

    def test_preflight_blocks_missing_or_blocked_risk(self):
        del self.order["risk"]
        self.assertTrue(place.preflight(self.order, self.cfg, dict(STATE), NOW, CAL, {}))

    def test_preflight_blocks_stale_risk_date_and_duplicates(self):
        self.order["risk"]["date"] = "2026-03-01"
        b = place.preflight(self.order, self.cfg, dict(STATE), NOW, CAL, {})
        self.assertTrue(any("not today" in x for x in b))
        o = good_order(self.cfg)
        b = place.preflight(o, self.cfg, dict(STATE), NOW, CAL, {common.fingerprint(o): {"status": "paper"}})
        self.assertTrue(any("already sent" in x for x in b))

    def test_preflight_rechecks_live_rules(self):
        late = datetime.datetime(2026, 3, 2, 14, 50, tzinfo=IST).astimezone(datetime.timezone.utc)
        b = place.preflight(self.order, self.cfg, dict(STATE), late, CAL, {})
        self.assertTrue(any(x.startswith("now:") for x in b))

    def test_params(self):
        e = place.entry_params(self.order)
        self.assertEqual((e["transaction_type"], e["order_type"], e["product"], e["price"]), ("BUY", "LIMIT", "MIS", 1000.0))
        self.assertLessEqual(len(e["tag"]), 20)
        s = place.stop_params(self.order, 7)
        self.assertEqual((s["transaction_type"], s["order_type"], s["trigger_price"], s["quantity"]), ("SELL", "SL-M", 990.0, 7))
        self.assertLessEqual(len(s["tag"]), 20)

    def test_paper_sends_nothing_and_updates_state(self):
        log = os.path.join(self.d, "paper.json")
        st = dict(STATE)
        place.paper_place(self.order, st, self.sp, {}, self.pp, log, NOW)
        self.assertEqual(json.load(open(self.sp))["trades"], 1)
        self.assertEqual(len(json.load(open(log))["trades"]), 1)

    def test_live_requires_typed_yes(self):
        k = FakeKite([])
        self.assertEqual(self.live(k, confirm="y"), 1)
        self.assertEqual(k.placed, [])

    def test_live_fill_then_stop(self):
        qty = self.order["qty"]
        k = FakeKite([{"status": "COMPLETE", "filled_quantity": qty, "average_price": 1000.2}])
        self.assertEqual(self.live(k), 0)
        self.assertEqual([p["order_type"] for p in k.placed], ["LIMIT", "SL-M"])
        self.assertEqual(k.placed[1]["quantity"], qty)
        self.assertEqual(json.load(open(self.sp))["trades"], 1)
        self.assertEqual(json.load(open(self.pp))[common.fingerprint(self.order)]["status"], "filled+stop")

    def test_live_timeout_cancels_and_partial_gets_stop_for_filled_only(self):
        k = FakeKite([{"status": "OPEN", "filled_quantity": 3, "average_price": 1000.0}])
        self.assertEqual(self.live(k, timeout_s=2), 0)
        self.assertEqual(k.cancelled, ["OID1"])
        self.assertEqual(k.placed[1]["quantity"], 3)

    def test_live_unfilled_places_no_stop(self):
        k = FakeKite([{"status": "OPEN", "filled_quantity": 0}])
        self.assertEqual(self.live(k, timeout_s=2), 1)
        self.assertEqual(len(k.placed), 1)
        self.assertEqual(json.load(open(self.sp)) if os.path.exists(self.sp) else {}, {})

    def test_live_rejected(self):
        k = FakeKite([{"status": "REJECTED", "filled_quantity": 0, "status_message": "margin"}])
        self.assertEqual(self.live(k), 1)
        self.assertEqual(len(k.placed), 1)

    def test_live_stop_failure_is_loud(self):
        k = FakeKite([{"status": "COMPLETE", "filled_quantity": self.order["qty"], "average_price": 1000.0}],
                     stop_error=kite.KiteError("nope", status=400))
        self.assertEqual(self.live(k), 2)
        self.assertEqual(json.load(open(self.pp))[common.fingerprint(self.order)]["status"], "filled-NO-STOP")

    def test_live_rejection_clears_record_but_network_error_blocks_retry(self):
        self.assertEqual(self.live(FakeKite([], place_error=kite.KiteError("bad", status=400))), 1)
        self.assertEqual(json.load(open(self.pp)), {})
        self.assertEqual(self.live(FakeKite([], place_error=kite.KiteError("cannot reach Kite"))), 2)
        self.assertEqual(json.load(open(self.pp))[common.fingerprint(self.order)]["status"], "uncertain")


class KiteOrderTest(unittest.TestCase):
    def test_place_and_cancel_requests(self):
        calls = []

        def t(method, url, headers, data):
            calls.append((method, url, headers, data))
            return 200, json.dumps({"status": "success", "data": {"order_id": "123"}}).encode()
        k = kite.Kite("k", "t", t)
        self.assertEqual(k.place_order({"tradingsymbol": "X", "quantity": 1}), "123")
        self.assertEqual(calls[0][:2], ("POST", "https://api.kite.trade/orders/regular"))
        self.assertEqual(calls[0][2]["Content-Type"], "application/x-www-form-urlencoded")
        self.assertIn(b"tradingsymbol=X", calls[0][3])
        k.cancel_order("123")
        self.assertEqual(calls[1][:2], ("DELETE", "https://api.kite.trade/orders/regular/123"))


if __name__ == "__main__":
    unittest.main()
