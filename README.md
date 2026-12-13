# India Strategy Lab (NSE + Zerodha)

Describe a day-trading idea in plain English. Claude writes it up, tests it on real NSE history with Zerodha's actual costs, tells you honestly whether it holds up, and prepares risk-checked trade plans. You never write code.

This is a research and planning tool, not financial advice. By default it only paper-trades: nothing is sent to Zerodha. Real orders need you to switch paper mode off yourself, and every order then needs you to type "yes". Most retail intraday traders lose money; only risk what you can afford to lose.

## Start (plug and play)

1. In Claude Code, install the plugin:
   ```
   /plugin marketplace add vagishyagnik/india-day-trader
   /plugin install india-day-trader@india-day-trader
   ```
   (Or clone the repo and open the folder in Claude Code.)
2. Make a Kite Connect app at developers.kite.trade with redirect URL `http://127.0.0.1:8000/callback`.
3. In the **Terminal app** (not in chat) run `python3 <plugin folder>/tools/setup.py`. It asks your budget and your API key and secret, and saves them privately in `trader/.env`. Claude can also tell you the exact command: say **"Set me up."**
4. Say **"Log in to Zerodha"** each trading morning, then describe your idea, for example: *"Buy stocks that break above their first 15 minutes high."*

Claude backtests it, risk-checks it, and shows a plan. Orders are paper-only until you run `setup.py --enable-live` yourself in Terminal; even then every order needs your yes.

## What is in here

| Part | What it does |
|---|---|
| `strategy-lab/SKILL.md` | The full instructions Claude follows |
| `strategies/` | Your strategies (`orb.py` is a worked example) |
| `tools/backtest.py` | Tests a strategy on real 5-minute data, in/out of sample, with costs |
| `tools/kite_login.py` | Daily Zerodha login |
| `trader-budget/`, `trader-risk/` | Position size and PASS/BLOCK safety rules |
| `trader-place/place.py` | Paper trades by default; real Zerodha orders only if you switch paper mode off and confirm each one |
| `tools/entry.py` | Watches a stock and tells you the moment your strategy's entry rule fires on a closed 5-minute bar |
| `tools/earnings.py` | Finds and downloads a company's latest results filing from NSE so Claude can read and summarise it |
| `tools/news.py` | Recent headlines about a stock from Mint and Economic Times (free RSS) |
| `tools/alerts.py` | Price, stop, target and flat-by alerts from live Kite prices (notify only) |
| `lib/` | NSE clock (IST, 9:15-15:30), Kite client, cost model, engine |

## Notes

- You need Python 3.8+, a Zerodha account, and a Kite Connect app (Zerodha may charge for API and historical data; check developers.kite.trade).
- `data/nse_holidays.json` covers 2026; later years need NSE's list added.
- Tests: `python3 -m unittest discover -s tests`

Design follows Jake Schincariol's MIT-licensed day-trader-skill; no code is shared with it.
