"""Configurable sector rotation analytics with explicit flow provenance."""
import os
import json
from dataclasses import dataclass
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

def _values(candles):
    return [float(c.close) for c in candles]

def _money_flow(c):
    return ((c.high + c.low + c.close) / 3) * c.volume

def technical_pressure(candles: list[Candle]) -> dict:
    if not candles:
        return {"mfi": None, "obv": None, "cmf": None, "rvol": None, "adl": None}
    recent = candles[-14:]
    positive = negative = 0.0
    for previous, current in zip(candles[-15:-1], recent):
        flow = _money_flow(current)
        if current.close >= previous.close: positive += flow
        else: negative += flow
    mfi = 100 * positive / (positive + negative) if positive + negative else 50.0
    obv = 0.0
    adl = 0.0
    for previous, current in zip(candles[:-1], candles[1:]):
        obv += current.volume if current.close >= previous.close else -current.volume
        spread = current.high - current.low
        adl += ((2 * current.close - current.high - current.low) / spread * current.volume) if spread else 0
    window = candles[-20:]
    volume_avg = sum(c.volume for c in window[:-1]) / max(1, len(window) - 1)
    rvol = candles[-1].volume / volume_avg if volume_avg else None
    cmf_volume = sum(c.volume for c in window)
    cmf = sum(((2*c.close-c.high-c.low)/(c.high-c.low)*c.volume) if c.high != c.low else 0 for c in window) / cmf_volume if cmf_volume else None
    return {"mfi": round(mfi, 2), "obv": round(obv, 2), "cmf": round(cmf, 4) if cmf is not None else None, "rvol": round(rvol, 2) if rvol is not None else None, "adl": round(adl, 2)}

def rotation_row(symbol: str, name: str, candles: list[Candle], benchmark: list[Candle], flow: dict | None = None) -> dict:
    prices = _values(candles)
    bench = _values(benchmark)
    ret = (prices[-1] / prices[0] - 1) * 100 if len(prices) > 1 and prices[0] else None
    bench_ret = (bench[-1] / bench[0] - 1) * 100 if len(bench) > 1 and bench[0] else None
    return {"symbol": symbol, "name": name, "return_pct": round(ret, 2) if ret is not None else None,
            "relative_strength_pct": round(ret - bench_ret, 2) if ret is not None and bench_ret is not None else None,
            "flow": flow, "flow_classification": (flow or {}).get("classification", "unavailable"),
            "technical_pressure": technical_pressure(candles)}

def configured_universe() -> tuple[dict, dict]:
    raw = os.getenv("SECTOR_ROTATION_UNIVERSE", "").strip()
    if not raw:
        return SECTOR_ETFS.copy(), {name: symbols.copy() for name, symbols in THEMATIC_ETFS.items()}
    try:
        configured = json.loads(raw)
    except json.JSONDecodeError:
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
