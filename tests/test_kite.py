import datetime
import gzip
import json
import os
import sys
import unittest
import urllib.parse

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import kite  # noqa: E402

CSV = (b"instrument_token,exchange_token,tradingsymbol,name,last_price,expiry,strike,tick_size,lot_size,instrument_type,segment,exchange\n"
       b"738561,2885,RELIANCE,RELIANCE INDUSTRIES,0,,0,0.05,1,EQ,NSE,NSE\n"
       b"256265,1001,NIFTY 50,NIFTY 50,0,,0,0,0,EQ,INDICES,NSE\n"
       b"900,3,RELIANCE26MARFUT,RELIANCE,0,2026-03-26,0,0.05,500,FUT,NFO-FUT,NFO\n")


class Fake:
    def __init__(self, status, body):
        self.status, self.body, self.calls = status, body, []

    def __call__(self, method, url, headers, data):
        self.calls.append((method, url, headers, data))
        raw = self.body if isinstance(self.body, bytes) else json.dumps(self.body).encode()
        return self.status, raw


class KiteTest(unittest.TestCase):
    def test_checksum_is_sha256_of_concatenation(self):
        import hashlib
        self.assertEqual(kite.checksum("k", "r", "s"), hashlib.sha256(b"krs").hexdigest())

    def test_exchange_token_posts_form(self):
        f = Fake(200, {"status": "success", "data": {"access_token": "AT"}})
        self.assertEqual(kite.exchange_token("k", "s", "r", f)["access_token"], "AT")
        method, url, headers, data = f.calls[0]
        self.assertEqual((method, url), ("POST", "https://api.kite.trade/session/token"))
        self.assertEqual(urllib.parse.parse_qs(data.decode())["checksum"], [kite.checksum("k", "r", "s")])

    def test_headers_and_error(self):
        f = Fake(403, {"status": "error", "message": "Incorrect api_key or access_token.", "error_type": "TokenException"})
        with self.assertRaises(kite.KiteError) as cm:
            kite.Kite("k", "t", f).ltp(["INFY"])
        self.assertEqual(cm.exception.error_type, "TokenException")
        self.assertEqual(f.calls[0][2]["Authorization"], "token k:t")
        self.assertEqual(f.calls[0][2]["X-Kite-Version"], "3")

    def test_historical_parses_ist_candles(self):
        body = {"status": "success", "data": {"candles": [["2026-03-02T09:15:00+0530", 100, 101, 99, 100.5, 1234]]}}
        f = Fake(200, body)
        bars = kite.Kite("k", "t", f).historical(738561, "5minute",
                                                 datetime.datetime(2026, 3, 2, 9, 15), datetime.datetime(2026, 3, 2, 15, 30))
        self.assertEqual(bars[0]["close"], 100.5)
        self.assertEqual(bars[0]["time"].utcoffset(), datetime.timedelta(hours=5, minutes=30))
        self.assertIn("/instruments/historical/738561/5minute", f.calls[0][1])
        self.assertIn("from=2026-03-02+09%3A15%3A00", f.calls[0][1])

    def test_bad_interval(self):
        with self.assertRaises(kite.KiteError):
            kite.Kite("k", "t", Fake(200, {})).historical(1, "7minute", datetime.datetime.now(), datetime.datetime.now())

    def test_equity_tokens_gzip_and_filter(self):
        k = kite.Kite("k", "t", Fake(200, gzip.compress(CSV)))
        self.assertEqual(k.equity_tokens(), {"RELIANCE": 738561})

    def test_ltp_strips_exchange_and_chunks(self):
        f = Fake(200, {"status": "success", "data": {"NSE:INFY": {"instrument_token": 1, "last_price": 1500.5}}})
        self.assertEqual(kite.Kite("k", "t", f).ltp(["INFY"]), {"INFY": 1500.5})
        many = ["S%d" % i for i in range(1001)]
        f2 = Fake(200, {"status": "success", "data": {}})
        kite.Kite("k", "t", f2).ltp(many)
        self.assertEqual(len(f2.calls), 2)


if __name__ == "__main__":
    unittest.main()
