# 🚍 Warsaw Public Transport (ztm_warsaw)

This integration displays in Home Assistant when the next bus, tram or train of **one line leaves one stop pole in Warsaw**. Version 2.0 uses Transitous for timetables and optional zbiorkom.live positions for vehicles. For each line at a stop it creates a sensor that you can put on a dashboard and use in automations, for example one that tells you when to leave.

| You get | How |
|---|---|
| The next departure and the three after it | a sensor per stop |
| What is going on, in words | a *Status* sensor ("No more departures today") |
| The first and the last departure of the day | attributes of the sensor |
| Stops and vehicles on the map (vehicles optional) | one pin for each pole and each vehicle with recent GPS data |
| The whole day in the calendar (optional) | a calendar entity |

The sensor and calendar use scheduled times. The [departure board](3.-Examples#dashboard-cards) also shows live predictions and cancellations when available.

## Quick start

1. Install **Warsaw Public Transport** through Marketplace (Home Assistant 2026.11+) or HACS (older versions), following [Installation](0.-Installation).
2. Open **Settings → Devices & Services → Add Integration → Warsaw Public Transport**.
3. Search by stop name, select the boarding place and choose a line.
4. Add **ZTM Warsaw** to your dashboard. For a map or distance sensor, choose **Configure** on the line.

**Upgrading from 1.2?** Back up Home Assistant first. The update removes saved city credentials and keeps your lines and stops.

Details: [Installation](0.-Installation) and [Configuration](1.-Configuration).

## Pages

| Page | What is in it |
|---|---|
| [Installation](0.-Installation) | Marketplace, HACS or manual installation, updating |
| [Configuration](1.-Configuration) | Adding stops, walking time, vehicle GPS and upgrading from 1.x |
| [Concepts](2.-Concepts) | Stop ID and pole, the service day, what each entity shows |
| [Examples](3.-Examples) | Dashboard cards, automations and ideas to copy |
| [Troubleshooting](4.-Troubleshooting) | Questions people ask, states, messages, diagnostics |
| [Roadmap](5.-Roadmap) | Where plans and changes are written down |
| [Contributing](6.-Contributing) | Bug reports, pull requests, security reports |

The front page of the project, with screenshots, is the [README](https://github.com/solarssk/ztm_warsaw#readme). This wiki is published from the repository (`docs/wiki/`); edit the files there, not in the wiki's web interface.
