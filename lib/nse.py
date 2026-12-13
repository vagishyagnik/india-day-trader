import datetime
import gzip
import http.cookiejar
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

HOME = "https://www.nseindia.com/"
API = "https://www.nseindia.com/api/"
ALLOWED_HOSTS = ("nsearchives.nseindia.in", "nsearchives.nseindia.com", "www.nseindia.com", "archives.nseindia.com")
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/124.0 Safari/537.36")
SYMBOL = re.compile(r"^[A-Z0-9&-]{1,20}$")
RESULT_CATEGORIES = ("Outcome of Board Meeting", "Financial Result Updates")


class NseError(Exception):
    pass


class Session:
    def __init__(self, pause=1.0, sleep=time.sleep, opener=None):
        self.jar = http.cookiejar.CookieJar()
        self.opener = opener or urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
        self.pause, self.sleep, self.warm = pause, sleep, False

    def _open(self, url):
        req = urllib.request.Request(url, headers={
            "User-Agent": UA, "Accept": "application/json,text/plain,*/*", "Referer": HOME})
        try:
            with self.opener.open(req, timeout=30) as r:
                raw = r.read()
        except urllib.error.HTTPError as e:
            raise NseError("NSE answered HTTP %s for %s" % (e.code, url.split("?")[0]))
        except urllib.error.URLError as e:
            raise NseError("cannot reach NSE: %s" % e.reason)
        return gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw

    def _warmup(self):
        try:
            self._open(HOME)
        except NseError:
            pass
        self.warm = True

    def get(self, url):
        if not self.warm:
            self._warmup()
        self.sleep(self.pause)
        try:
            return self._open(url)
        except NseError:
            self._warmup()
            self.sleep(self.pause)
            return self._open(url)

    def json(self, path, params):
        raw = self.get(API + path + "?" + urllib.parse.urlencode(params))
        try:
            return json.loads(raw.decode("utf-8"))
        except ValueError:
            raise NseError("NSE returned something that is not JSON (it may be blocking this connection)")

    def announcements(self, symbol, start, end):
        check_symbol(symbol)
        fmt = "%d-%m-%Y"
        doc = self.json("corporate-announcements", {"index": "equities", "symbol": symbol,
                                                    "from_date": start.strftime(fmt), "to_date": end.strftime(fmt)})
        if not isinstance(doc, list):
            raise NseError("unexpected announcements answer for %s" % symbol)
        return doc

    def results_table(self, symbol):
        check_symbol(symbol)
        doc = self.json("results-comparision", {"symbol": symbol})
        return doc.get("resCmpData") or []

    def download(self, url, dest):
        host = urllib.parse.urlparse(url).hostname or ""
        if host not in ALLOWED_HOSTS:
            raise NseError("refusing to download from %s" % host)
        raw = self.get(url)
        if raw[:5] != b"%PDF-":
            raise NseError("that link did not return a PDF")
        with open(dest, "wb") as f:
            f.write(raw)
        return len(raw)


def check_symbol(symbol):
    if not SYMBOL.match(symbol):
        raise NseError("%r is not an NSE symbol" % symbol)


def kind_of(item):
    desc, text = item.get("desc", ""), (item.get("attchmntText") or "").lower()
    if desc in RESULT_CATEGORIES and "financial result" in text:
        return "results"
    if desc.startswith("Analysts/Institutional"):
        return "calls"
    return "other"


def pick(items, kind):
    return [i for i in items if kind == "all" or kind_of(i) == kind]


def pct(new, old):
    try:
        new, old = float(new), float(old)
    except (TypeError, ValueError):
        return None
    return None if old == 0 else (new - old) / abs(old) * 100.0


def table_summary(rows):
    out = []
    for r in rows:
        out.append({"from": r.get("re_from_dt"), "to": r.get("re_to_dt"), "published": r.get("re_create_dt"),
                    "revenue": r.get("re_net_sale"), "net_profit": r.get("re_net_profit"),
                    "eps": r.get("re_basic_eps_for_cont_dic_opr")})
    return out


def parse_nse_date(text):
    return datetime.datetime.strptime(text.title(), "%d-%b-%Y").date()
