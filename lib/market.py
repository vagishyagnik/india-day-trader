"""NSE market clock: IST, session hours, holiday calendar. Standard library only."""

import datetime
import json
import os

IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30), "IST")
OPEN = datetime.time(9, 15)
CLOSE = datetime.time(15, 30)
BAR_MINUTES = 5
SESSION_BARS = 75  # 09:15 to 15:30 in 5-minute bars

DEFAULT_HOLIDAYS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "nse_holidays.json")


def load_calendar(path=None):
    with open(path or DEFAULT_HOLIDAYS, encoding="utf-8") as fh:
        raw = json.load(fh)
    holidays = raw.get("holidays") or {}
    return {
        "holidays": holidays,
        "special": raw.get("special_sessions") or {},
        "years": sorted({int(d[:4]) for d in holidays}),
    }


def to_ist(now_utc):
    if now_utc.tzinfo is None:
        now_utc = now_utc.replace(tzinfo=datetime.timezone.utc)
    return now_utc.astimezone(IST)


def parse_hhmm(text):
    try:
        h, m = str(text).split(":")
        return datetime.time(int(h), int(m))
    except (ValueError, TypeError):
        raise ValueError("%r is not a time like 15:15" % (text,))


def is_trading_day(day, cal):
    """(is_trading_day, reason, calendar_known). Weekends and listed holidays are closed."""
    if day.weekday() >= 5:
        return False, "weekend", True
    name = cal["holidays"].get(day.isoformat())
    if name:
        return False, "NSE holiday: " + name, True
    return True, "", day.year in cal["years"]


def market_status(now_utc, cal):
    local = to_ist(now_utc)
    day = local.date()
    trading, reason, known = is_trading_day(day, cal)
    t = local.time()
    is_open = trading and OPEN <= t < CLOSE
    if not trading:
        phase = "closed"
    elif t < OPEN:
        phase = "pre-open"
    elif t < CLOSE:
        phase = "open"
    else:
        phase = "closed"
    out = {
        "now_ist": local.strftime("%Y-%m-%d %H:%M"),
        "date": day.isoformat(),
        "weekday": local.strftime("%A"),
        "trading_day": trading,
        "open": is_open,
        "phase": phase,
        "reason": reason,
        "calendar_known": known,
    }
    if not known:
        out["warning"] = "holiday list does not cover %d: check the NSE circular" % day.year
    return out


def session_bar_starts(day):
    """Start time of every 5-minute bar in a full session, as IST datetimes."""
    start = datetime.datetime.combine(day, OPEN, tzinfo=IST)
    return [start + datetime.timedelta(minutes=BAR_MINUTES * i) for i in range(SESSION_BARS)]
