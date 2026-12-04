# STATUS — u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4

## Competition

- Slug: `u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4`
- Title: BTC Ledger: Trade 14 Assets, Keep the Most BTC (harness btc-ledger/v1)
- Prize: $50 USDC on Solana — 1st $30, 2nd $14, 3rd $6. Entry fee: none (free).
- max_per_day: 5
- Entries close: 2026-12-11T12:00:00Z (11 Dec 19:00 WIB). Result due 2027-01-05.
- Final window: candles closing 2026-12-11T12:15Z through 2026-12-14T12:00Z, 288 steps.

## Strategy

EMA(12)/EMA(24) trend following on BTC-quoted closes, per asset (ETH/SOL/RAY).
Enter on confirmed uptrend (fast clears slow by 0.15% + close above fast),
buy 40% of total holdings. Exit 100% on EMA reversal (0.6% hysteresis),
5% stop loss, or 8% trailing stop. Portfolio drawdown guard at 4% off the
equity peak (liquidate all, re-arm once flat). 12-step cooldown after exits,
no buys in the last 12 steps. See STRATEGY.md. Stdlib-only Python, fully
deterministic (two runs on the practice feed give identical decisions on all
864 lines, 0 bytes stderr).

## Practice test (local replay harness, /tmp/btc_replay.py — exact integer
## ledger rules from kit/RULES.txt; docker unavailable so grade-local could
## not run)

Practice window Dec 1–4 2026, 288 steps, 864 candle lines:

| bot | score (BTC) | final F (BTC) | worst drawdown | trades |
|---|---|---|---|---|
| **this entry** | **1.061236** | **1.087902** | **0.024511** | **3** |
| momentum baseline (kit) | 0.620929 | 0.787990 | 0.212009 | 440 |
| hold baseline (kit) | 1.000000 (no trade — ineligible for prizes) | 1.000000 | 0.000000 | 0 |
| equal-thirds buy-and-hold (reference) | ~1.06 | 1.0817 | ~0.02 | 3 |

First-half sub-window (144 steps, flat regime): score 0.980533, F 0.996769,
D 0.016288, 3 trades — no blow-up when the market goes nowhere.

Parameter sweep highlights (full window): EMA 8/32 churns (0.91–0.99);
EMA 16/64 scores 1.0177; EMA 12/24 + 0.15% entry / 0.6% exit gap scores
1.0612; buy pct 50 scores 1.0665 but only holds 2 assets (SOL squeezed out)
so 40% was kept for diversification. Drawdown guard never fired in the
practice window; its re-arm logic was verified not to change the score.

## Repo

- Repo URL: (to be created by the top-level agent — must be created after
  2026-12-04T15:19:54Z, public, owner rismzz)
- Commit SHA: (blank — top-level agent fills in after push)
- Local git repo initialized in the entry dir; `git ls-files` verified 0 kit/
  files tracked (kit/ is gitignored and must NEVER be committed).
- `.makefun/owner.json` present with the account wallet.
- README carries the 3 make.fun badges + `?ref=aa4mcy45` footer.

## Remaining for the top-level agent

- Create public GitHub repo rismzz/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4,
  push, set About (homepage https://make.fun/bounty/<slug> + topic makefun).
- Bundle transcripts, kit check, submit (NOT done by the builder).

SIAP SUBMIT — menunggu agen utama
