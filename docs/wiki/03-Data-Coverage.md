# Data coverage and connectors

ZTM Warsaw is designed for Warsaw public transport and the surrounding metropolitan railway network. It does not download the full GTFS archive or require a City of Warsaw API key.

![Board, tiles and trip details with example trips](https://raw.githubusercontent.com/solarssk/ztm_warsaw/cecafaba6d44292de38948881c9dd179445e59d8/docs/images/trips-en.jpg)

*Illustrative card data, not a guarantee of current service.*

## Which services can I use?

| Network | Transport | Timetable connector | Predictions | GPS connector |
| --- | --- | --- | --- | --- |
| Warszawski Transport Publiczny (WTP) | Buses, trams, metro | [Transitous](https://transitous.org/), Warsaw feed | Transitous, plus matched bus and tram forecasts | [Zbiorkom](https://zbiorkom.live/) with [mkuran.pl](https://mkuran.pl/gtfs/) as backup, Warsaw buses and trams only |
| Szybka Kolej Miejska (SKM Warszawa) | Suburban rail | Transitous, Polish railway feed | When published | No confirmed coverage |
| Koleje Mazowieckie (KM) | Regional rail, including R and RE services | Transitous, Polish railway feed | When published | No confirmed coverage |
| Warszawska Kolej Dojazdowa (WKD) | Regional rail | Transitous, dedicated WKD feed | When published | No confirmed coverage |

The city’s [joint ZTM–KM–WKD ticket information](https://warszawa19115.pl/-/wspolny-bilet-ztm-km-wkd/1000) explains why KM and WKD form part of the metropolitan transport network. Only specific railway sections and ticket types are covered by that fare arrangement. The integration displays departures, not ticket validity.

Choose the WTP stop for city services or the dedicated WKD station for WKD trains. Individual bus operators may share a WTP label. At mainline railway stations, new setups offer SKM Warszawa and Koleje Mazowieckie. Existing selections from earlier betas retain their saved operator. A train may travel beyond the region.

## Why a distant search does not appear

```mermaid
flowchart TD
  A["Public stop name"] --> B["Local Transitous map catalog"]
  B --> C["Allowlisted Warsaw, Polish railway and WKD feed IDs"]
  C --> D["Verify coordinates, exact name and boarding pole"]
  D --> E["Require a unique provider stop or station parent"]
  E --> F["Validate mainline operator and county via Transitous"]
  F --> G["List lines and destinations"]
```

The search window spans 51.85–52.65° N and 20.35–21.65° E. Within that window, the national rail feed must identify the station as being in Warsaw or one of the nine counties in the [Warsaw metropolitan mobility plan](https://omw.um.warszawa.pl/wp-content/uploads/2023/06/SUMP-MW-1.pdf#page=9). Missing county data can prevent a station from appearing. The dedicated WTP and WKD feeds use their own network boundaries within the same window.

Street poles are distinguished by number (`01`, `52`, or an alphanumeric metro identifier). A station parent can include its own platforms; the internal `00` placeholder is not a platform number. New entries use local stable IDs; migrated entries keep their old IDs for existing dashboards and automations. If the match is ambiguous, setup fails rather than guessing.

## Which time does the card show?

Transitous forecasts and cancellations take priority on the board and both tiles. A confirmed delay keeps the trip visible past its scheduled time while the forecast remains current and the walking filter allows it. Sensors and calendars keep their scheduled times.

For buses and trams, a matching forecast or cancellation from the [Zbiorkom stop board](https://api.zbiorkom.live/api6-open/docs) can fill gaps even with GPS off. If only Zbiorkom reports that a 14:37 bus is due at 14:41, the board and tiles keep it until the updated time while the forecast remains current. Tiles skip cancelled trips. The board can show them crossed out.

The public stop name and number must match at a single location within 35 metres. A forecast normally needs one departure with the same line, destination, mode and scheduled instant on both boards. A loop with different destination labels requires a unique line and time, a matching duty and a Transitous itinerary confirming the pole, repeated stop, direction and final arrival time. The duty must agree when supplied. If a match is ambiguous, the service fails or the provider reports only a scheduled time, the timetable remains available without a green dot. A green dot means the reported time differs from the schedule by less than a minute. Only the displayed time is rounded. An open dialog follows the exact departure time and can wait up to one minute for a fresh reading if a delay grows.

Rail and metro retain their Transitous predictions. The integration has no vehicle location feed for these services. It omits the missing GPS message in their trip details.

## Live data, accessibility and vehicle identity

- A green dot is a punctuality forecast, not proof of GPS or accessibility. An outlined dot marks a supplemental on-time prediction before a known scheduled start. Trip details identify it as a forecast.
- After an hourly refresh fails, a timetable with upcoming service remains available for up to two hours from the last success, within its original service dates. The departure sensor reports `Timetable, Stale`. The diagnostic and status sensors still report the failure.
- If a board refresh fails or loses a forecast, the card can retain a cancellation or delay until the original forecast reaches two minutes of age. A newer explicit prediction replaces it immediately. A warning icon means some information may be missing. After expiry only the available schedule can be shown.
- For a bus leaving a depot, a GPS match can be confirmed by at least two consecutive upcoming stops, their names and times, the exact duty and direction, and a verified Transitous itinerary starting one stop earlier at a depot. This cannot generate a delay.
- A wheelchair symbol confirms access for that departure only. The timetable supplies the initial status. For a live, readable vehicle on that exact trip, an explicit GTFS-RT accessibility value takes precedence. An unknown or negative override hides the icon. An omitted value leaves the timetable status unchanged. Cancelled trips never show the icon. Check with the operator if you need assistance boarding.
- Vehicle positions come from [Miasto Stołeczne Warszawa](https://api.um.warszawa.pl/) via mkuran.pl or Zbiorkom. Vehicle pins include the UTC feed timestamp in their attribution. The distance sensor includes it only when a fresh vehicle position matches the departure.
- With GPS enabled, two shared requests fetch Warsaw positions with trip updates and current duties from Zbiorkom. If positions fail or expire, the integration requests positions from mkuran.pl and matches them by dated trip ID. If one line is absent from two distinct primary snapshots near a departure, a shared backup request can supply just that line. Two distinct primary readings with positions on that line restore it while the backup is available. A missing individual vehicle never triggers a fleet change.
- The two Zbiorkom reports identify the same bus or tram by mode, fleet number and line. The service day, start time, duty and destination must identify one trip in the loaded timetable. This works even on the last trip or when vehicles start in opposite directions at the same time. A time such as 24:45 belongs to the previous service day.
- Some night bus runs start at the depot in one timetable and at the first passenger stop in the other. When the exact match fails, the integration can use a recent board from the same verified stop. Both boards must agree on one scheduled departure, line and destination. The vehicle duty must match the second board. Only one of the original start time and duty may differ, with a maximum start difference of 20 minutes. Both starts must precede or coincide with boarding. Conflicting matches are rejected. From 15 minutes before the planned walk to 15 minutes after the scheduled departure, GPS refreshes the shared one-minute board even with every dashboard closed. It never turns a timetable into a live forecast.
- Before departure, a pin can show the assigned vehicle finishing an earlier trip on the same line. The later assignment must explicitly identify the same vehicle and GPS timestamp, with a matching service day, start time and duty. The earlier destination can differ. The optional `Upcoming trip IDs` attribute lists confirmed later trips separately from the current `Trip ID`. A withdrawn assignment disappears on the next update.
- If the reports differ by more than 30 seconds, the current destination differs for that trip or the trip is ambiguous, a fresh position can still appear on the line map. The trip and distance stay unconfirmed. Distance and diagnostics only use observations under 90 seconds old.
- The board and both tile sizes show a pin when a position less than 90 seconds old matches that trip and line, regardless of the feed. For a schedule match with duty evidence at least as recent as the position, the pin switches to a clock at 90 seconds and disappears at 150 seconds. Trip details show the age. The map entity reports `Position lifetime, seconds` for schedule matches and `Last known position` during the extra minute. A vehicle on the same line alone is insufficient. Trip details label timetable matches and keep the timetable’s accessibility information. The map pin carries `Trip match: schedule` while the match is valid. Reading a position on the departure card requires permission to read the map entity.
- With Zbiorkom, cleanup of old map entries requires two distinct verified snapshots. A vehicle seen in either snapshot keeps its registration. An active line needs at least one GPS position and a duty report covering every vehicle with a position. User customizations are preserved.
- After night service ends, an unused night bus entry can also be removed between 09:00 and 18:00 Warsaw time. Both feeds must show no night buses across the city and agree on vehicles on at least two daytime bus lines. The timetable must include a later run and show no starts within three hours of the check. A partial backup for a single missing line cannot trigger this cleanup.

## Security and privacy

Requests go to fixed HTTPS endpoints through Home Assistant. The integration does not follow redirects, forward legacy city credentials or use Home Assistant's home coordinates for stop discovery. The User-Agent identifies the project and version, not the household. Requests for boards use registered sensor metadata; the WebSocket handler checks Home Assistant read permissions for the sensor and any returned GPS entity.

For depot and loop checks, Transitous may receive a public trip ID. The integration shares route legs for up to an hour, limits new itinerary requests to one every five seconds and does not download the full Warsaw schedule. Transitous receives your search text and public stop-area coordinates or identifiers. With predictions enabled, a visible card sends a small bounding box around the public stop and its provider-specific ID to Zbiorkom when Transitous lacks a bus or tram forecast. It also sends them when the board includes a Warsaw night bus that has not been cancelled, even if Transitous already provides a forecast. Both requests can occur with GPS off. With GPS enabled, the integration checks the stop area and stop ID with Zbiorkom near night bus departures, even when the dashboard is closed. The integration shares a live board for one minute and caches the resolved ID for up to a day. The two citywide GPS requests exclude your chosen stops and lines. If both position feeds fail, the integration also checks [Warsaw’s open data portal](https://dane.um.warszawa.pl/) for a maintenance notice at most once every ten minutes. The portal and both GPS providers can see the request IP and integration version. The check uses no API key and sends no selections. Normal Home Assistant history may retain entity information. Diagnostics redact city credentials but can contain public boarding-place names and identifiers that describe your choices. Review them before sharing publicly.

Read the [source credits and terms](https://github.com/solarssk/ztm_warsaw/blob/main/NOTICE.md). Keep [Data: zbiorkom.live](https://zbiorkom.live/) visible beside derived times, map pins and distances in your own views.

See [troubleshooting](06-Troubleshooting.md) for missing data and [security reporting](https://github.com/solarssk/ztm_warsaw/blob/main/SECURITY.md) for vulnerabilities.
