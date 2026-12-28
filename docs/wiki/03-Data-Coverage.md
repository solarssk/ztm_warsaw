# Data coverage and connectors

ZTM Warsaw is designed for Warsaw public transport and the surrounding metropolitan railway network. It does not download the full GTFS archive or require a City of Warsaw API key.

![Board, tiles and trip details with example trips](https://raw.githubusercontent.com/solarssk/ztm_warsaw/cecafaba6d44292de38948881c9dd179445e59d8/docs/images/trips-en.jpg)

*Illustrative card data, not a guarantee of current service.*

## Which services can I use?

| Network | Transport | Timetable connector | Predictions | GPS connector |
| --- | --- | --- | --- | --- |
| Warszawski Transport Publiczny (WTP) | Buses, trams, metro | [Transitous](https://transitous.org/), Warsaw feed | Transitous with additional Zbiorkom updates for buses and trams | [mkuran.pl](https://mkuran.pl/gtfs/) with [Zbiorkom](https://zbiorkom.live/) as backup, Warsaw buses and trams only |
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

The board, both tiles and trip details use the same live departure time. The calendar and timetable sensors keep the scheduled time. A green dot means a live time differs from the schedule by less than one minute. The card shows the scheduled minute for these trips but uses the exact time to order them and decide when they leave the board.

With predictions enabled, an estimate or cancellation from Transitous takes priority. With `supplemental: true`, a Warsaw bus or tram without an update can also use the [Zbiorkom stop board](https://api.zbiorkom.live/api6-open/docs), even with GPS off. A departure scheduled for 14:37 and expected at 14:41 stays on the list after 14:37. The updated time also controls the countdown, sorting and walking filter. A tile skips cancelled trips. If fresh updates run out, the card returns to the timetable.

The public stop name and number must match at a single location within 35 metres. A forecast needs one departure with the same line, destination, mode and scheduled instant on both boards. The duty must agree when supplied. If a match is ambiguous, the service fails or the provider reports only a scheduled time, the timetable remains available without a green dot. Without a live update the departure drops off at the scheduled time, even if the vehicle is running late.

Rail and metro retain their Transitous predictions. The integration has no vehicle location feed for these services. It omits the missing GPS message in their trip details.

## Live data, accessibility and vehicle identity

- A green dot is a punctuality forecast, not proof of GPS or accessibility.
- A wheelchair symbol confirms access for that departure only. The timetable supplies the initial status. For a live, readable vehicle on that exact trip, an explicit GTFS-RT accessibility value takes precedence. An unknown or negative override hides the icon. An omitted value leaves the timetable status unchanged. Cancelled trips never show the icon. Check with the operator if you need assistance boarding.
- Vehicle positions come from [Miasto Stołeczne Warszawa](https://api.um.warszawa.pl/) via mkuran.pl or Zbiorkom. Vehicle pins include the UTC feed timestamp in their attribution. The distance sensor includes it only when a fresh vehicle position matches the departure.
- With GPS enabled, one shared request fetches vehicle positions from mkuran.pl. A unique dated trip ID links a vehicle to a departure. When the request fails or the data expires, the integration requests Warsaw vehicle positions and current duty information from Zbiorkom. It switches the entire fleet back on the next successful primary update.
- The backup reports identify the same bus or tram by mode, fleet number and line. The service day, start time, duty and destination must identify one trip in the loaded timetable. This works even on the last trip or when vehicles start in opposite directions at the same time. A time such as 24:45 belongs to the previous service day.
- If the reports differ by more than 30 seconds, the destination differs or the trip is ambiguous, a fresh position can still appear on the line map. The trip and distance stay unconfirmed. Position and duty evidence expire after 90 seconds.
- The board and tiles show a GPS pin only for a direct match from mkuran.pl. When `supplemental: true` is enabled, trip details label backup matches and keep the timetable’s accessibility information. The map pin carries `Trip match: schedule` while the match is valid. Reading a position on the departure card requires permission to read the map entity.
- During backup operation, cleanup of old map entries requires two distinct snapshots. Each time, the line must have at least one GPS position and the duty report must include every vehicle with a position. A vehicle listed in either report keeps its registration. User customizations are preserved.

## Security and privacy

Requests go to fixed HTTPS endpoints through Home Assistant. The integration does not follow redirects, forward legacy city credentials or use Home Assistant's home coordinates for stop discovery. The User-Agent identifies the project and version, not the household. Requests for boards use registered sensor metadata; the WebSocket handler checks Home Assistant read permissions for the sensor and any returned GPS entity.

Transitous receives your search text and public stop-area coordinates or identifiers. For missing Warsaw bus and tram forecasts, Zbiorkom receives a small bounding box around the public stop and its provider-specific ID. This can happen even with GPS disabled. Disable predictions on the card to avoid these lookups. The integration shares a live board for one minute and caches the resolved ID for up to a day. GPS requests cover the Warsaw network and exclude your chosen stops and lines. If both position feeds fail, the integration also checks [Warsaw’s open data portal](https://dane.um.warszawa.pl/) for a maintenance notice at most once every ten minutes. The portal and both GPS providers can see the request IP and integration version. The check uses no API key and sends no selections. Normal Home Assistant history may retain entity information. Diagnostics redact city credentials but can contain public boarding-place names and identifiers that describe your choices. Review them before sharing publicly.

The default card uses Transitous times and mkuran.pl positions only. The optional card setting `supplemental: true` displays additional stop updates and backup vehicle positions with a source link. This is a display setting. It does not change what the shared board or the map entities fetch.

Read the [source credits and terms](https://github.com/solarssk/ztm_warsaw/blob/main/NOTICE.md). Keep [Data: zbiorkom.live](https://zbiorkom.live/) visible beside derived times, map pins and distances in your own views.

See [troubleshooting](06-Troubleshooting.md) for missing data and [security reporting](https://github.com/solarssk/ztm_warsaw/blob/main/SECURITY.md) for vulnerabilities.
