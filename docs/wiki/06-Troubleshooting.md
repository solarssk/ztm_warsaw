# Troubleshooting

## Find the symptom

| What you see | What to check first |
| --- | --- |
| The setup asks for a city key | Check the installed version. [Version 1.x](https://github.com/solarssk/ztm_warsaw/blob/v1.2.1/README.md) uses the city API. [Version 2.x](01-Installation.md) requires a restart after updating. |
| Home Assistant is retrying setup | If Transitous times out or the timetable cannot be loaded, Home Assistant retries automatically. The saved stop and automations stay in place. |
| A migrated stop needs attention | Reopen the stop settings and select the original boarding place. Check the number and destination before saving. |
| No wheelchair symbol | Check **Trip details → Wheelchair access**. The symbol needs positive confirmation for this departure, not merely a low-floor vehicle type. |
| A different railway operator appears | Earlier beta selections keep their saved operator. New mainline searches offer SKM Warszawa and Koleje Mazowieckie. See [coverage](03-Data-Coverage.md). |
| A train is missing | Select the railway station. Check for a separate WKD entry and service today or tomorrow. |
| The card is missing, blank or still has the old layout | Restart Home Assistant, remove older standalone copies from dashboard resources and reload the dashboard. Check that the selected sensors are available. |
| Fewer rows than expected | Check the destination, walking time, day and cancellation filters. The row count is a maximum. |
| Different times on the tile and in trip details | Check the destination and reload the dashboard after upgrading. The same boarding event uses one forecast across all views. A scheduled time without a green dot does not confirm punctuality. |
| A delayed trip disappeared | Check walking time and the latest update. The board and dialog follow a delay until the estimate expires, is withdrawn or another update supersedes it. |
| No prediction | Check **Predictions** and tile **Punctuality**. If the Transitous board request fails, the board shows a warning and the tile keeps the scheduled time. If only the Zbiorkom stop lookup fails, the card keeps the Transitous times without a warning. A plain time alone cannot confirm punctuality. [Stop forecasts](03-Data-Coverage.md) work independently of GPS. A vehicle location on its own cannot predict an arrival. |
| My reminder fired early | The calendar follows the [scheduled time](04-Concepts.md), even during delays. |
| A tile opens another view | Clear the navigation path under **Appearance** to open trip details. |

## When the board looks empty

![The same six states on a departure board and on both tile sizes in Lovelace](https://raw.githubusercontent.com/solarssk/ztm_warsaw/66ae3dfe1283165456d225694fdf6e772ad55a80/docs/images/states-en.jpg)

- **Grey bars** hold the space for departures while Home Assistant starts. The card switches to a message if the sensors stay unavailable. It updates automatically when data returns.
- **Cloud with a slash** means the card cannot show a departure right now. Check the selected sensors if this persists. A board with some working lines keeps their times visible.
- **Moon** marks the end of service today. In today-only mode, the next morning’s time appears when the sensor knows it.
- **Filter** means the destination or walking time may be hiding the remaining departures. Try clearing the destination or shortening the walk.
- **Warning above the times** means some data is missing. On short boards, look for the warning icon beside the first departure. Scheduled times can still be useful when predictions are unavailable.

## Check a stop’s forecasts

Open the card with predictions enabled. Within one minute, download diagnostics for the line and find `coordinator.stop_board` under the stop. This reads the existing cache and never starts a request. Counts cover **all lines at that boarding place**. The timetable and GPS have separate reports.

| Field or value | What it means |
|---|---|
| `transitous` | `received` means a board arrived, even if empty. `unavailable` means the request failed. `no_recent_request` means no result in the last minute. |
| `zbiorkom` | `applied` means the integration matched a time or cancellation. The card uses it when Transitous has no forecast for the trip. `no_match` means there was no safe match. |
| `not_needed` or `not_requested` | No gap needed filling, or there was no usable primary board to supplement. |
| `unconfirmed_pole` | The stop could not be uniquely verified. Check its name and number. |
| `timeout` or `unavailable` | The extra forecast was late, inaccessible or invalid. The primary board remains usable. |
| `rate_limited` or `cooldown` | Requests are temporarily limited. The two `*_retry_seconds` fields show provider pauses separately. |
| `age_seconds`, `departures`, `estimates`, `supplemented` | Age of the result, number of rows, live estimates for running trips and rows updated by Zbiorkom. |

An absent report gives no evidence of an outage. A provider failure alone cannot identify a fault at the city.

## Map and GPS

1. Enable [vehicle pins](02-Configuration.md#vehicle-gps) on the line. For a separate map card, check the [map source](05-Examples.md#stops-on-a-map).
2. On the dashboard, enable live predictions and the GPS indicator. In **Trip details**, turn on the vehicle map. Either GPS feed can light up the pin for a matching departure. If only the line map has vehicles, check whether a fresh position matches the specific trip and whether your dashboard account can read the vehicle entity.
3. Download diagnostics for the line. Check the timestamp, usable positions, fresh vehicles on the line, retry delay and failure count. If the last error says the snapshot is at least 90 seconds old, the provider has stopped supplying current data. Clock pins show only the last known position. The timetable keeps running during a GPS outage. After consecutive mkuran.pl failures, the minimum wait rises from 1 to 2, 4, 8 and finally 10 minutes. A longer server-requested wait takes precedence. All lines share this timer, even if Zbiorkom goes offline. A fresh citywide response from mkuran.pl resets the delay, even when a particular line has no vehicles. Check the info log for the first failed backup lookup on a missing line and for recovery. If both feeds fail, look for a warning. Repeated failures appear at debug level.
4. Check `last_feed_timestamp` first. Until a snapshot has been accepted, the timestamp is empty and `provider` defaults to `zbiorkom.live`. After the first success, `provider` identifies the last accepted source. It can show `mkuran.pl` while the primary retry counter continues.
5. Check `primary_error` and `backup_error` for position failures. A `snapshot` error gives the age of the entire file. A `newest position` error means that even the latest measurement in a current file has expired. If no positions are reported across Warsaw, the feed remains unavailable. If the backup lookup fails for a missing line, that line reports the error and retry delay even when other lines have fresh positions.
6. Check `without_trip` for fresh vehicles without a trip ID, `next_only` for those assigned only to later runs, and `last_known` for older clock pins. Compare `fresh_on_line` with `matched_on_line`. The latter counts vehicles with a unique trip ID. A mkuran.pl GPS report can identify a trip outside the loaded timetable. A positive count can include trips other than the displayed departure. If `assignment_error` reports a problem with Zbiorkom duty reports, the line map can still show fresh positions, but the affected departures have no vehicle link or distance.
7. If an old vehicle remains unavailable after a restart, allow two fresh readings. With Zbiorkom, both readings must include positions for the line and a duty report covering every vehicle with a position. A vehicle between trips can remain registered while it still appears in the duty report. Entries with custom settings are preserved.
8. If both position feeds fail, check `city_notice` and `city_checked_at` (UTC). The integration checks [Warsaw’s open data portal](https://dane.um.warszawa.pl/) at most once every ten minutes. A missing trip or a quiet line alone never triggers this check.

| City notice | Meaning |
|---|---|
| `maintenance` | The portal explicitly reports maintenance. Trip details show the notice when GPS is unavailable and the trip is due to have started. The notice alone cannot establish why GPS failed. |
| `no_notice` | The portal returned a page without the recognized notice. This does not verify the vehicle API. |
| `unknown` | The check failed, the response was inconclusive or the notice expired. |
| `not_checked` | No check has run for this outage or a working GPS feed has cleared the notice. |

A general map can show vehicles without a match to your particular departure. The card needs a unique, fresh trip match. KM and WKD can have estimates without map coverage.

## Vehicle distance

Enable vehicle distance in **Configure** on the line. If you previously disabled the entity in Home Assistant, enable it in the entity settings as well. The sensor's `Status` tells you what is happening.

| Status | Meaning |
|---|---|
| `tracking` | A recent position matches the next scheduled trip. |
| `too_early` | More than 15 minutes remain after allowing for walking time. |
| `no_timetable` | No upcoming scheduled departure is available. |
| `no_trip` | The departure has no trip identifier to match. |
| `no_vehicle` | No single vehicle has a fresh position for this trip. Distance expires after 90 seconds even if a clock pin remains for another minute. |
| `gps_unavailable` | The GPS request failed. The integration retries automatically. |

## Asking for help

Include the integration and Home Assistant versions, the expected result and the exact message. Review diagnostics and screenshots first. Remove credentials, private URLs, home coordinates and any identifying details. Use the [private reporting process](https://github.com/solarssk/ztm_warsaw/blob/main/SECURITY.md) for security issues.

[Back to the guide](Home.md), [Contributing](08-Contributing.md)
