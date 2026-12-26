# ZTM Warsaw · Home Assistant

![Warszawski Transport Publiczny](https://raw.githubusercontent.com/solarssk/ztm_warsaw/89e460e/custom_components/ztm_warsaw/brand/logo.png)

*Independent Home Assistant integration for Warsaw public transport.*

Check the next departure at a glance, compare several lines or get a reminder when it’s time to leave.

![Sample departures in the light theme, with large and small tiles in the dark theme](https://raw.githubusercontent.com/solarssk/ztm_warsaw/99e70eca7b7278eb2e57281ce0ad857776915a67/docs/images/board-en.png)

**New to 2.0?** [Install](Installation.md) → [Choose a stop and line](Configuration.md) → [Build a board](Examples.md#dashboard-cards)

**Already using 1.2?** [Back up and upgrade](Installation.md#upgrading-from-12) or [read the 1.2 guide](https://github.com/solarssk/ztm_warsaw/blob/v1.2.1/README.md).

## Find your way

| I want to… | Start here |
| --- | --- |
| 🚏 Find the right platform or direction | [Stops, stations and lines](Configuration.md#choose-a-boarding-place) |
| 🗺️ See supported networks and data sources | [Coverage and connectors](Data-Coverage.md) |
| 🚆 Add SKM, KM or WKD | [Rail services](Configuration.md#rail-services) |
| 📱 Fit a departure into a dashboard row | [Board and tile layouts](Examples.md#dashboard-cards) |
| 🌙 See the last bus and the first one tomorrow | [Night departures](Examples.md#night-departures) |
| 📍 Follow a vehicle or check its distance | [GPS settings](Configuration.md#vehicle-gps) · [Trip details](Examples.md#trip-details) |
| 🔔 Get a reminder before leaving | [Automations](Examples.md#automations) |
| 🔎 Understand a missing time or pin | [Sensor states](Concepts.md#the-status-sensor) · [Troubleshooting](Troubleshooting.md) |

## What feeds the dashboard?

```mermaid
flowchart LR
  T["Transitous"] -->|Timetable| S["Sensor and calendar"]
  S -->|Scheduled departures| B["Board and tiles"]
  T -->|Estimates and cancellations| B
  Z["zbiorkom.live"] -->|Optional positions| G["Vehicle GPS"]
  G -->|Matched trip| B
  G --> D["Map and distance"]
```

A delay changes the estimate you see on the card. A calendar reminder keeps its scheduled time. [How departures work](Concepts.md)

[Release plans](Roadmap.md) · [Contributing](Contributing.md) · [Source code](https://github.com/solarssk/ztm_warsaw/)
