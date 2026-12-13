#!/usr/bin/env python3
import argparse
import getpass
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import common  # noqa: E402

LIVE_PHRASE = "I ACCEPT REAL MONEY ORDERS"


def paths(base):
    t = os.path.join(base, "trader")
    return t, os.path.join(t, "config.json"), os.path.join(t, ".env")


def build_config(budget):
    return {
        "market": "NSE",
        "budget_inr": budget,
        "max_loss_per_trade_inr": round(budget * 0.01),
        "max_daily_loss_inr": round(budget * 0.03),
        "max_trades_per_day": 2,
        "orb_minutes": 15,
        "no_entries_before": "09:30",
        "no_entries_after": "14:45",
        "flat_by": "15:15",
        "product": "MIS",
        "broker": "zerodha",
        "paper": True,
    }


def write_env(path, key, secret):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write("KITE_API_KEY=%s\nKITE_API_SECRET=%s\n" % (key, secret))
    os.chmod(path, 0o600)


def ensure_dir(t):
    os.makedirs(t, exist_ok=True)
    gi = os.path.join(t, ".gitignore")
    if not os.path.exists(gi):
        with open(gi, "w") as f:
            f.write("*\n")


def set_paper(cfg_path, paper):
    cfg = json.load(open(cfg_path))
    cfg["paper"] = paper
    with open(cfg_path, "w") as f:
        json.dump(cfg, f, indent=2)
        f.write("\n")


def status(base):
    t, cfg_path, env_path = paths(base)
    out = []
    out.append("config: " + ("found" if os.path.exists(cfg_path) else "MISSING (run setup)"))
    have = {}
    if os.path.exists(env_path):
        for line in open(env_path).read().splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                have[k.strip()] = bool(v.strip())
    for k in ("KITE_API_KEY", "KITE_API_SECRET"):
        out.append("%s: %s" % (k, "set" if have.get(k) or os.environ.get(k) else "MISSING"))
    if os.path.exists(cfg_path):
        out.append("mode: " + ("PAPER (nothing reaches Zerodha)" if json.load(open(cfg_path)).get("paper", True) else "LIVE (real orders possible)"))
    return out


def run(argv=None, base=".", ask=input, ask_secret=getpass.getpass):
    p = argparse.ArgumentParser(description="One-time setup. Run it yourself in Terminal, not through Claude.")
    p.add_argument("--check", action="store_true", help="show what is set (never prints secrets)")
    p.add_argument("--enable-live", action="store_true")
    p.add_argument("--disable-live", action="store_true")
    a = p.parse_args(argv)
    t, cfg_path, env_path = paths(base)
    if a.check:
        print("\n".join(status(base)))
        return 0
    if a.enable_live or a.disable_live:
        if not os.path.exists(cfg_path):
            print("Run setup first.")
            return 1
        if a.disable_live:
            set_paper(cfg_path, True)
            print("Back to PAPER mode.")
            return 0
        print("LIVE mode lets Claude place REAL orders with your Zerodha money, only when you say so for each trade.")
        if ask("Type exactly '%s' to continue: " % LIVE_PHRASE).strip() != LIVE_PHRASE:
            print("Not enabled.")
            return 1
        set_paper(cfg_path, False)
        print("LIVE mode is on. Turn it off any time: setup.py --disable-live")
        return 0
    ensure_dir(t)
    if not os.path.exists(cfg_path):
        raw = ask("Trading budget in rupees [100000]: ").strip().replace(",", "") or "100000"
        try:
            budget = int(float(raw))
            if budget <= 0:
                raise ValueError
        except ValueError:
            print("That is not a valid amount.")
            return 1
        with open(cfg_path, "w") as f:
            json.dump(build_config(budget), f, indent=2)
            f.write("\n")
        print("Saved limits: max loss per trade Rs %s, per day Rs %s, 2 trades a day, PAPER mode." % (
            common.inr(budget * 0.01), common.inr(budget * 0.03)))
    else:
        print("Keeping your existing trader/config.json.")
    print("\nPaste your Kite Connect keys (from developers.kite.trade). Nothing is shown or sent anywhere.")
    key = ask("API key: ").strip()
    secret = ask_secret("API secret (hidden): ").strip()
    if not key or not secret:
        print("Both are needed. Run setup again when you have them.")
        return 1
    write_env(env_path, key, secret)
    print("Saved to trader/.env (private to you). Next: tell Claude \"log in to Zerodha\".")
    return 0


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
