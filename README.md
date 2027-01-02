<h1 align="center">ZTM Warsaw for Home Assistant</h1>

<p align="center">
  🇬🇧 <strong>English</strong> · 🇵🇱 <a href="README.pl.md">Polski</a> · 🇺🇦 <a href="README.uk.md">Українська</a> · 🇷🇺 <a href="README.ru.md">Русский</a> · 🇩🇪 <a href="README.de.md">Deutsch</a> · 🇪🇸 <a href="README.es.md">Español</a> · 🇫🇷 <a href="README.fr.md">Français</a> · 🇮🇹 <a href="README.it.md">Italiano</a>
</p>

<p align="center"><strong>Is there time to walk to your stop? Check Warsaw departures, delays and vehicle locations from your Home Assistant dashboard.</strong></p>

![Departure board and two tile sizes with sample data](docs/images/board-en.png)

<p align="center"><a href="#-quick-start"><strong>Quick start</strong></a> &nbsp;·&nbsp; <a href="#-features"><strong>Features</strong></a> &nbsp;·&nbsp; <a href="#-on-your-dashboard"><strong>On your dashboard</strong></a> &nbsp;·&nbsp; <a href="#-upgrading-from-12"><strong>Upgrading from 1.2</strong></a> &nbsp;·&nbsp; <a href="#-guides-in-english"><strong>Guides in English</strong></a></p>

<p align="center">
  <a href="https://github.com/solarssk/ztm_warsaw/releases"><img src="https://img.shields.io/github/v/release/solarssk/ztm_warsaw?include_prereleases&label=release&color=066fd1" alt="release"></a>
  &nbsp;
  <a href="https://hacs.xyz/"><img src="https://img.shields.io/badge/HACS-Default-41BDF5" alt="HACS Default"></a>
  &nbsp;
  <img src="https://img.shields.io/badge/Home%20Assistant-2026.1%2B-41BDF5?logo=homeassistant&logoColor=white" alt="Home Assistant 2026.1+">
  &nbsp;
  <a href="LICENSE"><img src="https://img.shields.io/github/license/solarssk/ztm_warsaw" alt="License: MIT"></a>
</p>

