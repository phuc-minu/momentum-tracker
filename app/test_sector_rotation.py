import json
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
import main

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


def bars(slope=1):
    start = datetime(2025, 1, 1, tzinfo=UTC)
    result = []
    for i in range(180):
        day = start + timedelta(days=i)
        if day.weekday() < 5:
            price = 100 + slope * len(result)
            result.append(Candle(timestamp=int(day.timestamp()), open=price, high=price,
                                 low=price-2, close=price, volume=100))
    return result[:120]


def test_indicator_windows_and_unchanged_close():
    rows = bars(0)[:21]
    assert technical_pressure(rows[:14])["mfi"] is None
    rows[-1].volume = 200
    rows[-1].low -= 1
    assert technical_pressure(rows) == dict(mfi=0, cmf=1, obv=0, adl=2200, rvol=2)


def test_rotation_api_alignment_and_partial_failure(monkeypatch):
    monkeypatch.setenv("APP_PASSWORD", "test")
    monkeypatch.setenv("SECTOR_ROTATION_UNIVERSE", json.dumps({
        "sectors": {"Tech": "XLK", "Missing": "BAD"}, "themes": {"Power": ["XLK"]}}))
    data = {"XLK": bars(), "SPY": bars(0), "QQQ": bars(1)}

    class Client:
        api_key = "test"

        async def candles(self, symbol, countback):
            return data[symbol][-countback:][::-1]

    monkeypatch.setattr(main, "FmpClient", Client)
    client = TestClient(main.app)
    assert client.post("/auth/login", json={"password": "test"}).is_success

    def read(count=60):
        response = client.get("/sector-rotation", params={"countback": count})
        assert response.is_success
        return response.json()

    payload = read()
    assert payload["skipped_symbols"] == ["BAD"]
    row = payload["sectors"][0]
    assert row["returns"] == {str(n): round(100*n/(219-n), 4) for n in (1, 5, 10, 20, 60)}
    history = row["history"]
    assert len(history) == 60
    assert all(50 < p["score"] <= 100 and p["qqq_rs"] == 0 for p in history)
    assert history[-1]["rs"] == round(2000/199, 4)
    assert history[-1]["momentum"] == round(history[-1]["rs"] - history[-6]["rs"], 4)
    assert payload["themes"]["Power"][0]["history"] == history
    assert read(14)["sectors"][0]["history"] == history[-14:]
    data["XLK"][-1].volume *= 10
    assert read()["sectors"][0]["history"][:-1] == history[:-1]
    del data["SPY"][-21]
    latest = read()["sectors"][0]["history"][-1]
    assert latest["rs"] is latest["score"] is latest["momentum"] is None
    assert latest["qqq_rs"] == 0
