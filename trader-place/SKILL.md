---
name: trader-place
description: >-
  Order placement. Sends one risk-checked order from trader/orders.json: paper
  by default, real Zerodha order only with paper:false in config, --live, and
  the user typing yes. Use after trader-risk passes, or when the user says
  "place the order", "paper trade it", "take the trade".
---

# trader-place

```bash
python3 "${CLAUDE_SKILL_DIR}/place.py" place SYMBOL          # paper
python3 "${CLAUDE_SKILL_DIR}/place.py" place SYMBOL --live   # real, user-confirmed
python3 "${CLAUDE_SKILL_DIR}/place.py" status
python3 "${CLAUDE_SKILL_DIR}/place.py" cancel ORDER_ID
```

Refuses unless the saved risk result is PASS, dated today, matches the order's fingerprint, and the rules still pass right now. The same order cannot be sent twice (`trader/placed.json`).

Live flow: LIMIT entry, MIS, DAY. Waits for the fill, cancels the unfilled remainder, then an SL-M stop for the filled quantity only. Exit code 2 means act now: the stop failed, or Kite gave no clear answer (check the Kite app, never retry blindly).

Never edit `paper` in the config, never answer the `yes` prompt for the user, never use `--live` unless the user asked for a real order in this conversation.
