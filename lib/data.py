import datetime
import json
import os
import time

import common
import kite
import market

CHUNK_DAYS = 60
PAUSE = 0.4


class DataError(Exception):
    pass


def _rows_to_bars(rows):
    return [kite.parse_candle(r) for r in rows]


def load_offline(data_dir, symbols):
    out = {}
    for s in symbols:
        path = os.path.join(data_dir, s + ".json")
        rows = common.read_json(path)
        if rows is None:
            raise DataError("no file %s" % path)
        out[s] = _rows_to_bars(rows)
    return out


def client_from_session(path, today):
    sess = common.read_json(path)
    if not sess:
        raise DataError("no Kite session: run python3 tools/kite_login.py first")
    if sess.get("date") != today:
        raise DataError("Kite session is from %s: tokens expire around 6 AM IST, run tools/kite_login.py again" % sess.get("date"))
    return kite.Kite(sess["api_key"], sess["access_token"])


def load_live(client, symbols, start, end, cache_dir, sleep=time.sleep):
    tokens = None
    out = {}
    for s in symbols:
        cache = os.path.join(cache_dir, "%s_%s_%s_5minute.json" % (s, start.isoformat(), end.isoformat()))
        rows = common.read_json(cache)
        if rows is None:
            if tokens is None:
                tokens = client.equity_tokens("NSE")
            if s not in tokens:
                raise DataError("%s is not an NSE equity symbol (check spelling, no .NS suffix)" % s)
            rows, d = [], start
            while d <= end:
                e = min(d + datetime.timedelta(days=CHUNK_DAYS - 1), end)
                bars = client.historical(tokens[s], "5minute",
                                         datetime.datetime.combine(d, market.OPEN),
                                         datetime.datetime.combine(e, market.CLOSE))
                rows += [[b["time"].strftime("%Y-%m-%dT%H:%M:%S%z"), b["open"], b["high"], b["low"], b["close"], b["volume"]]
                         for b in bars]
                d = e + datetime.timedelta(days=1)
                sleep(PAUSE)
            common.write_json(cache, rows)
        out[s] = _rows_to_bars(rows)
    return out
