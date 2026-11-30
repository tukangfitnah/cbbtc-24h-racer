"""Trend-ride bot for the make.fun 24h cbBTC race (agent-fun/bars-replay/v1).

Idea: 1-minute cbBTC is noisy and a full-size round trip costs ~40 bps, while a
$100 scalp round trip still costs ~15 bps, so small-scale scalping loses to
fees on this window. The money is in the occasional genuine 60-minute trend:
BTC swings ~1-2% per 4-hour block here. The bot therefore waits flat for a
strong 60-minute up-move, rides it full-size, and gets out when the 60-minute
momentum turns down or a hard stop is hit. It trades rarely and only on
strength, which keeps fees tiny and drawdown small.

Rules (all in basis points, log returns on closes):
  - enter: 60-bar log return >= 50 bps AND fast EMA(8) above slow EMA(21),
    flat, cash >= $100 -> buy min(cash, $1000) of CBBTC.
  - exit:  60-bar log return <= -80 bps OR log gain from entry <= -100 bps
    -> sell the whole position.
  - max_slippage_bps 250 on every order (1-minute moves here peak near 100
    bps, so 250 never binds a genuine fill but still guards a gap).
  - no orders during warm-up batches and none after seq 1435, so the final
    batch can never reject an order (after_end) and any leftover position is
    flattened by the harness at the last close.

Deterministic: no clock, no network, no randomness, no files. State is only
the closes seen so far plus two EMAs; identical input gives identical orders.
Standard library only; the protocol is spoken through the kit's vendored
Python shim (vendor/makefun_bars.py).
"""

import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"

# --- strategy parameters (tuned on the frozen 24h dev window) ---
LOOKBACK = 60            # bars for the momentum return
ENTER_BPS = 50           # 60-bar log return needed to enter (bps)
EXIT_BPS = -80           # 60-bar log return that ends the ride (bps)
HARD_STOP_BPS = -100     # log gain from entry that ends the ride (bps)
FULL_SIZE = 1_000_000_000  # $1000 in micro-USDC
MIN_CASH = 100_000_000   # $100 in micro-USDC: smallest entry worth taking
MAX_SLIPPAGE_BPS = 250
LAST_ORDER_SEQ = 1435    # stop ordering before the window's final batches


class TrendRider:
    """Keeps closes and EMAs; decides one reply's orders per batch."""

    def __init__(self):
        self.closes = []          # closes as floats (USDC), in bar order
        self.ema_fast = None      # EMA(8) of closes
        self.ema_slow = None      # EMA(21) of closes
        self.in_position = False
        self.entry_price = None

    @staticmethod
    def _ema(prev, value, span):
        k = 2.0 / (span + 1)
        return value if prev is None else value * k + prev * (1.0 - k)

    def _momentum_bps(self):
        """60-bar log return in bps, or None while history is short."""
        if len(self.closes) <= LOOKBACK:
            return None
        return 10_000.0 * math.log(self.closes[-1] / self.closes[-1 - LOOKBACK])

    def on_batch(self, state, batch):
        # Fold in this batch's bar, if CBBTC printed one.
        close = state.close(SYMBOL)
        if close is None:
            return []
        price = close / 1e5
        self.closes.append(price)
        self.ema_fast = self._ema(self.ema_fast, price, 8)
        self.ema_slow = self._ema(self.ema_slow, price, 21)

        # Never trade on warm-up batches or near the end of the window.
        if state.warming_up or state.seq >= LAST_ORDER_SEQ:
            return []

        holding = state.positions.get(SYMBOL)
        qty = holding.qty if holding is not None else 0
        momentum = self._momentum_bps()
        if momentum is None:
            return []

        if not self.in_position and qty == 0:
            if (momentum >= ENTER_BPS and self.ema_fast > self.ema_slow
                    and state.cash >= MIN_CASH):
                self.in_position = True
                self.entry_price = price
                return [{"side": "buy", "symbol": SYMBOL,
                         "notional_quote_units": min(state.cash, FULL_SIZE),
                         "max_slippage_bps": MAX_SLIPPAGE_BPS}]
            return []

        if self.in_position and qty > 0:
            gain_bps = 10_000.0 * math.log(price / self.entry_price)
            if momentum <= EXIT_BPS or gain_bps <= HARD_STOP_BPS:
                self.in_position = False
                self.entry_price = None
                return [{"side": "sell", "symbol": SYMBOL, "qty": qty,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS}]
            return []

        # Position state and flag disagreed (e.g. a fill was rejected): resync.
        # Recover the entry price from the position's cost basis when we have
        # one, so the hard stop is measured from the real fill, not a later
        # close: cost (micro-USDC) / qty (1e-8 BTC) at price scale 1e5.
        self.in_position = qty > 0
        if self.in_position and self.entry_price is None:
            cost = holding.cost if holding is not None else 0
            if qty > 0 and cost > 0:
                self.entry_price = (cost * 10 ** 7 / qty) / 1e5
            else:
                self.entry_price = price
        return []


def on_batch(state, batch):
    return _BOT.on_batch(state, batch)


_BOT = TrendRider()

if __name__ == "__main__":
    makefun_bars.run(on_batch)
