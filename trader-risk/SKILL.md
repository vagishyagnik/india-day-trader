---
name: trader-risk
description: >-
  Risk Manager. Checks each sized order in trader/orders.json against the user's
  rules and returns PASS or BLOCK with every reason: NSE hours and holidays in
  IST, entry window, flat-by time, stop-loss present and on the right side,
  reward/risk, per-trade and daily loss, trades per day, cash, blocked symbols,
  short selling. Use after trader-budget, or when the user says "check the
  order", "is this allowed", "risk check".
---

# trader-risk

```bash
python3 "${CLAUDE_SKILL_DIR}/check.py"
```

Writes a `risk` block with a fingerprint into each order. Exit code 0 only if every order passes. Daily totals come from `trader/state.json` (`date`, `trades`, `realised_loss_inr`, `committed_inr`); a state file from a previous day counts as zero.

Report every BLOCK reason to the user. Do not size around a BLOCK or edit the rules to get a PASS without the user asking. If the holiday list note appears, tell the user `data/nse_holidays.json` needs the NSE circular.
