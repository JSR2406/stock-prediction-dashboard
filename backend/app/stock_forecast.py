"""Deterministic educational forecasts from completed daily close observations.

No provider calls, model loading, random draws or trading recommendations.
Each historical error is measured with only the earlier bars visible.
"""
from datetime import date
from math import ceil, exp, isfinite, log
from statistics import median, mean
import pandas as pd

MIN_HISTORY = 60
LOOKBACK = 20
HOLDOUT = 30


def _trend(prices, horizon):
    returns = [log(b) - log(a) for a, b in zip(prices[-LOOKBACK-1:-1], prices[-LOOKBACK:])]
    return exp(log(prices[-1]) + median(returns) * horizon)


def _quantile(errors, q=.8):
    ordered = sorted(errors)
    position = min(len(ordered)-1, max(0, ceil(len(ordered)*q)-1))
    return ordered[position]


def forecast_stock(frame: pd.DataFrame, symbol: str, as_of: date, horizon: int = 1):
    if not 1 <= horizon <= 7:
        raise ValueError("horizon must be 1–7 observed daily bars")
    if frame.empty or 'Close' not in frame or not isinstance(frame.index, pd.DatetimeIndex):
        return None
    if frame.index.hasnans or frame.index.has_duplicates:
        return None
    ordered = frame.sort_index()
    # A current-day daily candle may still be forming. Use earlier sessions only.
    ordered = ordered[ordered.index.date < as_of]
    try:
        prices = [float(p) for p in ordered['Close']]
    except (TypeError, ValueError):
        return None
    if len(prices) < MIN_HISTORY or not all(isfinite(p) and p > 0 for p in prices):
        return None
    latest = prices[-1]
    last_day = ordered.index[-1].date()
    days_old = (as_of - last_day).days
    points = []
    metrics = []
    for step in range(1, horizon+1):
        # The final HOLDOUT forecast origins are strictly chronological. The
        # evaluation target never enters the forecast input. Fixed model rule,
        # no model selection or optimisation on these observations.
        origins = range(len(prices)-step-HOLDOUT, len(prices)-step)
        errors, baseline_errors = [], []
        for origin in origins:
            prefix = prices[:origin+1]
            actual = prices[origin+step]
            prediction = _trend(prefix, step)
            errors.append(abs(prediction - actual) / prefix[-1])
            baseline_errors.append(abs(prefix[-1] - actual))
        projected = _trend(prices, step)
        radius = _quantile(errors) * latest
        points.append({
            'date': f'Bar +{step}', 'predicted': round(projected, 2),
            'lower': round(max(0., projected-radius), 2), 'upper': round(projected+radius, 2)
        })
        metrics.append({'horizon_bars':step, 'samples':len(errors),
                        'model_mae':round(mean(
                            e*prices[i] for e,i in zip(errors, origins)
                        ), 4),
                        'naive_mae':round(mean(baseline_errors), 4)})
    projection = points[-1]['predicted']
    return {
        'symbol':symbol, 'name':symbol, 'current_price':round(latest, 2),
        'predicted_price':projection, 'change':round(projection-latest, 2),
        'change_percent':round((projection-latest)/latest*100, 2),
        'trend':'up' if projection>latest else 'down' if projection<latest else 'neutral',
        'confidence':None, 'quality':'unrated', 'is_demo':False,
        'model_contributions':{'trailing_median_log_return':100.0}, 'signals':{},
        'forecast':points, 'source':'yahoo_finance_daily_history', 'price_basis':'adjusted_daily_close',
        'source_as_of':last_day.isoformat(), 'source_age_calendar_days':days_old,
        'source_stale':days_old>4,
        'horizon_bars': horizon,
        'interval_method':'80th percentile of historical walk-forward absolute relative errors, scaled to last close; empirical range, not calibrated probability or coverage',
        'validation':{'method':'chronological walk-forward fixed rule; prior closes only; 30 most recent completed forecast origins per horizon; no model selection', 'metrics':metrics},
        'disclaimer':'Educational historical-data projection, not a live quote or investment recommendation. Bar steps do not imply specific exchange session dates.'
    }
