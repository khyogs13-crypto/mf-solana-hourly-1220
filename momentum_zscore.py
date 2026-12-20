"""Volatility-normalised multi-horizon momentum scores for hourly bars.

score(symbol) = weighted mean over horizons L in {3, 6, 12, 24} hours of
    log(close_t / close_{t-L}) / (sigma_24h * sqrt(L))
with weights {1, 2, 2, 1}.  Dividing by realised volatility puts a quiet
asset and a wild memecoin on the same scale: the score reads roughly as
"how many hourly sigmas of drift per hour", so a single gate (score > 0)
separates assets that are actually trending up from noise.
"""

import math
import statistics

HORIZONS = (3, 6, 12, 24)
WEIGHTS = (1.0, 2.0, 2.0, 1.0)
VOL_WINDOW = 24
VOL_FLOOR = 0.0008  # 8 bps/hour: never divide by a near-zero sigma


def hourly_volatility(closes):
    """Population stdev of the last VOL_WINDOW hourly log returns."""
    rets = [
        math.log(closes[-1 - i] / closes[-2 - i])
        for i in range(min(VOL_WINDOW, len(closes) - 1))
    ]
    if len(rets) < 2:
        return VOL_FLOOR
    return max(statistics.pstdev(rets), VOL_FLOOR)


def momentum_zscore(closes):
    """Multi-horizon drift z-score of one symbol, or None without history."""
    if len(closes) < 4:
        return None
    sigma = hourly_volatility(closes)
    total = 0.0
    weight_sum = 0.0
    for horizon, weight in zip(HORIZONS, WEIGHTS):
        if len(closes) > horizon:
            drift = math.log(closes[-1] / closes[-1 - horizon])
            total += weight * drift / (sigma * math.sqrt(horizon))
            weight_sum += weight
    if weight_sum == 0.0:
        return None
    return total / weight_sum


def rank_symbols(history):
    """[(symbol, score)] best first, for every symbol with enough bars."""
    scored = []
    for symbol, closes in history.items():
        score = momentum_zscore(closes)
        if score is not None:
            scored.append((symbol, score))
    scored.sort(key=lambda item: (-item[1], item[0]))
    return scored
