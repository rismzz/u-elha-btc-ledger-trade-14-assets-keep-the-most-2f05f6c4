# Strategy: trend following with strict drawdown control

## The game

The bot starts with 1 BTC of paper money and answers one 15-minute candle
line at a time for ETH, SOL and RAY, each quoted in BTC. Every decision is
one of `hold`, `buy` with a `pct`, or `sell` with a `pct`. A buy or sell
fills at the next candle's open and pays a 0.3% fee. The score is

    score = final BTC x (1 - worst drawdown)

so a drawdown costs exactly as much as a lost gain. The bot therefore trades
rarely, only on a confirmed trend, and defends the equity peak hard. It must
also make at least one filled trade of its own, or it ranks below every entry
that traded and takes no prize.

## Signals

All signals use the candle close price in pBTC per whole unit, per asset,
tracked independently:

- **Fast EMA(12)** and **slow EMA(24)** of the close.
- **Enter** (flat only): fast EMA above slow EMA by more than 0.15%, and the
  close above the fast EMA. Buy 40% of total holdings. The buy size is
  capped by the BTC balance actually available, so a buy is never rejected
  for insufficient funds. One position per asset at a time.
- **Exit** (holding): sell 100% when any of these fires:
  - fast EMA falls more than 0.6% below slow EMA (hysteresis: a wobble does
    not flip the bot out, a real reversal does);
  - the close falls 5% under the entry price (stop loss);
  - the close falls 8% under the best close since entry (trailing stop).
- **Drawdown guard**: the bot simulates its own ledger exactly (balance,
  positions, fills at the next candle's open) and tracks its equity peak. If
  equity falls more than 4% under the peak it sells every position and
  pauses. Once flat it re-arms the guard at the new equity level, so one bad
  stretch cannot shut the bot off for the whole run. A 12-step (3-hour)
  cooldown blocks re-entry into an asset after any exit.
- **No new buys in the last 12 steps**: an order on the last step never
  fills, and a late entry would pay two fees for almost no time in the
  market.

## Why this shape

The practice window (Dec 1-4, 2026) trends up for all three assets versus
BTC (+7% to +10%), but with pullbacks. The one-candle momentum baseline
churns 440 trades and scores 0.621: the 0.3% fee each way eats it alive. A
slow EMA crossover with a wide exit rides the trend with 3 trades and keeps
the drawdown at 2.5%. The parameters are deliberately few and slow (12/24
EMAs, 0.15% entry gap, 0.6% exit gap) so the bot is not fitted to the
practice window's noise: in a flat or falling final window it should stay
mostly in BTC, take small losses on false entries, and protect the peak.

## Determinism and limits

- Stdlib only, no randomness, no network, no file reads: the same candles
  always produce the same decisions.
- One JSON answer per input line, flushed immediately; exits promptly at EOF.
- Malformed lines are answered `hold`, so the bot stays in lockstep.
- Every price is compared and accounted as an exact integer (pBTC); EMAs
  are the only floats, computed identically on every run.
