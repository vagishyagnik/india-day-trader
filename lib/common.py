import datetime
import hashlib
import json
import os
from decimal import Decimal

DEFAULTS = {
    "budget_inr": 100000,
    "cash_buffer_pct": 10,
    "max_position_pct": 75,
    "max_order_inr": 75000,
    "min_order_inr": 500,
    "max_loss_per_trade_inr": 1000,
    "max_daily_loss_inr": 3000,
    "max_trades_per_day": 2,
    "min_reward_risk": 1.0,
    "require_stop": True,
    "allow_short": False,
    "tick_size": 0.05,
    "no_entries_before": "09:30",
    "no_entries_after": "14:45",
    "flat_by": "15:15",
    "product": "MIS",
    "broker": "zerodha",
    "paper": True,
    "blocked": [],
}

FINGERPRINT_FIELDS = ("symbol", "side", "qty", "entry", "stop", "target", "product")


def load_config(path):
    cfg = dict(DEFAULTS)
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            cfg.update(json.load(fh))
    return cfg


def dec(x):
    return Decimal(str(x))


def inr(x):
    return "Rs {:,.2f}".format(float(x))


def fingerprint(order):
    core = {k: order.get(k) for k in FINGERPRINT_FIELDS}
    blob = json.dumps(core, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


def read_json(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def write_json(path, data):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)
        fh.write("\n")


def now_utc():
    return datetime.datetime.now(datetime.timezone.utc)


def parse_now(text):
    if not text:
        return now_utc()
    dt = datetime.datetime.fromisoformat(text.replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=datetime.timezone.utc)


def load_env(path="trader/.env"):
    try:
        with open(path) as f:
            lines = f.read().splitlines()
    except OSError:
        return []
    loaded = []
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip().strip("'\"")
        if k and k not in os.environ:
            os.environ[k] = v
            loaded.append(k)
    return loaded
