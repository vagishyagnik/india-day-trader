---
name: trader-budget
description: >-
  Budget Manager for NSE intraday trades. Sizes one order in whole shares from
  entry and stop so the loss at the stop stays inside your per-trade limit, then
  caps it by position size, max order and cash. Writes trader/orders.json for
  trader-risk. Use when the user says "size it", "how many shares", "position
  size", or after the entry and exit plan is set.
argument-hint: "SYMBOL ENTRY STOP [TARGET]"
---

# trader-budget

```bash
python3 "${CLAUDE_SKILL_DIR}/size.py" --symbol RELIANCE --entry 1500 --stop 1490 --target 1530
```

Shares = the smallest of: max loss per trade / (entry - stop), position cap, max order, cash after buffer. Whole shares only. Money is in INR; prices should sit on the 0.05 tick.

Reads `trader/config.json` (see `trader/config.example.json`), writes `trader/orders.json`. A stop above entry is a short and is refused unless `allow_short` is true. Show the user the result and which limit bound it, then run trader-risk. Never place an order from this skill.
