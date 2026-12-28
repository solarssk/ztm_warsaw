# Troubleshooting

## Find the symptom

| What you see | What to check first |
| --- | --- |
| The setup asks for a city key | Check the installed version. [Version 1.x](https://github.com/solarssk/ztm_warsaw/blob/v1.2.1/README.md) uses the city API. [Version 2.0](01-Installation.md) requires a restart after updating. |
| A migrated stop needs attention | Reopen the stop settings and select the original boarding place. Check the number and destination before saving. |
| No wheelchair symbol | Check **Trip details → Wheelchair access**. The symbol needs positive confirmation for this departure, not merely a low-floor vehicle type. |
| A different railway operator appears | Earlier beta selections keep their saved operator. New mainline searches offer SKM Warszawa and Koleje Mazowieckie. See [coverage](03-Data-Coverage.md). |
| A train is missing | Select the railway station. Check for a separate WKD entry and service today or tomorrow. |
| The card is missing, blank or still has the old layout | Restart Home Assistant, remove older standalone copies from dashboard resources and reload the dashboard. Check that the selected sensors are available. |
| Fewer rows than expected | Check the destination, walking time, day and cancellation filters. The row count is a maximum. |
| No prediction | Check **Predictions** and tile **Punctuality**. If a lookup fails, the board shows a warning. A tile with a scheduled departure still shows that departure without the warning. A plain time alone cannot confirm punctuality. |
| My reminder fired early | The calendar follows the [scheduled time](04-Concepts.md), even during delays. |
| A tile opens another view | Clear the navigation path under **Appearance** to open trip details. |

## When the board looks empty

![The same six states on a departure board and on both tile sizes in Lovelace](https://raw.githubusercontent.com/solarssk/ztm_warsaw/66ae3dfe1283165456d225694fdf6e772ad55a80/docs/images/states-en.jpg)

- **Grey bars** hold the space for departures while Home Assistant starts. The card switches to a message if the sensors stay unavailable. It updates automatically when data returns.
- **Cloud with a slash** means the card cannot show a departure right now. Check the selected sensors if this persists. A board with some working lines keeps their times visible.
- **Moon** marks the end of service today. In today-only mode, the next morning’s time appears when the sensor knows it.
- **Filter** means the destination or walking time may be hiding the remaining departures. Try clearing the destination or shortening the walk.
- **Warning above the times** means some data is missing. On short boards, look for the warning icon beside the first departure. Scheduled times can still be useful when predictions are unavailable.

## Map and GPS

1. Enable [vehicle pins](02-Configuration.md#vehicle-gps) on the line. For a separate map card, check the [map source](05-Examples.md#stops-on-a-map).
2. On the dashboard, enable live predictions and the GPS indicator. In **Trip details**, turn on the vehicle map. Check that your dashboard account can read the pin.
3. Download diagnostics for the line. Check the timestamp, usable positions, fresh vehicles on the line, retry delay and failure count. If the last error says the snapshot is at least 90 seconds old, the provider has stopped supplying current data. Old positions stay hidden and the next check follows in 30 to 60 seconds. A warning marks an outage and an info message marks recovery. A GPS outage leaves the timetable running.
4. Check `provider` for the latest accepted source and `primary_error` and `backup_error` for failures. A `snapshot` error gives the age of the entire file. A `newest position` error means the file is current but even the most recent vehicle measurement has expired. If no vehicle positions are reported across Warsaw, the feed remains unavailable. A single quiet line can still have zero vehicles in a healthy feed. During a mkuran.pl outage, `provider` can show `zbiorkom.live` while the primary retry counter continues. Compare `fresh_on_line` with `matched_on_line`. A fresh position may have no unique link to a scheduled departure, particularly near the end of service. The card labels matches based on the timetable.

A general map can show vehicles without a match to your particular departure. The card needs a unique, fresh trip match. KM and WKD can have estimates without map coverage.

## Vehicle distance in 2.0

Enable vehicle distance in **Configure** on the line. If you previously disabled the entity in Home Assistant, enable it in the entity settings as well. The sensor's `Status` tells you what is happening.

| Status | Meaning |
|---|---|
| `tracking` | A recent position matches the next scheduled trip. |
| `too_early` | More than 15 minutes remain after allowing for walking time. |
| `no_timetable` | No upcoming scheduled departure is available. |
| `no_trip` | The departure has no trip identifier to match. |
| `no_vehicle` | No single vehicle has a fresh position for this trip. Positions expire after 90 seconds. |
| `gps_unavailable` | The GPS request failed. The integration retries automatically. |

## Asking for help

Include the integration and Home Assistant versions, the expected result and the exact message. Review diagnostics and screenshots first. Remove credentials, private URLs, home coordinates and any identifying details. Use the [private reporting process](https://github.com/solarssk/ztm_warsaw/blob/main/SECURITY.md) for security issues.

[Back to the guide](Home.md), [Contributing](08-Contributing.md)
