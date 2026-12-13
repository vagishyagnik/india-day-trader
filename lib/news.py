import datetime
import email.utils
import html
import re
import urllib.request
import xml.etree.ElementTree as ET

FEEDS = {
    "Mint": "https://www.livemint.com/rss/markets",
    "Economic Times": "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms",
}
UA = "Mozilla/5.0 (compatible; india-day-trader news reader)"


def fetch(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def clean(text):
    text = html.unescape(html.unescape(text or ""))
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text)).strip()


def parse_feed(raw, source):
    items = []
    for it in ET.fromstring(raw).iter("item"):
        when = None
        stamp = (it.findtext("pubDate") or "").strip()
        if stamp:
            try:
                when = email.utils.parsedate_to_datetime(stamp)
            except (TypeError, ValueError):
                when = None
        items.append({"source": source, "title": clean(it.findtext("title")),
                      "summary": clean(it.findtext("description")),
                      "link": (it.findtext("link") or "").strip(), "time": when})
    return items


def matches(item, terms):
    hay = (item["title"] + " " + item["summary"]).lower()
    return any(re.search(r"(?<![a-z0-9])" + re.escape(t.lower()) + r"(?![a-z0-9])", hay) for t in terms)


def collect(feeds, now_utc, hours=None, terms=None, fetcher=fetch):
    seen, out, errors = set(), [], []
    for name, url in feeds.items():
        try:
            items = parse_feed(fetcher(url), name)
        except Exception as e:
            errors.append("%s: %s" % (name, e))
            continue
        for it in items:
            if it["link"] in seen:
                continue
            seen.add(it["link"])
            if hours is not None:
                if it["time"] is None or now_utc - it["time"] > datetime.timedelta(hours=hours):
                    continue
            if terms and not matches(it, terms):
                continue
            out.append(it)
    out.sort(key=lambda i: i["time"] or datetime.datetime.min.replace(tzinfo=datetime.timezone.utc), reverse=True)
    return out, errors
