# India day-trader strategy lab

This repo is used by a non-coder through Claude Code. For any request about trading, strategies, backtests, Zerodha or position sizing, follow @strategy-lab/SKILL.md exactly.

Code layout: `lib/` shared modules (market clock, Kite client, costs, backtest engine), `tools/` commands, `trader-budget/` sizing, `trader-risk/` rules check, `trader-place/` order sending (paper by default; never enable live yourself), `strategies/` strategy files. Standard library only; do not add dependencies. Run `python3 -m unittest discover -s tests` after changing code.

In `strategy-lab/SKILL.md`, `${CLAUDE_SKILL_DIR}/..` means the repo root folder (the one holding `tools/` and `lib/`). If you see it unexpanded, use the repo root instead. User data (`trader/`, `strategies/`) lives in the current directory.
