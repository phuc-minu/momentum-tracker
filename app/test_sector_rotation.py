import json

from sector_rotation import SECTOR_ETFS, THEMATIC_ETFS, configured_universe, technical_pressure
from schemas import Candle


def test_rotation_universe_covers_requested_sectors_and_themes():
    assert len(SECTOR_ETFS) == 11
    assert SECTOR_ETFS["Technology"] == "XLK"
    assert "SMH" in THEMATIC_ETFS["Semiconductors"]
    assert "SRVR" in THEMATIC_ETFS["Data Center Infrastructure"]


def test_technical_pressure_is_distinct_from_dollar_flow():
    candles = [Candle(timestamp=i, open=10+i, high=11+i, low=9+i, close=10+i, volume=100+i*10) for i in range(25)]
    result = technical_pressure(candles)
    assert set(result) == {"mfi", "obv", "cmf", "rvol", "adl"}
    assert result["mfi"] is not None
    assert "flow" not in result


def test_universe_can_be_configured_without_code_changes(monkeypatch):
    monkeypatch.setenv("SECTOR_ROTATION_UNIVERSE", json.dumps({
        "sectors": {"Technology": "qqq"},
        "themes": {"Custom Theme": ["abc", "def"]},
    }))
    assert configured_universe() == ({"Technology": "QQQ"}, {"Custom Theme": ["ABC", "DEF"]})
