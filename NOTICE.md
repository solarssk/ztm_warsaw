# Transport data and attribution

Reviewed on 28 December 2026. [MIT](LICENSE) covers the project’s software and its own documentation. The integration queries services from Home Assistant. It does not ship a copy of their feeds, operate a feed proxy or grant rights to the providers’ data, services, logos or maps. The providers’ current terms apply independently.

## What supplies each result

| Source | Use in Home Assistant | Credit and terms |
| --- | --- | --- |
| [Transitous](https://transitous.org/sources/) | Stop search, schedules, accessibility, live departures and cancellations. The integration filters by stop and operator and converts times for display. | [API policy](https://transitous.org/api/) for non-commercial open-source projects. Requests identify the project and version. The policy asks clients to coordinate automated or high-volume use. |
| [Warsaw public transport](https://www.ztm.waw.pl/pliki-do-pobrania/dane-rozkladowe/) via [mkuran.pl](https://mkuran.pl/gtfs/) and Transitous | Warsaw timetable. Service alerts are separate from departure forecasts. | Zarząd Transportu Miejskiego w Warszawie, Mikołaj Kuranowski and © OpenStreetMap contributors. ZTM timetable terms apply. Bus shapes use ODbL and the separate alert feed uses CC0 1.0. |
| [Polish Trains, gtfs.kasznia.net](https://gtfs.kasznia.net/) via Transitous | SKM Warszawa and Koleje Mazowieckie schedules and available trip updates. The card calculates time differences. | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The [feed credits](https://transitous.org/sources/) name PKP Polskie Linie Kolejowe S.A., Koleje Mazowieckie – KM sp. z o.o., Mikołaj Kuranowski and © OpenStreetMap contributors. The integration does not access a private SKM vehicle tracking service. |
| [Warszawska Kolej Dojazdowa](https://mkuran.pl/gtfs/) via Transitous | Separate WKD timetable and available trip updates. | The WKD feeds published by Mikołaj Kuranowski are marked [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). Check the current [Transitous feed list](https://transitous.org/sources/) when reusing results. |
| [Miasto Stołeczne Warszawa](https://api.um.warszawa.pl/) via [mkuran.pl](https://mkuran.pl/gtfs/) | Backup bus and tram GPS. Positions are filtered by age and line, matched to trips and used to calculate distances. | [Warsaw reuse terms](https://api.um.warszawa.pl/index.php?opc=5,1,0,0,&wcag=true). The position time is the observation. Attribution includes the feed timestamp and the time HA processed the response, in UTC. The [city portal](https://dane.um.warszawa.pl/) is also checked for maintenance during outages. |
| [Data: zbiorkom.live](https://zbiorkom.live/) | Warsaw only. The [public API](https://api.zbiorkom.live/api6-open/docs) supplies supplemental stop predictions and, when GPS is enabled, GTFS-RT positions and a Warsaw-wide report of current vehicle duties. The integration matches scheduled departures, applies live delays, and can display a cancellation. | [Zbiorkom data licence](https://api.zbiorkom.live/api6-open/license), dated 27 December 2026. The licence is specific to this service. Operator credits in the source feeds also apply. |
| [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright) | Transitous geography and the map shown by Home Assistant. | [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). The Home Assistant map also displays its tile provider’s attribution. |

## Using the data on a dashboard

The integration provides Home Assistant entities, calendars and dashboard cards for household use. It requests only Warsaw data from Zbiorkom. No ads or paywalls are part of the integration.

- Keep [Data: zbiorkom.live](https://zbiorkom.live/) or [Dane: zbiorkom.live](https://zbiorkom.live/) visible and linked beside any data derived from that provider, including a vehicle position, line map or distance. The board and tiles link to Zbiorkom when displaying its updated times or cancellations. A generic pin indicates that Home Assistant can open a matched position from either feed. Trip details display the link alongside supplemental forecasts, cancellations or Zbiorkom vehicle data. If you build your own dashboard or use a native map, add the link alongside the data. A hidden entity attribute alone is insufficient.
- Zbiorkom prohibits cloning its app, wholly model-generated public apps of the kind described in its licence, bulk collection across cities, advertising or commercial content on screens displaying its data, and charging for access to those data. Commercial use requires prior permission. Check the [full terms](https://api.zbiorkom.live/api6-open/license) before reusing data.
- Commercial distribution of MIT software does not include commercial access to Transitous. Check each service independently. No provider endorsement or special permission is claimed.

For network requests, controls and fallback behaviour see [Data coverage](docs/wiki/03-Data-Coverage.md).
