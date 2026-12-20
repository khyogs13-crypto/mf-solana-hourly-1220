"""Hourly Solana paper-trading bot: z-momentum rotation, 12-hour cadence.

Paper money only, on the make.fun bars-replay harness; no wallet, no chain,
no network.  The plan, measured on the kit's dev window before shipping:

  * Bar 0 (no history yet): buy an equal slice of every priced symbol with
    40% of the $10,000 paper capital, keeping the rest in cash.  Full-size
    entry before any signal exists is what buy-and-hold does; a 40% start
    cuts the drawdown if the window opens down, at 40% of the upside,
    until the first rotation at bar 12 sizes positions on a real signal.
  * Every 12 hours from bar 12: score all seven symbols with the
    volatility-normalised momentum z-score (3/6/12/24h, weights 1/2/2/1),
    hold the top 5 whose score is positive, equal-weighted and capped at
    the harness's 25% per-symbol weight limit.  If nothing scores
    positive, hold cash: in a falling window cash beats buy-and-hold by
    construction, which is the prize gate.
  * Rotation is two-step (sells one bar, buys the next) because sell
    proceeds cannot fund buys in the same reply, with a 2%-of-equity
    no-trade band so drift does not churn fees.

Deterministic: no clock, no environment, no randomness; the two graded
executions produce byte-identical action logs.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars
from momentum_zscore import rank_symbols
from rebalance_orders import buy_orders, sell_orders

INITIAL_EXPOSURE = 0.40   # fraction of capital deployed before any signal
REBALANCE_EVERY = 12      # hours between rotations
FIRST_REBALANCE = 12      # first rotation bar (needs 24h vol + 12h drift)
TOP_K = 5                 # symbols held after a rotation
SCORE_GATE = 0.0          # only hold symbols trending up in z terms
MAX_WEIGHT = 0.25         # harness cap: caps.max_weight_bps = 2500


class ZMomentumRotation:
    """Stateful strategy: close history plus a pending buy step."""

    def __init__(self):
        self.history = {}          # symbol -> [close, ...] in arrival order
        self.pending_target = None  # weights whose buy step is due next bar
        self.started = False

    def record_bars(self, batch):
        for bar in batch["bars"]:
            self.history.setdefault(bar["symbol"], []).append(int(bar["c"]))

    def target_weights(self, state):
        """Top-K positive-z symbols, equal weight under the 25% cap."""
        ranked = rank_symbols(self.history)
        chosen = [s for s, score in ranked[:TOP_K] if score > SCORE_GATE]
        if not chosen:
            return {}
        weight = min(MAX_WEIGHT, 1.0 / len(chosen))
        return {symbol: weight for symbol in chosen}

    def initial_weights(self, state):
        """Equal slices of every priced symbol at INITIAL_EXPOSURE total."""
        priced = [
            s["symbol"]
            for s in state.hello["symbols"]
            if state.close(s["symbol"]) is not None
        ]
        if not priced:
            return {}
        weight = min(MAX_WEIGHT, INITIAL_EXPOSURE / len(priced))
        return {symbol: weight for symbol in priced}

    def is_rebalance_bar(self, state, t_rel):
        if t_rel == 0:
            # Only with a warm-up history is bar 0 already scoreable.
            return any(len(c) >= 13 for c in self.history.values())
        if state.warmup_bars > 0:
            return t_rel % REBALANCE_EVERY == 0
        return t_rel >= FIRST_REBALANCE and (t_rel - FIRST_REBALANCE) % REBALANCE_EVERY == 0

    def on_batch(self, state, batch):
        self.record_bars(batch)
        if state.warming_up:
            return []
        t_rel = state.seq - state.warmup_bars

        # Second half of a rotation: buys with the cash the sells settled.
        if self.pending_target is not None:
            target, self.pending_target = self.pending_target, None
            return buy_orders(state, target)

        if not self.started:
            self.started = True
            if not self.is_rebalance_bar(state, t_rel):
                return buy_orders(state, self.initial_weights(state))

        if self.is_rebalance_bar(state, t_rel):
            target = self.target_weights(state)
            sells = sell_orders(state, target)
            if sells:
                self.pending_target = target
                return sells
            return buy_orders(state, target)
        return []


def main():
    strategy = ZMomentumRotation()
    makefun_bars.run(strategy.on_batch)


if __name__ == "__main__":
    main()
