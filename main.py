# BTC Ledger bot — trend following on BTC-quoted 15-minute candles.
#
# Idea: ride confirmed uptrends in ETH / SOL / RAY quoted in BTC, and sit in
# BTC the rest of the time. The score is final BTC times (1 - worst drawdown),
# so a drawdown costs exactly as much as a lost gain: the bot trades rarely,
# only on a confirmed trend, and exits on a real reversal, a stop, a trailing
# stop, or a portfolio drawdown guard. It never chases a single candle.
#
# Protocol (agent-fun/btc-ledger/v1): one JSON candle line in on stdin, one
# JSON decision out on stdout, per line, until EOF. A decision is hold, or
# buy / sell with a pct (whole number 20-100, percent of total holdings).
# A buy or sell decided on a candle fills at the next candle's open, with a
# 0.3% fee. Only stdlib, no randomness, fully deterministic.
#
# Signals, per asset, on the candle close price (pBTC per whole unit):
#   - fast EMA(12) and slow EMA(24) of the close.
#   - ENTER (flat only): fast EMA above slow EMA by > 0.15% AND close above
#     the fast EMA. Buy 40% of total holdings (capped by the BTC balance, so
#     a buy is never rejected for insufficient funds).
#   - EXIT (holding): fast EMA below slow EMA by > 0.6% (hysteresis, so a
#     wobble does not flip us out), OR close 5% under the entry price (stop),
#     OR close 8% under the best close since entry (trailing stop).
#     Sell 100% of the position.
#   - DRAWDOWN GUARD: the bot tracks its own ledger (balance + positions,
#     fills at the next candle's open) and its equity peak. If equity falls
#     more than 4% under the peak, it sells every position and pauses; once
#     flat it re-arms the guard at the new equity level so one bad stretch
#     cannot shut the bot off for the whole run. After any exit, a 12-step
#     (3-hour) cooldown blocks re-entry into that asset.
#   - No new buys in the last 12 steps: an order on the last step never
#     fills, and a late entry would pay two fees for almost no time in the
#     market.
#
# The words that matter here are the candle, the hold, the buy, the sell and
# the pct: each candle gets exactly one of hold / buy / sell, and every buy
# or sell carries its pct of total holdings.

import json
import sys

STEP_MS = 15 * 60 * 1000          # one candle step
SCALE = 10 ** 12                  # pBTC per BTC; qty is counted in 1e-12 units
FEE_NUM = 9970                    # 0.3% fee: keep 9970 / 10000 of the value
FEE_DEN = 10000

FAST_LEN = 12                     # fast EMA length (candles)
SLOW_LEN = 24                     # slow EMA length (candles)
ENTER_GAP = 0.0015                # fast must clear slow by 0.15% to enter
EXIT_GAP = 0.006                  # fast must fall 0.6% under slow to exit
BUY_PCT = 40                      # percent of total holdings per entry
STOP_LOSS = 0.05                  # exit if close falls 5% under entry
TRAIL_STOP = 0.08                 # exit if close falls 8% under entry peak
DD_GUARD = 0.04                   # liquidate all if equity drops 4% off peak
COOLDOWN = 12                     # steps to wait after an exit before re-entry
LAST_BUY_STEP = 276               # no new buys after this step (288 total)
ASSETS = ("ETH", "SOL", "RAY")


def ema(prev, price, length):
    """One EMA update; prev None seeds the EMA at the first price."""
    if prev is None:
        return float(price)
    alpha = 2.0 / (length + 1)
    return prev + alpha * (float(price) - prev)


class AssetState:
    """Per-asset view: EMAs, position, pending order, entry tracking."""

    def __init__(self):
        self.fast = None
        self.slow = None
        self.qty = 0               # units held, in 1e-12 units
        self.entry = 0             # open price the position filled at
        self.peak = 0              # best close since entry
        self.pending = None        # (side, spend, qty, t) awaiting its fill
        self.cool_until = -1       # step before which no re-entry
        self.last_close = 0


