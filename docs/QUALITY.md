# Quality review for 2.1

The [internal checklist](../custom_components/ztm_warsaw/quality_scale.yaml) records a status for each of the 54 [Home Assistant rules](https://developers.home-assistant.io/docs/core/integration-quality-scale/rules/). It covers this HACS integration. Home Assistant has not awarded it a tier.

## How to reproduce the review

1. Use the same commit for the checklist, source and CI reports. Follow [the test instructions](../tests/README.md).
2. Run `pytest tests/test_quality_scale.py`. It checks for missing, repeated and unexpected rules and requires an explanation for every exemption or outstanding item. The development workflow [compares names and tiers](../tests/compat/quality.py) with the actual upstream Hassfest checkout. Neither check judges the substance of a status.
3. Review the evidence below. Inspect any differences on the target commit, including changed behaviour, changed exemptions and gaps between a test environment and a live system. Keep unresolved items in the [review tracker](https://github.com/solarssk/ztm_warsaw/issues/200).
4. Confirm the minimum and stable Core results, coverage, Sonar findings and HACS checks. Distinguish an unavailable beta from a passed beta test. Record any manual or hardware checks separately.

## Evidence by area

| Area | Evidence to inspect |
|---|---|
| Setup, ownership and entity identity | [Entry lifecycle](../tests/e2e/test_e2e_01_install.py), [upgrade tests](../tests/e2e/test_e2e_08_migration.py), [configuration](../tests/test_keyless_flow.py) and [manifest](../custom_components/ztm_warsaw/manifest.json). Compare IDs, subentries, walking time and cleanup across reloads. |
| Polling and recovery | [Timetable](../tests/test_timetable.py), [shared boards](../tests/test_board.py), [supplemental forecasts](../tests/test_predictions.py) and [GPS](../tests/test_gps.py). Check partial failures, duplicates, expiry, retry scope and cancellation separately from a valid empty timetable. |
| Device lifecycle and Repairs | The [two-pole test](../tests/e2e/test_e2e_01_install.py) adds a stop after setup, checks its device, removes it and verifies its sibling. [Shared markers](../tests/e2e/test_e2e_18_map.py) cover ownership changes. Also check missing-location Repairs and remapping on an upgraded line. |
| Privacy and diagnostics | [Diagnostic report](../custom_components/ztm_warsaw/diagnostics.py) and [troubleshooting](wiki/06-Troubleshooting.md). Confirm provider outcomes expire, legacy credentials are scrubbed and no new request is sent. Stop names and IDs remain visible. |
| Documentation and localisation | [Setup](wiki/02-Configuration.md), [coverage](wiki/03-Data-Coverage.md), [examples](wiki/05-Examples.md), [language review](LOCALIZATION.md) and [data terms](../NOTICE.md). Structural checks cannot verify idiomatic translations. |
| Dashboard | [Test procedure](../tests/README.md) for native Lovelace, keyboard, fixed viewport checks, visual comparisons, lifecycle counters, memory and Recorder. Physical tablet observations are separate. |

## Platinum rules

| Rule | Review |
|---|---|
| `async-dependency` | No separate I/O package is installed. The bundled [transport](../custom_components/ztm_warsaw/providers/transport.py) uses asynchronous HTTP, bounded reads and deadlines. Review this exemption if a separate dependency is introduced. |
| `inject-websession` | [client.py](../custom_components/ztm_warsaw/client.py) supplies HA’s pooled session. The [isolation test](../tests/test_integration_imports.py) imports the providers without Home Assistant, reads a timetable through a borrowed session, checks ownership and parses a synthetic GPS message. |
| `strict-typing` | [Strict mypy](../scripts/check_mypy_baseline.py) covers the shipped provider package and HA adapter. Check the [baseline](../.github/mypy-baseline.txt) for new exceptions and the [runtime types](../custom_components/ztm_warsaw/runtime.py) for changes. |

The provider package ships inside the custom component. HACS installs the same directory tree. There is no separate PyPI release or change to the integration's runtime requirements.
