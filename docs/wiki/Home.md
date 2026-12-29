# ZTM Warsaw for Home Assistant

![Warszawski Transport Publiczny](https://raw.githubusercontent.com/solarssk/ztm_warsaw/89e460e/custom_components/ztm_warsaw/brand/logo.png)

*Independent Home Assistant integration for Warsaw public transport.*

Check the next departure at a glance, compare several lines or get a reminder when it’s time to leave.

![Sample departures in the light theme, with large and small tiles in the dark theme](https://raw.githubusercontent.com/solarssk/ztm_warsaw/99e70eca7b7278eb2e57281ce0ad857776915a67/docs/images/board-en.png)

**New to the integration?** [Install](01-Installation.md) → [Choose a stop and line](02-Configuration.md) → [Build a board](05-Examples.md#dashboard-cards)

**Already using 1.2?** [Back up and upgrade](01-Installation.md#upgrading-from-12) or [read the 1.2 guide](https://github.com/solarssk/ztm_warsaw/blob/v1.2.1/README.md).

## Find your way

| I want to… | Start here |
| --- | --- |
| 🚏 Find the right platform or direction | [Stops, stations and lines](02-Configuration.md#choose-a-boarding-place) |
| 🗺️ See supported networks and data sources | [Coverage and connectors](03-Data-Coverage.md) |
| 🚆 Add SKM, KM or WKD | [Rail services](02-Configuration.md#rail-services) |
| 📱 Fit a departure into a dashboard row | [Board and tile layouts](05-Examples.md#dashboard-cards) |
| 🌙 See the last bus and the first one tomorrow | [Night departures](05-Examples.md#night-departures) |
| 📍 Follow a vehicle or check its distance | [GPS settings](02-Configuration.md#vehicle-gps), [Trip details](05-Examples.md#trip-details) |
| 🔔 Get a reminder before leaving | [Automations](05-Examples.md#automations) |
| 🔎 Understand a missing time or pin | [Sensor states](04-Concepts.md#the-status-sensor), [Troubleshooting](06-Troubleshooting.md) |

## What feeds the dashboard?

```mermaid
flowchart LR
  T["Transitous"] -->|Timetable| S["Sensor and calendar"]
  S -->|Scheduled departures| B["Board and tiles"]
  T -->|Estimates and cancellations| B
  Z["mkuran.pl"] -->|Backup positions| G["Vehicle GPS"]
  F["Zbiorkom"] -->|Optional positions and assignments| G
  G -->|Trip pin available| B
  B -->|Open departure| P["Trip details"]
  F -->|Additional stop forecasts| P
  G -->|Matched vehicle| P
  G --> D["Map and distance"]
```

The board, both tiles and trip details use Transitous forecasts first. When a bus or tram forecast is missing, a matching delay or cancellation from Zbiorkom can change the departure shown. The board and trip details link to the source. Neither tile adds a footer. Calendar reminders keep their scheduled times. [How departures work](04-Concepts.md)

[Release plans](07-Roadmap.md), [Contributing](08-Contributing.md), [Source code](https://github.com/solarssk/ztm_warsaw/)
