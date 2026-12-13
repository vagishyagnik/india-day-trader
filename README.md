<p align="center">
<img src="./assets/header.svg" width="100%" align="top" alt="India Strategy Lab: a Claude Code plugin to describe, backtest and risk-check day-trading ideas on NSE stocks with Zerodha."><br>
<img src="./assets/stats.svg" width="100%" align="top" alt="75 bars per session, 87 passing tests, zero installs, paper mode by default.">
<img src="./assets/sec-flow.svg" width="100%" align="top" alt="How it works">
<img src="./assets/flow.svg" width="100%" align="top" alt="Flow: idea, backtest, verdict, risk check, order (paper by default).">
</p>

You describe a day-trading idea in plain English, for example *"buy stocks that break above their first 15 minutes high"*. Claude writes the strategy, tests it on real NSE history with Zerodha's actual costs, tells you honestly whether the edge is real or **not proven**, and prepares a risk-checked plan. You never write code.

<p align="center">
<img src="./assets/sec-start.svg" width="100%" align="top" alt="Get started">
<a href="#1-install"><img src="./assets/step-1.svg" width="50%" align="top" alt="Step 1: Install the plugin"></a><a href="#2-create-a-kite-app"><img src="./assets/step-2.svg" width="50%" align="top" alt="Step 2: Create a Kite app"></a>
<a href="#3-run-setup"><img src="./assets/step-3.svg" width="50%" align="top" alt="Step 3: Run setup in Terminal"></a><a href="#4-log-in-and-ask"><img src="./assets/step-4.svg" width="50%" align="top" alt="Step 4: Log in, then ask"></a>
</p>

### 1. Install

**From the zip of this repo** (simplest): unzip it, open the **Terminal app**, and run

```
cd india-day-trader
claude --plugin-dir .
```

**From GitHub**, inside Claude Code:

```
/plugin marketplace add vagishyagnik/india-day-trader
/plugin install india-day-trader@india-day-trader
```

No packages to install; it needs only Python 3.8 or newer and [Claude Code](https://claude.com/claude-code).

### 2. Create a Kite app

Sign in at [developers.kite.trade](https://developers.kite.trade), create a Kite Connect app, set the redirect URL to `http://127.0.0.1:8000/callback`, and keep the API key and secret. Zerodha may charge for Kite Connect and historical data; check your app page.

### 3. Run setup

Open the **Terminal app** (not the chat) and run the one command Claude gives you when you say **"Set me up"**. It looks like this:

```
python3 <plugin folder>/tools/setup.py
```

It asks for your budget, sets safe limits (1% of budget per trade, 3% per day, 2 trades a day, paper mode), then asks for your API key and a hidden secret and saves them privately in `trader/.env`.

### 4. Log in and ask

Each trading morning before 9:15 AM IST say **"Log in to Zerodha"**; a browser tab opens and you sign in. Then describe your idea. Claude does the rest.

<p align="center">
<img src="./assets/sec-safety.svg" width="100%" align="top" alt="Safety first">
<img src="./assets/feat-keys.svg" width="50%" align="top" alt="Keys stay with you"><img src="./assets/feat-risk.svg" width="50%" align="top" alt="Hard limits">
<img src="./assets/feat-orders.svg" width="50%" align="top" alt="Paper or live"><img src="./assets/feat-backtest.svg" width="50%" align="top" alt="Honest testing">
</p>

- **Paper by default.** Nothing reaches Zerodha until you run `setup.py --enable-live` yourself and type a confirmation phrase. `setup.py --disable-live` turns it off again.
- **Every real order needs your yes**, and the risk check runs again at that moment.
- **Claude cannot loosen your limits.** A BLOCK from the risk check is reported, never worked around.
- **Your keys never go through the chat.**

<p align="center">
<img src="./assets/sec-toolkit.svg" width="100%" align="top" alt="What is inside">
<img src="./assets/feat-timing.svg" width="50%" align="top" alt="Entry timer and alerts"><img src="./assets/feat-research.svg" width="50%" align="top" alt="News and earnings">
</p>

<details>
<summary><b>Every part, in one table</b></summary>

| Part | What it does |
|---|---|
| `strategy-lab/SKILL.md` | The instructions Claude follows |
| `strategies/` | Your strategies (`orb.py` is a worked example) |
| `tools/setup.py` | One-time setup: budget, private keys, optional live switch |
| `tools/kite_login.py` | Daily Zerodha login |
| `tools/backtest.py` | Tests a strategy on real 5-minute data, in/out of sample, with costs |
| `trader-budget/`, `trader-risk/` | Position size and PASS/BLOCK safety rules |
| `trader-place/place.py` | Paper trades by default; real orders only if you opt in and confirm each one |
| `tools/entry.py` | Tells you the moment your entry rule fires on a closed 5-minute bar |
| `tools/earnings.py` | Finds and downloads a company's latest results filing from NSE |
| `tools/news.py` | Recent headlines from Mint and Economic Times (free RSS) |
| `tools/alerts.py` | Price, stop, target and flat-by alerts (notify only) |
| `lib/` | NSE clock (IST, 9:15-15:30), Kite client, cost model, engine |

Claude runs these scripts and explains their output. The numbers come from the scripts, not from Claude's guesswork.

</details>

<p align="center">
<img src="./assets/sec-honest.svg" width="100%" align="top" alt="Honest limits">
</p>

- **Not tested against a live Zerodha account yet.** Everything is tested with simulated responses (87 tests). History limits, fees, static-IP rules for order APIs and stop-order support are unverified. If you go live, start with one share.
- **Backtests are optimistic.** Thin stocks, fast markets and circuit limits make real fills worse than tested ones.
- **NSE endpoints are unofficial** and can change or block without notice. NSE's structured results table is badly out of date, so Claude reads the filed PDFs instead.
- **Holidays** are filled in for 2026 only (`data/nse_holidays.json`).
- **Target and flat-by exits are manual**: alerts tell you, but Zerodha has no one-cancels-other order here.
- Tests: `python3 -m unittest discover -s tests`

<p align="center">
<img src="./assets/footer.svg" width="100%" align="top" alt="Test the idea before you risk the rupee. Not financial advice.">
</p>

<sub>Design follows Jake Schincariol's MIT-licensed day-trader-skill; no code is shared with it. Research and planning tool, not financial advice.</sub>
