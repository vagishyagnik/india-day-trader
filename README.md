# india-day-trader

Rule-based day-trading research and planning skills for Claude Code, built for the Indian market (NSE, with BSE as secondary), prices in INR, times in IST, Zerodha Kite Connect for execution.

The skill design (scan, news, entry, exit, replay, size, risk, execute) follows Jake Schincariol's MIT-licensed day-trader-skill. No code is shared with it: this is a ground-up rewrite with no US-market logic.

Research and planning tool, not financial advice. Paper trading is the default and a live order needs your typed yes.

## Status

| Piece | State |
|---|---|
| `lib/market.py` IST clock, 09:15-15:30 session, 75 five-minute bars | done, tested |
| `data/nse_holidays.json` | empty: fill from NSE's official holiday circular |
| `trader-budget` whole-share sizing in INR | done, tested |
| `trader-risk` PASS/BLOCK rules | done, tested |
| `lib/kite.py` Kite Connect client (login, instruments, historical candles, LTP), stdlib HTTP | done, tested against fakes only; never run against live Kite |
| `tools/kite_login.py` daily login helper | written, not run |
| scanner, news, entry, exit, timemachine, broker, alerts, analyst, insider | not started |

## Tests

    python3 -m unittest discover -s tests

## Zerodha setup

1. Create a Kite Connect app at developers.kite.trade, set its redirect URL to `http://127.0.0.1:8000/callback`.
2. Export `KITE_API_KEY` and `KITE_API_SECRET` in your shell. Never paste them into chat.
3. Each trading day before 09:15 IST: `python3 tools/kite_login.py`. It saves `trader/kite_session.json` (gitignored, mode 600). Tokens expire around 6 AM IST.
