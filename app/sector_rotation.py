"""Configurable sector rotation analytics with explicit flow provenance."""
import os
import json
import math
from datetime import UTC, datetime
from typing import Protocol

from schemas import Candle

SECTOR_ETFS = {
    "Technology": "XLK", "Energy": "XLE", "Communication Services": "XLC",
    "Healthcare": "XLV", "Financials": "XLF", "Consumer Discretionary": "XLY",
    "Industrials": "XLI", "Materials": "XLB", "Consumer Staples": "XLP",
    "Utilities": "XLU", "Real Estate": "XLRE",
}
THEMATIC_ETFS = {
    "Semiconductors": ["SMH", "SOXX"], "AI Infrastructure": ["AIQ"],
    "Software": ["IGV"], "Cybersecurity": ["CIBR", "HACK"],
    "Electrical Grid": ["GRID"], "Utilities and Power": ["XLU", "VPU"],
    "Nuclear Energy": ["NLR"], "Uranium": ["URA"], "Energy": ["VDE", "XLE"],
    "Aerospace and Defense": ["ITA", "XAR"], "Data Center Infrastructure": ["SRVR"],
}

class FundFlowProvider(Protocol):
    async def flow(self, symbol: str, date: str | None = None) -> dict | None: ...

class UnavailableFundFlowProvider:
    async def flow(self, symbol: str, date: str | None = None) -> dict | None:
        return None

def daily_bars(rows):
    bars = {}
    for bar in rows or []:
        if not isinstance(bar, Candle):
            continue
        try:
            day = datetime.fromtimestamp(bar.timestamp, UTC).date()
        except (OverflowError, OSError, ValueError):
            continue
        if (day.weekday() < 5 and 0 < bar.low <= bar.close <= bar.high
                and math.isfinite(bar.high) and 0 <= bar.volume < 1e20):
            bars[day.isoformat()] = bar
    return bars


def _direction(change):
    return (change > 0) - (change < 0)


def _distribution(bar):
    spread = bar.high - bar.low
    return ((bar.close - bar.low) / spread * 2 - 1) * bar.volume if spread else 0


def technical_pressure(candles: list[Candle]) -> dict:
    result = dict.fromkeys(("mfi", "obv", "cmf", "rvol", "adl"))
    if not candles:
        return result
    result["obv"] = sum(_direction(b.close - a.close) * b.volume
                        for a, b in zip(candles, candles[1:]))
    result["adl"] = round(sum(map(_distribution, candles)), 2)
    if len(candles) >= 15:
        prices = [(b.high + b.low + b.close) / 3 for b in candles[-15:]]
        positive = negative = 0
        for a, b, bar in zip(prices, prices[1:], candles[-14:]):
            if b > a:
                positive += b * bar.volume
            elif b < a:
                negative += b * bar.volume
        if positive + negative:
            result["mfi"] = round(100 * positive / (positive + negative), 2)
    volume = sum(b.volume for b in candles[-20:])
    if len(candles) >= 20 and volume:
        result["cmf"] = round(sum(map(_distribution, candles[-20:])) / volume, 4)
    baseline = sum(b.volume for b in candles[-21:-1])
    if len(candles) >= 21 and baseline:
        result["rvol"] = round(20 * candles[-1].volume / baseline, 3)
    return result


def _pressure_score(bars, metrics, rs):
    """Center at 50. Cap RS at +/-10 points and signed RVOL at 2x."""
    if rs is None or None in metrics.values():
        return None
    volume = sum(b.volume for b in bars[-5:])
    if not volume:
        return None
    obv_trend = sum(_direction(b.close - a.close) * b.volume
                    for a, b in zip(bars[-6:-1], bars[-5:])) / volume
    adl_trend = sum(map(_distribution, bars[-5:])) / volume
    direction = _direction(bars[-1].close - bars[-2].close)
    pressure = (25 * max(-1, min(1, rs / 10)) + 20 * metrics["cmf"]
                + 15 * obv_trend + 15 * (metrics["mfi"] / 50 - 1)
                + 15 * direction * min(1, metrics["rvol"] / 2) + 10 * adl_trend)
    return round(50 + pressure / 2, 2)


def rotation_row(symbol, name, bars, spy, qqq, dates, countback):
    """Use common session offsets so a missing bar never shifts a comparison."""
    def change(series, index, period):
        if index < period:
            return None
        start, end = series.get(dates[index - period]), series.get(dates[index])
        if start and end:
            return 100 * (end.close / start.close - 1)

    def excess(index, benchmark):
        own, reference = change(bars, index, 20), change(benchmark, index, 20)
        if own is not None and reference is not None:
            return round(own - reference, 4)

    returns = {}
    for period in (1, 5, 10, 20, 60):
        value = change(bars, len(dates) - 1, period)
        returns[str(period)] = round(value, 4) if value is not None else None

    history = []
    consecutive = []
    for i, day in enumerate(dates):
        if day in bars:
            consecutive.append(bars[day])
        else:
            consecutive.clear()
        if i < len(dates) - min(countback, 60):
            continue
        metrics = technical_pressure(consecutive)
        rs, previous = excess(i, spy), excess(i - 5, spy)
        momentum = round(rs - previous, 4) if rs is not None and previous is not None else None
        history.append(dict(date=day, rs=rs, qqq_rs=excess(i, qqq), momentum=momentum,
                            score=_pressure_score(consecutive, metrics, rs), **metrics))
    return dict(symbol=symbol, name=name, returns=returns, history=history)


def configured_universe() -> tuple[dict, dict]:
    raw = os.getenv("SECTOR_ROTATION_UNIVERSE", "").strip()
    if not raw:
        return SECTOR_ETFS.copy(), {name: symbols.copy() for name, symbols in THEMATIC_ETFS.items()}
    try:
        configured = json.loads(raw)
    except json.JSONDecodeError:
        return SECTOR_ETFS.copy(), {name: symbols.copy() for name, symbols in THEMATIC_ETFS.items()}
    if not isinstance(configured, dict):
        return SECTOR_ETFS.copy(), {name: symbols.copy() for name, symbols in THEMATIC_ETFS.items()}
    sectors = configured.get("sectors")
    themes = configured.get("themes")
    if not isinstance(sectors, dict) or not isinstance(themes, dict):
        return SECTOR_ETFS.copy(), {name: symbols.copy() for name, symbols in THEMATIC_ETFS.items()}
    clean_sectors = {str(name): str(symbol).upper() for name, symbol in sectors.items() if name and symbol}
    clean_themes = {
        str(name): [str(symbol).upper() for symbol in symbols if symbol]
        for name, symbols in themes.items()
        if name and isinstance(symbols, list)
    }
    return clean_sectors, clean_themes
