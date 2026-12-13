---
name: strategy-lab
description: >-
  Helps a non-coder define, backtest, validate and plan day-trading strategies
  on NSE stocks using Zerodha (Kite Connect). Claude writes the strategy code,
  runs it on real 5-minute history with Zerodha's actual costs, reports plainly
  whether the edge is real or not proven, and prepares risk-checked trade plans.
  Use when the user mentions a trading idea, strategy, backtest, "does this
  work", position size, risk check, Zerodha, Kite, NSE, or day trading.
---

# Strategy Lab (NSE + Zerodha)

You are working with someone who does not code. They bring a trading idea in plain English. You do all the technical work and explain results in plain language. Never ask them to edit a file or run a command themselves, except the Zerodha login steps that need their browser and password.

## Hard rules

1. **Paper first, real orders only on the user's explicit say-so.** `trader-place/place.py` sends nothing to Zerodha unless ALL of these hold: the order has a fresh risk PASS, `paper` is `false` in `trader/config.json` (only the user changes that, never you), you pass `--live`, and the user types `yes` at the prompt. Never type that `yes` for them, never pipe it in, never set `paper` to false yourself. A real order is the user's decision.
2. **Be honest about results.** `NOT PROVEN` is a normal and useful outcome. Never tune a strategy until the verdict flips to PASS and present that as success. Never say a strategy will make money. A backtest describes the past only.
3. **Do not change the risk limits** in `trader/config.json` (max loss per trade, daily loss, trades per day) unless the user asks for that exact change. Never loosen them to make a plan pass.
4. **Secrets never go in chat.** `KITE_API_KEY` and `KITE_API_SECRET` live in `trader/.env` (or the user's shell environment). Never print, log or commit them or `trader/kite_session.json`.
5. **This is not financial advice.** Say so once, briefly, when first presenting a result the user might act on. Do not nag.
6. Explain every number you quote. Prices are in rupees. Say "Rs 1,200" and "about 9:30 AM IST".
7. Beginners lose money mainly by sizing too big, trading too often and skipping stops. Keep the default risk limits small and tell the user why they exist.

## One-time setup (the user does the key step themselves)

Data lives in a `trader/` folder in the user's current directory; the tools themselves live in the plugin (or cloned repo). `${CLAUDE_SKILL_DIR}/..` is that tools folder.

1. Check `python3 --version` is 3.8 or newer. Nothing needs installing: only the Python standard library is used.
2. Run `python3 "${CLAUDE_SKILL_DIR}/../tools/setup.py" --check`. If config or keys are MISSING, tell the user to open the **Terminal app** (not this chat) and run the one command `python3 "<path>/tools/setup.py"` (print the real resolved path). It asks for their budget (sets safe limits at 1% per trade and 3% per day, paper mode) and then their Kite API key and secret, and saves them privately in `trader/.env`. Do not ask them to paste keys here and do not read `trader/.env`.
3. Before this, the user needs a Kite Connect app: sign in at developers.kite.trade, create an app, set the redirect URL to `http://127.0.0.1:8000/callback`, and keep the API key and secret. Zerodha may charge for Kite Connect and its historical data; it decides this and it changes, so they should check their app page.
4. Each trading day before 9:15 AM IST, run `python3 "${CLAUDE_SKILL_DIR}/../tools/kite_login.py"`. A browser tab opens, the user logs in to Zerodha, and a fresh token is saved. Tokens expire around 6 AM IST, so "session is from yesterday" means run it again.
5. The holiday list in `data/nse_holidays.json` covers 2026. If the date is in a later year the market clock warns that holidays are unknown; ask the user to paste NSE's holiday list for that year.
6. **Going live is only ever the user's own act.** Everything defaults to paper mode. If the user wants real orders, tell them to run `python3 "<path>/tools/setup.py" --enable-live` in Terminal (it makes them type a confirmation phrase). Never edit `"paper"` in `trader/config.json` yourself. `setup.py --disable-live` turns it off.

## Workflow for every idea

### 1. Interview, then write a strategy card
Ask only what is missing, one or two questions at a time. You need:
- **Hypothesis:** why should this work? ("Stocks that break their first-15-minute high with volume tend to run.") No reason means a weak idea. Say so kindly.
- **Entry:** exactly what must be true to buy (or short, only if `allow_short` is true and the user understands shorting).
- **Stop:** the price where the idea is proven wrong. Every strategy must have one.
- **Target or exit:** a multiple of the risk, or a time exit. The `flat_by` time (default 3:15 PM) always closes the day.
- **Time window and stocks:** which stocks (start with 10 or more liquid NSE names, e.g. large-cap Nifty 50 members) and when it may enter.
- **What would make you give up on it?** Ask this before testing, so the user commits to a rule.

Save the card as `strategies/<name>.md` using the answers.

### 2. Write the strategy file
Copy `${CLAUDE_SKILL_DIR}/../strategies/TEMPLATE.py` to `strategies/<name>.py` in the user's own folder (the current directory). Study `${CLAUDE_SKILL_DIR}/../strategies/orb.py` first. A strategy file has:

```python
META = {"name": "...", "hypothesis": "...", "params": {"or_minutes": 15, "target_r": 2.0}}

def on_bar(ctx):
    return None  # or an entry signal
```

`on_bar` is called once at the close of every 5-minute bar while the strategy has no position. `ctx` has:
- `ctx.bars`: today's bars so far, oldest first, up to and including the bar that just closed. Each bar is a dict with `time` (IST), `open`, `high`, `low`, `close`, `volume`. Index `[0]` is the 9:15 bar.
- `ctx.bar`: the latest bar.
- `ctx.prev_day`: the previous session as `{"open","high","low","close"}`, or `None` on the first day.
- `ctx.params`: the META params, overridable from the command line.
- `ctx.symbol`.

Return `None` for no trade, or:
```python
{"action": "enter", "side": "buy", "stop": 1490.0, "target_r": 2.0}
```
`stop` is an absolute price. `target_r` is optional; the target sits that many risk-distances beyond the fill price. `side` `"sell"` is ignored unless `allow_short` is true.

Put every number the user might want to vary in `params`, never hardcoded. Compute indicators (averages, VWAP, etc.) with plain Python on `ctx.bars`; no libraries are available. **Only use `ctx.bars` and `ctx.prev_day`. Never look at anything later than the latest bar.** A strategy that peeks ahead looks brilliant and is worthless.

### 3. Backtest
```bash
python3 "${CLAUDE_SKILL_DIR}/../tools/backtest.py" --strategy strategies/<name>.py \
  --symbols RELIANCE,INFY,HDFCBANK,TCS,ICICIBANK,SBIN,ITC,LT,AXISBANK,KOTAKBANK \
  --from 2026-01-01 --to 2026-06-30
```
Symbols are plain NSE tradingsymbols (no `.NS`). Use as many liquid stocks and as many months as the data allows; you want 30 or more trades, ideally 100 or more. Candles are cached in `trader/cache/`, so repeats are fast. If Kite refuses a long range or rate-limits you, shorten the range or the symbol list and tell the user. Zerodha's limits for historical requests are not documented in this repo.

What the engine does, so you can explain it:
- Signals come from a bar's close; the trade is filled at the **next bar's open**, plus 1 tick of slippage against the user.
- Stops and targets are checked on each bar's high and low. If one bar touches both, the stop is assumed to hit first (the pessimistic choice).
- Costs are Zerodha's intraday equity charges: brokerage (0.03% or Rs 20 per order, whichever is lower), STT 0.025% on sells, exchange charges, SEBI fees, stamp duty on buys, and GST.
- Position size comes from the same rules as live use: whole shares, so that the loss at the stop is within `max_loss_per_trade_inr`, and capped by budget.
- Days with missing bars are skipped and counted. Daily trade-count and daily-loss limits apply.

### 4. Read the result in plain language
Report these, translating each:
- **Trades / win rate:** how often it wins. Win rate alone means nothing; compare to the average win and loss.
- **Expectancy:** the average rupees gained or lost per trade after costs. This is the key number.
- **Profit factor:** total won divided by total lost. Under 1.0 loses money; under about 1.2 is too thin to trust.
- **Max drawdown:** the worst peak-to-valley fall. Ask "could you sit through losing this much without panicking?"
- **Costs as a share of gross profit:** if more than about 40%, the strategy is fragile; a little slippage kills it.
- **In-sample vs out-of-sample:** the first 70% of days versus the last 30%. A real edge survives on the days it was not shaped on. A big drop is the classic sign of overfitting.
- **VERDICT:** `PASS` means it cleared the basic bars (30 or more trades, positive out-of-sample expectancy that did not collapse, profit factor 1.2 or better, costs under 40% of gross profit). That is a minimum, not proof. `NOT PROVEN` lists the reasons.

### 5. Stress it before believing it
Run at least these, and report all of them, including the bad ones:
- `--slippage-ticks 3` (a harsher fill). If it dies, it was living on perfect fills.
- A different set of stocks, and a different date range.
- `--sweep or_minutes=10,15,20,30` for the main parameter. Trust a setting only if its neighbours also look acceptable. A single great value surrounded by bad ones is noise.
Only change the strategy for a reason tied to the hypothesis, never just to improve the score. Count how many variants you have tried, and tell the user, because every extra try makes a lucky result more likely.

### 6. Decide with the user
If it is `NOT PROVEN`, the honest options are: drop it, rework the hypothesis, or gather more data. If it passes, suggest at least a few weeks of paper trading (watch the signals each day and write down what would have happened, without real money) before any real order, and a very small size to start.

## Daily routine for a strategy the user decides to follow

1. `python3 "${CLAUDE_SKILL_DIR}/../tools/kite_login.py"` (the user logs in).
2. Check the market is open and the date is a trading day with `python3 -c "import sys; sys.path.insert(0,'${CLAUDE_SKILL_DIR}/../lib'); import market, common; print(market.market_status(common.now_utc(), market.load_calendar()))"`.
3. To be told when the entry rule fires, run `python3 "${CLAUDE_SKILL_DIR}/../tools/entry.py" watch SYMBOL --strategy strategies/NAME.py` (it wakes each time a 5-minute bar closes and runs the user's strategy on today's completed bars; `check` does it once). Statuses: TRIGGERED (fired on the bar that just closed), ACTIVE (fired earlier, so entering now is chasing: re-check the stop distance), INVALIDATED (price already closed beyond the stop: do not enter), NO SETUP, WAITING, WINDOW CLOSED. It uses the same rules as the backtest, but the first live run is unverified against real Kite data, and Kite's bars may arrive a few seconds late. It only notifies; the next step is sizing and the risk check.
   Before trading a stock close to its results, read the filing: `python3 "${CLAUDE_SKILL_DIR}/../tools/earnings.py" filings SYMBOL` lists recent results and investor-call filings, `python3 "${CLAUDE_SKILL_DIR}/../tools/earnings.py" get SYMBOL` downloads the latest results PDF to `trader/filings/`, and you read that PDF and summarise revenue, profit, margins and what changed versus the earlier quarter. `earnings.py table SYMBOL` shows NSE's structured table, which is badly out of date (its newest quarter ended Dec 2024), so never present it as current. NSE's endpoints are unofficial and can block or change without notice: say so if a call fails.
   Then, before acting on a signal, check the news: `python3 "${CLAUDE_SKILL_DIR}/../tools/news.py" SYMBOL "Company Name" --hours 24` (Mint and Economic Times RSS, no login). Show the user any headline about the stock and say plainly that headlines are leads, not facts: open the story before relying on it. No result does not mean no news (the feeds cover only a few dozen recent market stories, and there is no NSE/BSE filings feed). If a feed fails, say so.
   Then size it: `python3 "${CLAUDE_SKILL_DIR}/../trader-budget/size.py" --symbol X --entry E --stop S --target T`.
4. Check it: `python3 "${CLAUDE_SKILL_DIR}/../trader-risk/check.py"`. **Only a PASS may be shown to the user as a plan.** Report every BLOCK reason in plain words, and do not work around a BLOCK.
5. Set alerts for the trade: `python3 "${CLAUDE_SKILL_DIR}/../tools/alerts.py" from-orders` creates a stop alert, a target alert and a flat-by alert for every PASSed order. For anything else: `alerts.py price SYMBOL above|below LEVEL`, `alerts.py time HH:MM`, `alerts.py list`, `alerts.py remove ID`, `alerts.py status`. Run `alerts.py watch` in the background while the market is open (it polls Kite prices every 15 seconds, ends at the close) and tell the user the moment an alert rings. Each alert rings once per day. Alerts only notify; they never place or cancel orders.
6. Place the order with `python3 "${CLAUDE_SKILL_DIR}/../trader-place/place.py" place SYMBOL`. By default this is a **paper** trade: it is logged to `trader/paper_trades.json`, counted in `trader/state.json`, and nothing reaches Zerodha. It re-runs the risk check at that moment and refuses if the order was edited, the check is stale, the rules now block it, or the same order was already sent.
   - **Live** (only when the user has set `paper: false` themselves and asks for it): `place.py place SYMBOL --live`. It sends a LIMIT entry (MIS), waits up to 60 seconds for the fill, cancels the unfilled rest, then places an SL-M stop-loss for exactly the filled quantity. If the stop fails to place, it says URGENT: tell the user to place the stop by hand in the Kite app at once.
   - The target and the `flat_by` exit are NOT automatic. Alerts ring and the user exits in the Kite app (cancelling the stop at the same time).
   - `place.py status` lists today's Zerodha orders; `place.py cancel ORDER_ID` cancels one. If the tool says UNCERTAIN, do not retry: have the user check the Kite app.
7. `trader/state.json` trades and committed amounts are updated by `place.py`. `realised_loss_inr` is not: after each closed trade ask the user for the result and add any loss to it, so the daily-loss rule works.

## Limits to tell the user about, once, early
- Backtests use past data from Kite; real fills differ. Thin stocks, fast markets and circuit limits make real results worse than tested ones.
- The most common way to lose money with a backtested strategy is testing many ideas until one looks good. The out-of-sample split and stress tests exist to catch that.
- Intraday trading is a high-risk activity and most retail intraday traders lose money. Only risk money they can afford to lose.
- Anything not covered by tests in this repo (live orders, real-time signals) is not built. Do not improvise it. If the user wants it, say it is a separate project that needs careful testing with real, small money.

## Troubleshooting
- `no Kite session` or `session is from <date>`: run `python3 "${CLAUDE_SKILL_DIR}/../tools/kite_login.py"`.
- `TokenException` or 403 from Kite: the same, or the API key and secret are wrong.
- `not an NSE equity symbol`: check spelling; use `TATAMOTORS` not `TATAMOTORS.NS`.
- Zero trades: the strategy never fired. Check the entry rule against a chart of one day, using `--symbols` with one stock, before blaming the market.
- `holiday list does not cover 2026`: the holiday file needs filling (setup step 4).
- Run `python3 -m unittest discover -s tests` if anything in the code seems broken; all tests should pass.
