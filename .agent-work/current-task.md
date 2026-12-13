# Approved Task Brief

## Plan

Approved implementation plan v1: add a Sector Rotation dashboard to the existing FastAPI/vanilla-JS Momentum AI app, extending the existing FMP integration, adding provider-abstracted fund-flow classifications, technical flow indicators, configurable sector/thematic ETF universes, authenticated endpoints, UI, and deterministic tests.

## Acceptance criteria

- Cover all 11 GICS sector ETFs, SPY, QQQ, and the requested thematic ETF universe.
- Keep the ETF universe configurable without code changes.
- Reuse the existing FMP client and FMP_API_KEY; never expose the key.
- Distinguish reported net flows, estimated net flows, and inferred technical pressure.
- Implement MFI, OBV, CMF, RVOL, and Accumulation/Distribution Line.
- Do not label technical indicators as actual dollar flows.
- Support unavailable authorized fund-flow providers without scraping or fabricated values.
- Add authenticated backend data access and a Sector Rotation navigation tab/dashboard.
- Preserve existing behavior and add meaningful deterministic tests.
- Run `python -m pytest` from `app` and relevant Playwright checks.

## Constraints

- Do not commit, push, stage, or create a pull request.
- Preserve unrelated changes.
- Do not modify workflow instructions or approval requirements.
- Do not expose secrets in source, logs, or responses.

## Validation

- From `app`: `..\\.venv\\Scripts\\python.exe -m pytest`
- Run the existing Playwright checks where dependencies and authentication configuration permit.
