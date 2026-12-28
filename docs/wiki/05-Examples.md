# Dashboard and automations

## Dashboard cards

Choose **Edit dashboard → Add card → ZTM Warsaw**. The integration loads the card automatically. Pick stops, then lines and a destination. The editor offers destinations from your current sensor data. Existing `entity` and `entities` settings still work.

![A four-row board beside large and small tiles using the same sample departures](https://raw.githubusercontent.com/solarssk/ztm_warsaw/99e70eca7b7278eb2e57281ce0ad857776915a67/docs/images/board-en.png)

| Display | Fits best | What to set |
| --- | --- | --- |
| **Departure board** | Several lines or stops | Up to 20 rows across sensors. Each scheduled sensor supplies up to four departures. |
| **Small tile** | A single dashboard row | Highlight one departure and choose what happens on tap. |
| **Large tile** | Two dashboard rows | Show the stop name and number, a transport icon and up to two lines for the destination. |

On a **Sections** dashboard, setting a tile to one or two rows in **Layout** also selects its size. Tiles skip cancellations and respect the destination, walking time and day filters. Switching back to a board restores its departure count.

### Set up a wall tablet

1. Under **Appearance**, turn on **Fixed height** to keep neighbouring cards in place. A four-row board keeps four spaces even when two trips remain. Choose **Compact layout** for shorter rows.
2. On tiles, choose **Main time**. The automatic setting highlights the countdown for trips less than an hour away and the clock for later trips. Choose **Time remaining** or **Departure time** to override it for today.
3. Set **Boarding stop**, colours and icons to suit the space. Leave the tile navigation path blank for trip details or choose a view to open the full board.
4. Under **Predictions**, adjust estimates, cancellations, scheduled times and walking time. Turning off the walking filter here cannot bring back trips already excluded by the sensor.

### Read a departure

| Indicator | What it means |
| --- | --- |
| 🟢 Green dot | The reported time differs from the timetable by less than one minute. |
| **+5 min** / **−1 min** | Five minutes late or one minute early. The crossed-out time is the original schedule. |
| 📍 Pin on the line badge | A fresh mkuran.pl position matches this trip. Tap to see the vehicle. |
| Cancelled | The board suppresses the countdown. You can hide cancelled trips. |

On tiles, **Punctuality** controls the dot and signed change. Very narrow tiles can hide the change while keeping the estimate. **GPS indicator** controls the pin independently of the map.

## Trip details

The board, both tiles and trip details use the same time. A delayed departure remains visible until its updated time, subject to your walking time. Differences under one minute count as on time. Behind the scenes the card still checks the exact departure instant. If a delayed trip reaches its updated time, the card can show zero minutes until the first fresh update, for at most a minute.

The default card uses Transitous and primary GPS positions. Add `supplemental: true` to the card YAML to show extra updates for Warsaw buses and trams and backup vehicle positions with a link to their source. This setting affects display only.

![Bus 101 with a wheelchair symbol and a map, a delayed S1 train and a night board](https://raw.githubusercontent.com/solarssk/ztm_warsaw/cecafaba6d44292de38948881c9dd179445e59d8/docs/images/trips-en.jpg)

*Sample data*, © [OpenStreetMap](https://www.openstreetmap.org/copyright), [VersaTiles](https://versatiles.org/)

Tap a departure to see the boarding place and full destination. On the left, **101** is due at **08:26**. The **On time** badge sits beside the clock. The green dots next to **08:56**, **09:26** and **09:56** mean the forecasts also match the timetable for those trips. The map below shows vehicle **4001** at **08:14**.

The wheelchair symbol on the board, tile and beside the stop name in trip details refers to this specific trip. It also works with live predictions switched off. It appears only when Transitous explicitly lists the trip as wheelchair accessible. It does not confirm step-free access at the stop or the condition of the vehicle on the day. A trip without the symbol may still be accessible.

In the top right, **S1** is expected at **08:26**, with **11 minutes** remaining. Beside the forecast you can see the scheduled time of **08:21** and the **+5 min** delay. The next three departures are **08:51**, **09:21** and **09:51**.

| In the editor | Choose |
| --- | --- |
| Later departures | Show zero to five, with three by default. The list can include trips below the board’s row limit. |
| Same destination only | Turn off to include other destinations if the card has no direction filter. The list keeps the same line, boarding place and day filter, skipping cancellations. |
| Scheduled time | Keep the timetable alongside a changed estimate. |
| Vehicle map | Follow the matched vehicle in the built-in map. After moving the map manually, tap the focus button to resume tracking. |
| Missing GPS notice | Choose whether to show a message when there is no confirmed position. |
| Wheelchair access | Show or hide the symbol for confirmed trips. The switch is on by default. |

To see a vehicle number, GPS time and map, enable [vehicle pins](02-Configuration.md#vehicle-gps) and live predictions. A trip must appear in the current response and match a fresh position.

## Night departures

The example shows the last **N01** today at **23:52**, followed by **00:22** tomorrow. The board keeps a countdown for tomorrow’s trips less than an hour away. The day label changes at midnight in Warsaw.

- **Include tomorrow’s departures** is on by default. Turn it off under **Appearance** to keep the board on today.
- A label marks the final running trip. If it is the only row and space permits, a moon marks the end of service.
- After the last departure, the board shows tomorrow’s rows when enabled and available. Otherwise the night view can show the next known line, destination and time.
- A failed request or a filter that excludes every trip gets its own message.

## Stops on a map

The Home Assistant **Map** card shows stop pins and any vehicles enabled on your lines. Keep the linked credit visible next to the map whenever it can show backup positions. The bundled departure card adds its own credit. See the [provider terms](https://github.com/solarssk/ztm_warsaw/blob/main/NOTICE.md) for other views.

```yaml
type: vertical-stack
cards:
  - type: map
    geo_location_sources:
      - ztm_warsaw
  - type: markdown
    content: "[Data: zbiorkom.live](https://zbiorkom.live/) · [Miasto Stołeczne Warszawa](https://api.um.warszawa.pl/) · [mkuran.pl](https://mkuran.pl/gtfs/)"
```

## Automations

Open **Settings → Devices & services → Warsaw Public Transport** and copy your actual entity IDs. The examples below use placeholders. Replace the notification action with the one for your phone.

### Eight minutes before a scheduled departure

Enable the stop’s [calendar](02-Configuration.md#optional-entities). In the automation editor, choose a calendar trigger at the start of an event and set an offset of eight minutes before it. The equivalent YAML is below.

```yaml
alias: Departure reminder
triggers:
  - trigger: calendar
    event: start
    offset: "-00:08:00"
    entity_id: calendar.your_stop_timetable
actions:
  - action: notify.mobile_app_my_phone
    data:
      message: "Scheduled departure in eight minutes"
```

### When a vehicle approaches

Enable **Vehicle distance** on the line. If you previously disabled the sensor yourself, re-enable it in its Home Assistant entity settings before creating the trigger. Add a **Numeric state** trigger for that sensor and set **Below** to 500 metres. The distance is straight-line, so a nearby vehicle may still have several stops to go. An unknown distance is not zero.

### When service ends

Add a **State** trigger for the stop’s **Status** sensor and choose **No more departures today**. The internal state is `after_last_departure`. Use a separate trigger for `no_service_today` if you also want to cover days without a scheduled trip.

[Check sensor states](04-Concepts.md#the-status-sensor), [Troubleshooting →](06-Troubleshooting.md)
