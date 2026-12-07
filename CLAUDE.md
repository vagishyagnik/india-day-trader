# India day-trader strategy lab

This repo is used by a non-coder through Claude Code. For any request about trading, strategies, backtests, Zerodha or position sizing, follow @strategy-lab/SKILL.md exactly.

Code layout: `lib/` shared modules (market clock, Kite client, costs, backtest engine), `tools/` commands, `trader-budget/` sizing, `trader-risk/` rules check, `trader-place/` order sending (paper by default; never enable live yourself), `strategies/` strategy files. Standard library only; do not add dependencies. Run `python3 -m unittest discover -s tests` after changing code.
