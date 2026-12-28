# Testing 2.x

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

## Upcoming Home Assistant releases

[Home Assistant previews](../.github/workflows/core-preview.yml) runs on Tuesdays and Fridays, on manual dispatch and when its own workflow or compatibility tests change. The beta check uses the latest non-yanked beta wheel for a series newer than the latest stable Core. If none exists, the install and smoke step is skipped and the job summary says so. The development check records the exact upstream commit, compares the quality rules with Hassfest and installs that checkout. Both channels reuse the native smoke with synthetic data. Rolling dependencies stay on separate disposable runners with read-only permissions. Stable release tests still use their hash locks.

## Phone and tablet checks

Use the CI step **Check phone and tablet layouts in Chromium, WebKit and Firefox** with the same pinned HA frontend as the Chrome smoke test. For a local Linux run, install Chrome and Node 20 or newer. From the repository root, prepare the dependencies once.

```sh
python -m pip install --no-deps --only-binary=:all: --require-hashes -r tests/frontend/requirements.txt --target /tmp/ztm-lovelace
npm ci --prefix tests/frontend --ignore-scripts --no-audit --no-fund
node tests/frontend/node_modules/playwright-core/cli.js install --with-deps chromium webkit firefox
node tests/frontend/lovelace.mjs /tmp/ztm-lovelace/hass_frontend --mobile
```

The test prints engine versions and uses simulated 360 × 800 and 768 × 1024 screens. Each screen exercises a Sections board and both tile sizes in light and dark mode. Text is enlarged by 25% on the rendered destination and clock. The test uses a local map placeholder to check the selected entity and its removal at 90 seconds without contacting a tile service. It exercises Enter, Space and Escape. The provider, clock, states and connection are synthetic.

Each lifecycle run counts requests, render calls with unchanged inputs, outstanding card timers, listener calls after removal and remaining hosts. Firefox uses a touch viewport because Playwright does not support mobile mode there. The separate Recorder test uses a real in-memory database and compares the departure sensor's history after ten identical coordinator updates and one change.

### Visual and memory checks

The pinned Chromium browser captures six synthetic phone views after the late GPS update. The board and both tile sizes have light and dark [PNG references](frontend/references). Size changes fail. Up to 0.1% of pixels may differ by more than 24 in any colour channel. A light-versus-dark control must fail the similarity test. Compare the actual files from `browser-results/` against the references before changing a baseline. To approve a deliberate change, replace only the reviewed PNGs from the Linux runner and rerun. CI never rewrites references. The test does not compare third-party map tiles.

On both viewports, Chromium collects garbage after 5, 10 and 15 complete mount, update, hide, show and removal cycles. The first sample is warm. The last must stay within 10 DOM nodes and two listeners of it and retain less than 4 MiB of additional JavaScript heap. These are regression limits for a simulated dashboard. The workflow retains PNGs and both JSON measurements in the `browser-results` artifact for seven days.

### Physical tablet verification

Use a test dashboard with the same cards, a fixed browser version and a consistent set of lines. Record the device, OS, browser, WebView version if applicable, and dashboard layout. In the browser’s memory profiler, capture the same page after warm-up, then after 10 and 30 trips between the dashboard and an empty view, opening and closing details each time. Collect garbage before comparing samples where available. Repeat with the card removed. Report retained nodes, heap and any sustained growth against the control. Keep raw heap dumps private. A viewport test alone cannot establish physical memory or battery use.
