# Roadmap

| To find | Open |
| --- | --- |
| Published versions and downloads | [Releases](https://github.com/solarssk/ztm_warsaw/releases) |
| Changes planned for the next release | [Changelog](https://github.com/solarssk/ztm_warsaw/blob/main/CHANGELOG.md) |
| Work in progress and reported problems | [Issues](https://github.com/solarssk/ztm_warsaw/issues), [Milestones](https://github.com/solarssk/ztm_warsaw/milestones) |
| How a release is built | [Release workflow](https://github.com/solarssk/ztm_warsaw/blob/main/.github/workflows/release.yml) |

## What 2.1 covers

- Missing Warsaw bus and tram forecasts, separate reports for timetables, stop forecasts and GPS, and clearer messages when selecting a stop again.
- One HACS download. The transport code ships inside the integration. No separate Python package, account or manual dependency installation is needed.
- Compatibility checks on the oldest supported and current stable Home Assistant, plus a separate [preview workflow](https://github.com/solarssk/ztm_warsaw/actions/workflows/core-preview.yml) for active betas and development builds.

## Ongoing checks

[Browser tests](https://github.com/solarssk/ztm_warsaw/blob/main/tests/README.md) cover three engines, small screens and repeated card use. Measurements on physical tablets and independent review of the [quality checklist](https://github.com/solarssk/ztm_warsaw/blob/main/docs/QUALITY.md) remain separate work. There is no official Home Assistant quality rating for this custom integration.

Coverage can change with the timetables, predictions and GPS positions available from the [data providers](04-Concepts.md#data-and-privacy).

[Back to the guide](Home.md)
