import re
from pathlib import Path

from fastapi.testclient import TestClient

from main import app


STATIC_DIR = Path(__file__).parent / "static"
TEST_PASSWORD = "site-suite-password"


def test_rotation_lazy_load_and_trend_contract():
    html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
    script = (STATIC_DIR / "app.js").read_text(encoding="utf-8")
    for element in ("rotationSummary", "rotationHeat", "rotationMap", "sectorRotationBody",
                    "themeMap", "themeRotationBody", "rotationTrend"):
        assert f'id="{element}"' in html
    assert "flow class" not in html.lower()
    assert html.index("/static/rotation-trend.js?v=__STATIC_VERSION__") < html.index("/static/app.js")
    assert 'if (tabId === "sectorRotationPanel") loadSectorRotation()' in script
    assert "await loadSectorRotation()" not in script
    assert "/sector-rotation?countback=60" in script
    assert "window.renderRotationTrend(payload)" in script


def test_dashboard_shell_and_static_assets_are_served_with_no_cache_headers():
    client = TestClient(app)

    response = client.get("/")

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store, max-age=0"
    assert response.headers["pragma"] == "no-cache"

    html = response.text
    assert "<title>Stock Momentum AI</title>" in html
    assert 'id="loginScreen"' in html
    assert 'id="dashboard"' in html
    assert "PostgreSQL Momentum Candidates" in html
    assert "Put/Call 10D" in html
    assert "Pullback Watch" in html
    assert "Biotech Catalysts" in html
    assert "Future Event Tracker" in html
    assert '<col class="col-toggle" />' in html
    assert '<th class="col-toggle-header"><span class="sr-only">Details</span></th>' in html

    asset_paths = re.findall(r'(?:href|src)="([^"]*/static/[^"]+)"', html)
    assert sorted(asset_paths) == [
        f"/static/app.js?v={_expected_static_version()}",
        f"/static/rotation-trend.js?v={_expected_static_version()}",
        f"/static/styles.css?v={_expected_static_version()}",
    ]
    assert "__STATIC_VERSION__" not in html
    for asset_path in asset_paths:
        asset_response = client.get(asset_path)
        assert asset_response.status_code == 200
        assert asset_response.headers["cache-control"] == "no-store, max-age=0"
        assert asset_response.text.strip()


def test_dashboard_markup_satisfies_javascript_dom_contract():
    html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
    javascript = (STATIC_DIR / "app.js").read_text(encoding="utf-8")

    referenced_ids = set(re.findall(r'document\.querySelector\("#([A-Za-z0-9_-]+)"\)', javascript))
    declared_ids = set(re.findall(r'id="([^"]+)"', html))

    assert referenced_ids
    assert referenced_ids <= declared_ids

    tab_targets = set(re.findall(r'data-tab="([^"]+)"', html))
    assert tab_targets
    assert tab_targets <= declared_ids

    sort_keys = set(re.findall(r'data-sort-key="([^"]+)"', html))
    assert sort_keys == {"rank", "symbol", "sector", "price", "rsi", "score", "growth", "volume", "options"}
    assert 'aria-expanded' in javascript
    assert 'aria-controls' in javascript


def test_auth_flow_protects_dashboard_data_apis(monkeypatch):
    monkeypatch.setenv("APP_PASSWORD", TEST_PASSWORD)
    monkeypatch.setenv("APP_SESSION_SECRET", "site-suite-secret")
    client = TestClient(app)

    assert client.get("/auth/status").json() == {"authenticated": False}

    blocked_response = client.get("/universe")
    assert blocked_response.status_code == 401
    assert blocked_response.json()["detail"] == "Login required"

    bad_login_response = client.post("/auth/login", json={"password": "wrong"})
    assert bad_login_response.status_code == 401

    login_response = client.post("/auth/login", json={"password": TEST_PASSWORD})
    assert login_response.status_code == 200
    assert login_response.json() == {"authenticated": True}
    assert "momentum_session=" in login_response.headers["set-cookie"]
    assert client.get("/auth/status").json() == {"authenticated": True}

    universe_response = client.get("/universe")
    assert universe_response.status_code == 200
    assert universe_response.json()["symbols"]

    logout_response = client.post("/auth/logout")
    assert logout_response.status_code == 200
    assert logout_response.json() == {"authenticated": False}
    assert client.get("/universe").status_code == 401


def test_health_endpoint_exposes_site_runtime_status():
    client = TestClient(app)

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json().keys() == {
        "status",
        "fmp_configured",
        "provider",
        "options_provider",
        "openai_configured",
    }
    assert response.json()["status"] == "ok"
    assert response.json()["provider"] == "fmp"


def _expected_static_version() -> str:
    assets = ("app.js", "styles.css", "rotation-trend.js")
    return str(max(int((STATIC_DIR / asset).stat().st_mtime) for asset in assets))