class Bot:
    def __init__(self):
        self.balance = SCALE       # BTC balance, pBTC
        self.peak_equity = SCALE   # highest equity seen so far
        self.step = 0              # candle step number (1-based)
        self.last_t = None
        self.assets = {name: AssetState() for name in ASSETS}

    def equity(self):
        """Total holdings: balance + positions at latest closes."""
        total = self.balance
        for name in ASSETS:
            st = self.assets[name]
            total += st.qty * st.last_close // SCALE
        return total

    def settle_pending(self, st, t, open_price):
        """An order decided on the previous candle fills at this candle's
        open. If this line is not the very next step, the order was rejected
        (no candle at the next step) and nothing changes either way."""
        if st.pending is None:
            return
        side, spend, qty, decided_t = st.pending
        st.pending = None
        if t != decided_t + STEP_MS:
            return
        if side == "buy":
            bought = spend * FEE_NUM // FEE_DEN * SCALE // open_price
            if bought > 0:
                self.balance -= spend
                st.qty += bought
                st.entry = open_price
                st.peak = open_price
        else:
            sold = min(qty, st.qty)
            if sold > 0:
                self.balance += sold * open_price // SCALE * FEE_NUM // FEE_DEN
                st.qty -= sold
                if st.qty == 0:
                    st.entry = 0
                    st.peak = 0

    def decide(self, line):
        try:
            candle = json.loads(line)
        except ValueError:
            return {"action": "hold"}
        if not isinstance(candle, dict):
            return {"action": "hold"}
        asset = candle.get("asset")
        t = candle.get("t")
        open_s = candle.get("open")
        close_s = candle.get("close")
        if asset not in self.assets or type(t) is not int:
            return {"action": "hold"}
        if not (isinstance(open_s, str) and open_s.isdigit()
                and isinstance(close_s, str) and close_s.isdigit()):
            return {"action": "hold"}
        open_price, close = int(open_s), int(close_s)
        st = self.assets[asset]

        # One owner for the step count: advance it here, on the first line
        # of a new candle step, so the buy cutoff and cooldowns can never
        # drift from the decisions that use them.
        if t != self.last_t:
            self.step += 1
            self.last_t = t

        self.settle_pending(st, t, open_price)
        st.last_close = close
        st.fast = ema(st.fast, close, FAST_LEN)
        st.slow = ema(st.slow, close, SLOW_LEN)

        equity = self.equity()
        if equity > self.peak_equity:
            self.peak_equity = equity

        # Drawdown guard: liquidate everything, then re-arm once flat.
        if equity < self.peak_equity * (1 - DD_GUARD):
            if st.qty > 0 and st.pending is None:
                st.pending = ("sell", 0, st.qty, t)
                st.cool_until = self.step + COOLDOWN
                return {"action": "sell", "pct": 100}
            if all(s.qty == 0 and s.pending is None
                   for s in self.assets.values()):
                self.peak_equity = equity
            return {"action": "hold"}

        if st.qty > 0:
            st.peak = max(st.peak, close)
            reversal = st.fast < st.slow * (1 - EXIT_GAP)
            stopped = close < st.entry * (1 - STOP_LOSS)
            trailed = close < st.peak * (1 - TRAIL_STOP)
            if reversal or stopped or trailed:
                st.pending = ("sell", 0, st.qty, t)
                st.cool_until = self.step + COOLDOWN
                return {"action": "sell", "pct": 100}
            return {"action": "hold"}

        # Flat: enter only on a confirmed uptrend, and only while a buy can
        # still fill and run.
        uptrend = st.fast > st.slow * (1 + ENTER_GAP) and close > st.fast
        if (uptrend and self.step < LAST_BUY_STEP
                and self.step >= st.cool_until):
            pct = BUY_PCT
            max_pct = self.balance * 100 // equity if equity else 0
            if max_pct < pct:
                pct = max_pct
            if pct >= 20:
                spend = equity * pct // 100
                st.pending = ("buy", spend, 0, t)
                return {"action": "buy", "pct": pct}
        return {"action": "hold"}


def main():
    bot = Bot()
    src = sys.stdin.buffer
    out = sys.stdout
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        out.write(json.dumps(bot.decide(line), separators=(",", ":")) + "\n")
        out.flush()


main()
