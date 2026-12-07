import csv
import datetime
import gzip
import hashlib
import io
import json
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://api.kite.trade"
LOGIN = "https://kite.zerodha.com/connect/login?v=3&api_key="
INTERVALS = ("minute", "3minute", "5minute", "10minute", "15minute", "30minute", "60minute", "day")
LTP_MAX = 1000


class KiteError(Exception):
    def __init__(self, message, error_type=None, status=None):
        super().__init__(message)
        self.error_type = error_type
        self.status = status


def urllib_transport(method, url, headers, data):
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except urllib.error.URLError as e:
        raise KiteError("cannot reach Kite: %s" % e.reason)


def checksum(api_key, request_token, api_secret):
    return hashlib.sha256((api_key + request_token + api_secret).encode()).hexdigest()


def exchange_token(api_key, api_secret, request_token, transport=urllib_transport):
    body = urllib.parse.urlencode({
        "api_key": api_key, "request_token": request_token,
        "checksum": checksum(api_key, request_token, api_secret)}).encode()
    status, raw = transport("POST", BASE + "/session/token", {"X-Kite-Version": "3"}, body)
    return _unwrap(status, raw)


def _unwrap(status, raw):
    try:
        doc = json.loads(raw.decode("utf-8"))
    except ValueError:
        raise KiteError("Kite returned a non-JSON answer (HTTP %s)" % status, status=status)
    if status != 200 or doc.get("status") != "success":
        raise KiteError(doc.get("message") or "HTTP %s" % status, doc.get("error_type"), status)
    return doc["data"]


def parse_candle(row):
    ts = datetime.datetime.strptime(row[0], "%Y-%m-%dT%H:%M:%S%z")
    return {"time": ts, "open": float(row[1]), "high": float(row[2]),
            "low": float(row[3]), "close": float(row[4]), "volume": int(row[5])}


def parse_instruments(raw):
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))


class Kite:
    def __init__(self, api_key, access_token, transport=urllib_transport):
        self.api_key = api_key
        self.access_token = access_token
        self.transport = transport

    def _headers(self):
        return {"X-Kite-Version": "3", "Authorization": "token %s:%s" % (self.api_key, self.access_token)}

    def _get(self, path, params=None):
        url = BASE + path + ("?" + urllib.parse.urlencode(params, doseq=True) if params else "")
        status, raw = self.transport("GET", url, self._headers(), None)
        return _unwrap(status, raw)

    def instruments(self, exchange="NSE"):
        status, raw = self.transport("GET", "%s/instruments/%s" % (BASE, exchange), self._headers(), None)
        if status != 200:
            _unwrap(status, raw)
        return parse_instruments(raw)

    def equity_tokens(self, exchange="NSE"):
        return {r["tradingsymbol"]: int(r["instrument_token"]) for r in self.instruments(exchange)
                if r.get("instrument_type") == "EQ" and r.get("segment") == exchange}

    def historical(self, token, interval, start, end):
        if interval not in INTERVALS:
            raise KiteError("interval %r is not one of %s" % (interval, ", ".join(INTERVALS)))
        fmt = "%Y-%m-%d %H:%M:%S"
        data = self._get("/instruments/historical/%d/%s" % (token, interval),
                         {"from": start.strftime(fmt), "to": end.strftime(fmt)})
        return [parse_candle(c) for c in data["candles"]]

    def ltp(self, symbols, exchange="NSE"):
        out = {}
        keys = ["%s:%s" % (exchange, s) for s in symbols]
        for i in range(0, len(keys), LTP_MAX):
            data = self._get("/quote/ltp", {"i": keys[i:i + LTP_MAX]})
            for k, v in data.items():
                out[k.split(":", 1)[1]] = v["last_price"]
        return out

    def _send(self, method, path, params):
        headers = dict(self._headers())
        headers["Content-Type"] = "application/x-www-form-urlencoded"
        body = urllib.parse.urlencode(params).encode() if params else None
        status, raw = self.transport(method, BASE + path, headers, body)
        return _unwrap(status, raw)

    def place_order(self, params, variety="regular"):
        return self._send("POST", "/orders/" + variety, params)["order_id"]

    def cancel_order(self, order_id, variety="regular"):
        return self._send("DELETE", "/orders/%s/%s" % (variety, order_id), None)["order_id"]

    def order_history(self, order_id):
        return self._get("/orders/" + str(order_id))

    def orders(self):
        return self._get("/orders")
