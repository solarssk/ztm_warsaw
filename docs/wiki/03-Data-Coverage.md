# Data coverage and connectors

ZTM Warsaw is designed for Warsaw public transport and the surrounding metropolitan railway network. It does not download the full GTFS archive or require a City of Warsaw API key in 2.0.

![Board, tiles and trip details with example trips](https://raw.githubusercontent.com/solarssk/ztm_warsaw/cecafaba6d44292de38948881c9dd179445e59d8/docs/images/trips-en.jpg)

*Illustrative card data, not a guarantee of current service.*

## Which services can I use?

| Network | Transport | Timetable connector | Predictions | GPS connector |
| --- | --- | --- | --- | --- |
| Warszawski Transport Publiczny (WTP) | Buses, trams, metro | [Transitous](https://transitous.org/) · Warsaw feed | When published for the trip | [zbiorkom.live](https://zbiorkom.live/) · supported Warsaw vehicle positions only |
| Szybka Kolej Miejska (SKM Warszawa) | Suburban rail | Transitous · Polish railway feed | When published | No confirmed coverage |
| Koleje Mazowieckie (KM) | Regional rail, including R and RE services | Transitous · Polish railway feed | When published | No confirmed coverage |
| Warszawska Kolej Dojazdowa (WKD) | Regional rail | Transitous · dedicated WKD and Polish railway feeds | When published | No confirmed coverage |

The city’s [joint ZTM–KM–WKD ticket information](https://warszawa19115.pl/-/wspolny-bilet-ztm-km-wkd/1000) explains why KM and WKD form part of the metropolitan transport network. Only specific railway sections and ticket types are covered by that fare arrangement. The integration displays departures, not ticket validity.

WTP is the public transport network; individual operating companies are not necessarily reported separately by Transitous. The railway source also includes national and interregional operators at Warsaw-area stations, for example PKP Intercity and ŁKA. In the current beta these can appear in the line selector if a scheduled departure has a valid line code. They are not claimed as supported WTP services.

## Why a distant search does not appear

```mermaid
flowchart TD
  A["Public stop name"] --> B["Transitous geocode: Warsaw-area bounding box"]
  B --> C["Allowlisted Warsaw, Polish railway and WKD feed IDs"]
  C --> D["Verify coordinates, exact name and boarding pole"]
  D --> E["Require a unique provider stop or station parent"]
  E --> F["List scheduled lines, destinations and operator"]
```

The bounding box is 51.85–52.65° N, 20.35–21.65° E. It is an approximate service area, not the administrative border or tariff zones 1 and 2. Searches outside it do not offer distant stops; nearby independent bus feeds are also excluded. The Polish railway feed is national, so geography alone does not restrict its operators. A station selected in Warsaw may still have destinations outside the metropolitan area.

Street poles are distinguished by number (`01`, `52`, or an alphanumeric metro identifier). A station parent can include its own platforms; the internal `00` placeholder is not a platform number. New entries use local stable IDs; migrated entries keep their old IDs for existing dashboards and automations. If the match is ambiguous, setup fails rather than guessing.

## Live data, accessibility and vehicle identity

- A green dot is a punctuality forecast, not proof of GPS or accessibility.
- The wheelchair symbol is shown for an individual non-cancelled departure only when Transitous explicitly reports `ACCESSIBLE`. Missing data or `NOT_ACCESSIBLE` in the provider response does not justify a promise about a particular vehicle or stop. Verify access with the operator when it matters.
- GPS uses the Warsaw GTFS-RT **vehicle positions** endpoint only. A map pin can represent a vehicle without a matching departure; the departure card requires the same line and unique trip ID, a fresh position and permission to read the map entity.
- Confirmed positions expire after 90 seconds. Fleet number is not a brigade number; the latter is not supplied by this connector.

## Security and privacy

Requests go to fixed HTTPS endpoints through Home Assistant. The integration does not follow redirects, forward legacy city credentials or use Home Assistant's home coordinates for stop discovery. The User-Agent identifies the project and version, not the household. Requests for boards use registered sensor metadata; the WebSocket handler checks Home Assistant read permissions for the sensor and any returned GPS entity.

Transitous receives your search text and public stop-area coordinates or identifiers. The GPS request is shared for the Warsaw network and does not include your chosen stops or lines. Normal Home Assistant history may retain entity information. Diagnostics redact city credentials but can contain public boarding-place names and identifiers that describe your choices. Review them before sharing publicly.

See [troubleshooting](06-Troubleshooting.md) for missing data and [security reporting](https://github.com/solarssk/ztm_warsaw/blob/main/SECURITY.md) for vulnerabilities.
