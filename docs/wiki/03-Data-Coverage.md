# Data coverage and connectors

ZTM Warsaw is designed for Warsaw public transport and the surrounding metropolitan railway network. It does not download the full GTFS archive or require a City of Warsaw API key.

![Board, tiles and trip details with example trips](https://raw.githubusercontent.com/solarssk/ztm_warsaw/cecafaba6d44292de38948881c9dd179445e59d8/docs/images/trips-en.jpg)

*Illustrative card data, not a guarantee of current service.*

## Which services can I use?

| Network | Transport | Timetable connector | Predictions | GPS connector |
| --- | --- | --- | --- | --- |
| Warszawski Transport Publiczny (WTP) | Buses, trams, metro | [Transitous](https://transitous.org/), Warsaw feed | Transitous on the board and tiles. Additional Zbiorkom forecasts in bus and tram details | [mkuran.pl](https://mkuran.pl/gtfs/) with [Zbiorkom](https://zbiorkom.live/) as backup, Warsaw buses and trams only |
| Szybka Kolej Miejska (SKM Warszawa) | Suburban rail | Transitous, Polish railway feed | When published | No confirmed coverage |
| Koleje Mazowieckie (KM) | Regional rail, including R and RE services | Transitous, Polish railway feed | When published | No confirmed coverage |
| Warszawska Kolej Dojazdowa (WKD) | Regional rail | Transitous, dedicated WKD feed | When published | No confirmed coverage |

The city’s [joint ZTM–KM–WKD ticket information](https://warszawa19115.pl/-/wspolny-bilet-ztm-km-wkd/1000) explains why KM and WKD form part of the metropolitan transport network. Only specific railway sections and ticket types are covered by that fare arrangement. The integration displays departures, not ticket validity.

Choose the WTP stop for city services or the dedicated WKD station for WKD trains. Individual bus operators may share a WTP label. At mainline railway stations, new setups offer SKM Warszawa and Koleje Mazowieckie. Existing selections from earlier betas retain their saved operator. A train may travel beyond the region.

## Why a distant search does not appear

```mermaid
flowchart TD
  A["Public stop name"] --> B["Transitous geocode: Warsaw-area bounding box"]
  B --> C["Allowlisted Warsaw, Polish railway and WKD feed IDs"]
  C --> D["Verify coordinates, exact name and boarding pole"]
  D --> E["Require a unique provider stop or station parent"]
  E --> F["Check county and operator for mainline trains"]
  F --> G["List lines and destinations"]
```

The search window spans 51.85–52.65° N and 20.35–21.65° E. Within that window, the national rail feed must identify the station as being in Warsaw or one of the nine counties in the [Warsaw metropolitan mobility plan](https://omw.um.warszawa.pl/wp-content/uploads/2023/06/SUMP-MW-1.pdf#page=9). Missing county data can prevent a station from appearing. The dedicated WTP and WKD feeds use their own network boundaries within the same window.

Street poles are distinguished by number (`01`, `52`, or an alphanumeric metro identifier). A station parent can include its own platforms; the internal `00` placeholder is not a platform number. New entries use local stable IDs; migrated entries keep their old IDs for existing dashboards and automations. If the match is ambiguous, setup fails rather than guessing.

## Which time does the card show?

The board, both tiles and the calendar use Transitous times. With predictions on, only Transitous estimates and cancellations affect the overview, including the countdown, the order of trips and the walking time filter. A scheduled time alone gives no information about punctuality.

Open a Warsaw bus or tram departure to see any extra forecast or cancellation from the [Zbiorkom stop board](https://api.zbiorkom.live/api6-open/docs). This works with GPS off. For example, a tile can show 14:37 while the details show an expected departure at 14:41. A trip delayed only according to Zbiorkom drops off the overview at its scheduled time.

The public stop name and number must match at a single location within 35 metres. A forecast needs one departure with the same line, destination, mode and scheduled instant on both boards. The duty must agree when supplied. If a match is ambiguous, the service fails or the provider reports only a scheduled time, the timetable remains available without a green dot. A green dot means the reported time differs from the schedule by less than a minute. Only the displayed time is rounded. An open dialog follows the exact departure time and can wait up to one minute for a fresh reading if a delay grows.

Rail and metro retain their Transitous predictions. The integration has no vehicle location feed for these services. It omits the missing GPS message in their trip details.

## Live data, accessibility and vehicle identity

- A green dot is a punctuality forecast, not proof of GPS or accessibility.
- A wheelchair symbol confirms access for that departure only. The timetable supplies the initial status. For a live, readable vehicle on that exact trip, an explicit GTFS-RT accessibility value takes precedence. An unknown or negative override hides the icon. An omitted value leaves the timetable status unchanged. Cancelled trips never show the icon. Check with the operator if you need assistance boarding.
- Vehicle positions come from [Miasto Stołeczne Warszawa](https://api.um.warszawa.pl/) via mkuran.pl or Zbiorkom. Vehicle pins include the UTC feed timestamp in their attribution. The distance sensor includes it only when a fresh vehicle position matches the departure.
- With GPS enabled, one shared request fetches vehicle positions from mkuran.pl. A unique dated trip ID links a vehicle to a departure. When the request fails or the data expires, the integration requests Warsaw vehicle positions with trip updates and current duty information from Zbiorkom. It switches the entire fleet back on the next successful primary update.
- The backup reports identify the same bus or tram by mode, fleet number and line. The service day, start time, duty and destination must identify one trip in the loaded timetable. This works even on the last trip or when vehicles start in opposite directions at the same time. A time such as 24:45 belongs to the previous service day.
- Some night bus runs start at the depot in one timetable and at the first passenger stop in the other. When the exact match fails, the backup can use a recent board from the same verified stop. Both boards must agree on one scheduled departure, line and destination. The vehicle duty must match the second board. Only one of the original start time and duty may differ, with a maximum start difference of 20 minutes. Both starts must precede or coincide with boarding. Conflicting matches are rejected. This extra check uses the card’s existing one-minute cache, so it requires a recent prediction lookup and can take another GPS poll. It never turns a timetable into a live forecast.
- Before departure, a pin can show the assigned vehicle finishing an earlier trip on the same line. The later assignment must explicitly identify the same vehicle and GPS timestamp, with a matching service day, start time and duty. The earlier destination can differ. The optional `Upcoming trip IDs` attribute lists confirmed later trips separately from the current `Trip ID`. A withdrawn assignment disappears on the next update.
- If the reports differ by more than 30 seconds, the current destination differs for that trip or the trip is ambiguous, a fresh position can still appear on the line map. The trip and distance stay unconfirmed. Position and duty evidence expire after 90 seconds.
- The board and both tile sizes show a pin when a position less than 90 seconds old matches that trip and line, regardless of the feed. A vehicle on the same line alone is insufficient. Trip details label backup matches and keep the timetable’s accessibility information. The map pin carries `Trip match: schedule` while the match is valid. Reading a position on the departure card requires permission to read the map entity.
- During backup operation, cleanup of old map entries requires two distinct snapshots. Each time, the line must have at least one GPS position and the duty report must include every vehicle with a position. A vehicle listed in either report keeps its registration. User customizations are preserved.

## Security and privacy

Requests go to fixed HTTPS endpoints through Home Assistant. The integration does not follow redirects, forward legacy city credentials or use Home Assistant's home coordinates for stop discovery. The User-Agent identifies the project and version, not the household. Requests for boards use registered sensor metadata; the WebSocket handler checks Home Assistant read permissions for the sensor and any returned GPS entity.

Transitous receives your search text and public stop-area coordinates or identifiers. For missing Warsaw bus and tram forecasts, Zbiorkom receives a small bounding box around the public stop and its provider-specific ID. This can happen even with GPS disabled. Disable predictions on the card to avoid these lookups. The integration shares a live board for one minute and caches the resolved ID for up to a day. GPS requests cover the Warsaw network and exclude your chosen stops and lines. If both position feeds fail, the integration also checks [Warsaw’s open data portal](https://dane.um.warszawa.pl/) for a maintenance notice at most once every ten minutes. The portal and both GPS providers can see the request IP and integration version. The check uses no API key and sends no selections. Normal Home Assistant history may retain entity information. Diagnostics redact city credentials but can contain public boarding-place names and identifiers that describe your choices. Review them before sharing publicly.

Read the [source credits and terms](https://github.com/solarssk/ztm_warsaw/blob/main/NOTICE.md). Keep [Data: zbiorkom.live](https://zbiorkom.live/) visible beside derived times, map pins and distances in your own views.

See [troubleshooting](06-Troubleshooting.md) for missing data and [security reporting](https://github.com/solarssk/ztm_warsaw/blob/main/SECURITY.md) for vulnerabilities.
