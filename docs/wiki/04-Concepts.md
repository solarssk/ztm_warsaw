# How departures work

## One trip, three questions

Take the S1 in this example. The timetable says **08:21** and the latest prediction is **08:26**.

![Bus 101 with a wheelchair symbol and a map, a delayed S1 train and a night board](https://raw.githubusercontent.com/solarssk/ztm_warsaw/cecafaba6d44292de38948881c9dd179445e59d8/docs/images/trips-en.jpg)

*Sample data*, © [OpenStreetMap](https://www.openstreetmap.org/copyright), [VersaTiles](https://versatiles.org/)

| Question | Where to look | What the example tells you |
| --- | --- | --- |
| What did I schedule my reminder against? | Stop calendar | The event starts at 08:21, so the reminder fires at 08:13. |
| When is the train expected? | Board, tile or trip details | The prediction is 08:26, five minutes late. |
| Where is the vehicle? | A pin on a matching departure | A timing estimate alone gives no location. |

Use the calendar for reminders. With a ten-minute walk, the departure sensor has already skipped the 08:21 train by 08:13. The calendar keeps the original event.

## Today and tomorrow

All dates follow Warsaw time. The next scheduled departure can be tomorrow even while the **Status** sensor describes the end of today’s service. The first and last times refer to the current calendar day. When an estimate crosses midnight, the board uses the estimated departure to decide which day to show.

## What the sensor shows

The primary sensor is a timestamp for the next scheduled departure you can catch. With no suitable departure its time can be `unknown`. If the timetable cannot be read, check availability and the **Status** sensor before deciding that service has ended.

| Attribute | Meaning |
| --- | --- |
| `Upcoming, Headsign` | Destination of the next departure |
| `Next 1, Departure Time` through `Next 3, Departure Time` | Up to three later departures |
| `Timetable, First Departure` and `Timetable, Last Departure` | First and last scheduled times today |
| `Stop, Name`, `Stop, ID`, `Stop, Number` | Boarding place |
| `Line, Number` and `Line, Type` | Service and mode |
| `Walking time, Minutes` | Time to reach the stop, when configured |

## The Status sensor

Use the internal values in automations. Home Assistant translates the labels you see in the interface.

| State | Meaning for today |
| --- | --- |
| `running` | At least one departure remains within reach. |
| `cannot_catch` | The remaining departures are too soon for your walking time. |
| `after_last_departure` | The last scheduled departure has passed. |
| `no_service_today` | There are no scheduled trips today. |
| `waiting` | A fresh timetable is still pending. |
| `city_error` | The timetable request failed. The identifier is retained for existing automations. |

## Predictions and GPS

Home Assistant shares each stop’s two-day timetable for an hour. When Transitous returns HTTP 429, searches, stop selection and boards respect the same waiting period. A valid cached timetable can still be used. A 503 with a retry time pauses only the affected board, timetable or stop forecast at that stop. These waits are capped at ten minutes. Retry the search later if the service is unavailable. GPS has a separate limit.

A visible card checks Transitous automatically. Home Assistant shares predictions for 60 seconds. The browser drops estimates at two minutes and falls back to scheduled times when a lookup fails. Checks pause when the card scrolls out of view or the tab is hidden. A Warsaw street board asks for 40 departures across lines, starting 30 minutes in the past so that late trips can still appear. If earlier trips leave room for fewer than 20 upcoming departures on a full page, the card also requests the next 20 from the current time. Other boards ask for 20. Later rows may have scheduled times only.

Lines using GPS share two Warsaw-wide requests to [Zbiorkom](https://zbiorkom.live/) every 30 seconds for vehicle positions and assignments. During an outage, one request to [mkuran.pl](https://mkuran.pl/gtfs/) can supply fresh positions for trip details, the line map and the distance sensor. The GPS indicator requires a unique trip match from either source. A partial outage affects only the missing line. With GPS enabled, the integration checks the stop area and stop ID with Zbiorkom near night bus departures, even when the dashboard is closed. The integration respects each provider’s retry interval and returns to Zbiorkom on recovery. No full GTFS archive is downloaded.

Existing map and distance options continue to work after upgrading. A departure needs a unique link to a scheduled trip. The backup source uses the complete dated trip ID. The integration checks Zbiorkom’s [current and upcoming vehicle assignments](03-Data-Coverage.md) against the timetable. Night services keep the original service date, including times after 24:00. If the line no longer serves the selected boarding point, check its timetable before changing the stop.

**Vehicle distance** is the straight-line distance from the vehicle to the boarding place in metres. It requires a unique match to the next scheduled trip. A bus on the same line across the road might be travelling in the opposite direction.

[Configure GPS](02-Configuration.md#vehicle-gps), [Check the distance status](06-Troubleshooting.md#vehicle-distance-in-20)

## Data and privacy

[See supported networks, connectors and search restrictions](03-Data-Coverage.md).

Search uses the stop or station text you enter. Home Assistant sends public stop coordinates as a search area and stop or station IDs to [Transitous and its providers](https://transitous.org/sources/). Geographic data includes © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).

With predictions enabled, a visible card sends the [public stop area and stop ID](03-Data-Coverage.md) to Zbiorkom when Transitous lacks a bus or tram forecast. It also sends them when the board includes a Warsaw night bus that has not been cancelled, even if Transitous already provides a forecast. Both requests can occur with GPS off. With GPS enabled, the integration also checks night departures while the dashboard is closed. To avoid these lookups, turn off card predictions and both GPS options for night buses.

The shared position request contains no home location, selected stops or lines. The snapshot stays in memory. Home Assistant can retain entity history according to your Recorder settings.

[Build your dashboard →](05-Examples.md)