> This guide covers 2.x. Still on 1.x? [Open the 1.2 guide](https://github.com/solarssk/ztm_warsaw/blob/v1.2.1/README.md)

## 🚀 Quick start

1. Install **Warsaw Public Transport** from Marketplace or HACS and restart Home Assistant.
2. Go to **Settings → Devices & services → Add integration** and select **Warsaw Public Transport**.
3. Search for a stop or station, choose the boarding place and line, then add the **ZTM Warsaw** card to your dashboard. No API key or YAML required.

## ✨ Features

| Feature | What you can do |
| --- | --- |
| 🚋 **City transport** | Combine buses, trams and metro lines from several stops on one board. |
| 🚆 **Rail** | Select a station for SKM, Koleje Mazowieckie (R and RE) or WKD. Live estimates depend on the trip. |
| 🚶 **Walking time** | Set the minutes you need to reach each stop to skip departures you cannot catch. |
| 🔔 **Automations** | Use the timetable calendar for a reminder eight minutes before a scheduled departure. |

**Coverage:** WTP buses, trams and metro, plus SKM, Koleje Mazowieckie and WKD. [Transitous](https://transitous.org/) supplies the timetable and available predictions. With GPS enabled, [Zbiorkom](https://zbiorkom.live/) supplies positions and trip assignments. [mkuran.pl](https://mkuran.pl/gtfs/) can fill gaps with fresh positions. If both GPS feeds fail, the integration checks [Warsaw’s open data portal](https://dane.um.warszawa.pl/) for a maintenance notice. [See the supported networks, search restrictions and limitations](docs/wiki/03-Data-Coverage.md).

With predictions enabled, a visible card sends the public stop area and stop ID to Zbiorkom when Transitous lacks a bus or tram forecast. It also sends them when the board includes a Warsaw night bus that has not been cancelled, even if Transitous already provides a forecast. Both requests can occur with GPS off. With GPS enabled, the integration checks the stop area and stop ID with Zbiorkom near night bus departures, even when the dashboard is closed.

## 📱 On your dashboard

Choose a **small tile** for one row or a **large tile** for two. Use the **board** to compare up to 20 departures. Filter by destination, keep the height fixed or include tomorrow’s trips.

The board, both tiles and trip details use Transitous forecasts first. When a bus or tram forecast is missing, a matching delay or cancellation from Zbiorkom can change the departure shown. The source link appears only in trip details.

## 🕘 Trip details

![Bus 101 with a wheelchair symbol and a map, a delayed S1 train and a night board](docs/images/trips-en.jpg)

*Sample data* · © [OpenStreetMap](https://www.openstreetmap.org/copyright) · [VersaTiles](https://versatiles.org/)

On the left, the wheelchair symbol beside the stop means the timetable lists this **101** trip as wheelchair accessible. A missing symbol does not rule out access. With live predictions enabled, you can hide the symbol in the card editor.

Tap **S1** to see how a five-minute delay moves the departure from **08:21 to 08:26**. Choose up to five later trips. The night board marks the last departure today and labels tomorrow’s trips.

## 📍 Vehicle locations

A **green dot** means the estimate is on time. A **pin** means a recent position matches the trip. Enable vehicle pins or distance sensors in the line settings. KM and WKD can show estimates without a vehicle map.

## 🔄 Upgrading from 1.2

Back up Home Assistant before updating. Stops, walking times and entity IDs carry over. The upgrade clears the city API key from converted entries. Older backups and skipped legacy entries may still contain it, for example if an entry was disabled or could not be grouped by line. If asked, select the same boarding place again. Restore your backup to return to 1.x.

## 🩺 Troubleshooting

Still seeing an old card? Remove any standalone copy from dashboard resources and reload the page. If live data is missing, the board uses scheduled times.

## 📚 Guides in English

- [Install or update](docs/wiki/01-Installation.md)
- [Add a stop or train](docs/wiki/02-Configuration.md)
- [Remove a stop, a line or the integration](docs/wiki/02-Configuration.md#removal)
- [Understand sensors](docs/wiki/04-Concepts.md)
- [Set up cards and alerts](docs/wiki/05-Examples.md)
- [Check GPS and missing data](docs/wiki/06-Troubleshooting.md)
- [2.x](docs/wiki/Home.md) · [Wiki](https://github.com/solarssk/ztm_warsaw/wiki) · [CHANGELOG](CHANGELOG.md)

## 🧑‍💻 Contributing and security

Ideas, bug reports and pull requests are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md). To report a vulnerability, see [SECURITY.md](SECURITY.md).

<p align="center">
  <a href="https://github.com/solarssk/ztm_warsaw/actions/workflows/ci.yml"><img src="https://github.com/solarssk/ztm_warsaw/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  &nbsp;
  <a href="https://codecov.io/gh/solarssk/ztm_warsaw"><img src="https://codecov.io/gh/solarssk/ztm_warsaw/graph/badge.svg" alt="Codecov"></a>
  &nbsp;
  <a href="https://sonarcloud.io/summary/new_code?id=solarssk_ztm_warsaw"><img src="https://sonarcloud.io/api/project_badges/measure?project=solarssk_ztm_warsaw&metric=alert_status" alt="Quality Gate Status"></a>
  &nbsp;
  <a href="https://securityscorecards.dev/viewer/?uri=github.com/solarssk/ztm_warsaw"><img src="https://api.securityscorecards.dev/projects/github.com/solarssk/ztm_warsaw/badge" alt="OpenSSF Scorecard"></a>
</p>

## 🙌 Data and acknowledgments

**Data sources** · [Transitous](https://transitous.org/sources/) · © [OpenStreetMap](https://www.openstreetmap.org/copyright) · [mkuran.pl](https://mkuran.pl/gtfs/) · [Zbiorkom](https://zbiorkom.live/) · [Miasto Stołeczne Warszawa](https://api.um.warszawa.pl/)

Thanks to Dominik for building [Zbiorkom](https://zbiorkom.live/) and sharing the data! Before leaving home, passengers can check Home Assistant to see where their bus is and whether it’s expected to arrive on time.

<details>
<summary>Project history and 1.x credits</summary>

Data: the City of Warsaw (**Miasto Stołeczne Warszawa**) and the Warsaw Public Transport Authority (**Zarząd Transportu Miejskiego**, ZTM), via the City's open data portal ([dane.um.warszawa.pl](https://dane.um.warszawa.pl)), under the [Creative Commons Attribution](https://creativecommons.org/licenses/by/4.0/) licence.

I developed the integration’s concept, features, structure and approach to the City of Warsaw’s public API. I am not a professional Python developer, but my understanding of the basics allowed me to plan how the project should work.

I used ChatGPT to help with syntax, debugging and implementation details. I made the decisions about the project’s design and behaviour myself.

Thanks to [@peetereczek](https://github.com/peetereczek/ztm), whose earlier project inspired me. This integration was built from scratch as an independent project.

You are welcome to help develop the project by suggesting ideas, reporting bugs or submitting improvements.

</details>

### 📈 Installation history

[![Reported installations](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fanalytics.home-assistant.io%2Fcustom_integrations.json&query=%24.ztm_warsaw.total&label=Reported%20installations&color=066fd1&logo=homeassistant&logoColor=white&cacheSeconds=21600)](https://analytics.home-assistant.io/custom_integrations.json)

![Daily reported installations of ZTM Warsaw in Home Assistant](https://raw.githubusercontent.com/solarssk/ztm_warsaw/refs/heads/docs/installation-stats/installations.svg)

[Home Assistant Analytics](https://www.home-assistant.io/integrations/analytics/) counts installations that opt in to sharing integration usage data. One installation can serve several people. The chart updates daily.

[Daily totals](https://github.com/solarssk/ztm_warsaw/blob/docs/installation-stats/history.json)

## 📄 License

The project’s code and documentation use the [MIT licence](LICENSE). Data and API access have [separate terms](NOTICE.md). If you build your own card or map, keep [Data: zbiorkom.live](https://zbiorkom.live/) visible next to the data from Zbiorkom.
