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
