"""Turn target weights into protocol orders, sells and buys on separate bars.

The harness never lets a sell's proceeds fund a buy in the same reply, so a
rotation is split: one bar sells everything above target, the next bar buys
everything below it with the settled cash.  A 2%-of-equity no-trade band
keeps small drifts from paying the 10 bps fee + 5 bps slippage twice.
"""

BAND_FRACTION = 0.02
MAX_SLIPPAGE_BPS = 1000  # 10%: wide enough for an hourly gap, not a blank cheque
CASH_KEEP = 0.995        # leave a sliver for fees on the buy step


def current_values(state):
    """Quote-unit value of each held position at its latest close."""
    return {
        symbol: state.value(symbol, holding.qty)
        for symbol, holding in state.positions.items()
    }


def sell_orders(state, target_weights):
    """Sell every position down to its target weight (0 = exit fully)."""
    equity = state.equity
    band = int(equity * BAND_FRACTION)
    orders = []
    for symbol, holding in sorted(state.positions.items()):
        value = state.value(symbol, holding.qty)
        target = int(target_weights.get(symbol, 0.0) * equity)
        excess = value - target
        if excess <= band or value <= 0:
            continue
        # Sell the same fraction of the quantity as of the value.
        qty = holding.qty if target <= 0 else holding.qty * excess // value
        if qty > 0:
            orders.append(
                {
                    "side": "sell",
                    "symbol": symbol,
                    "qty": qty,
                    "max_slippage_bps": MAX_SLIPPAGE_BPS,
                }
            )
    return orders


def buy_orders(state, target_weights):
    """Buy every symbol up to its target weight, scaled to the cash on hand."""
    equity = state.equity
    band = int(equity * BAND_FRACTION)
    min_notional = int(state.hello["fees"]["min_notional_quote_units"])
    wanted = {}
    for symbol, weight in sorted(target_weights.items()):
        held = state.positions.get(symbol)
        value = state.value(symbol, held.qty) if held else 0
        room = state.weight_room(symbol)
        deficit = min(int(weight * equity) - value, room)
        if deficit > band:
            wanted[symbol] = deficit
    total = sum(wanted.values())
    budget = int(state.cash * CASH_KEEP)
    if total <= 0 or budget < min_notional:
        return []
    scale = min(1.0, budget / total)
    orders = []
    for symbol, deficit in wanted.items():
        notional = int(deficit * scale)
        if notional >= min_notional:
            orders.append(
                {
                    "side": "buy",
                    "symbol": symbol,
                    "notional_quote_units": notional,
                    "max_slippage_bps": MAX_SLIPPAGE_BPS,
                }
            )
    return orders
