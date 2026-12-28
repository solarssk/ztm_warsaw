# Testing 2.0

Install the tools in a virtual environment using the pinned dependencies in `.github/locks/test.txt`.
Run the following commands at the repository root.

```sh
python -m pytest --cov --cov-report=term-missing
python scripts/check_mypy_baseline.py
ruff check .
node --test --experimental-test-coverage tests/frontend/card.test.mjs
```

## Home Assistant

- [Installation](e2e/test_e2e_01_install.py) covers the config flow, entity registry, calendar events, diagnostics, service interruptions and recovery.
- [Migration](e2e/test_e2e_08_migration.py) recreates the entries and cached stop metadata left by 1.x. Check that entity IDs, walking time and GPS preferences survive a second load and credentials disappear.
- [Provider fixtures](compat/transitous_fixture.py) supply synthetic departures and vehicle positions. Keep network access blocked. Never use a private HA backup or a real token.

Run `python -m tests.compat.native_smoke` in the current Core environment from `.github/locks/ha-current.txt`. CI also tests the minimum supported Core and renders the card in native Lovelace.

## Phone and tablet checks

Use the CI step **Check phone and tablet layouts in Chromium and WebKit** with the same pinned HA frontend as the Chrome smoke test. For a local Linux run, install Chrome and Node 20 or newer. From the repository root, prepare the dependencies once.

```sh
python -m pip install --no-deps --only-binary=:all: --require-hashes -r tests/frontend/requirements.txt --target /tmp/ztm-lovelace
npm ci --prefix tests/frontend --ignore-scripts --no-audit --no-fund
node tests/frontend/node_modules/playwright-core/cli.js install --with-deps webkit
node tests/frontend/lovelace.mjs /tmp/ztm-lovelace/hass_frontend --mobile
```

The test prints engine versions and uses simulated 360 × 800 and 768 × 1024 screens. Each screen exercises a Sections board and both tile sizes in light and dark mode. Text is enlarged by 25% on the rendered destination and clock. The test uses a local map placeholder to check the selected entity and its removal at 90 seconds without contacting a tile service. It exercises Enter, Space and Escape. The provider, clock, states and connection are synthetic.

Each lifecycle run counts requests, render calls with unchanged inputs, outstanding card timers, listener calls after removal and remaining hosts. These are behavioural checks. They do not measure heap usage or battery life on a physical device. The separate Recorder test uses a real in-memory database and compares the departure sensor's history after ten identical coordinator updates and one change.
