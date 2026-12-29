# Configure your first line

**Settings → Devices & services → Add integration → Warsaw Public Transport**

## Choose a boarding place

In Home Assistant, open **Settings → Devices & services → Add integration**. Search for **Warsaw Public Transport** (in Polish: **Warszawski Transport Publiczny**).

The following screenshots show Home Assistant Core 2026.11.0 with sample data. The example line and direction illustrate the setup steps. Check your own stop sign and destination.

### Find your stop

Enter a name such as `Centrum` and select **Submit**. No city API key is needed.

Search by a fragment with or without Polish accents, a group number (`6115`), a name with a pole (`Stare Babice Rynek 01`) or a full number (`611501`). The first name or group search loads a regional Transitous map shared in memory until Home Assistant restarts. A search refreshes it after 24 hours. An unsuccessful lookup can refresh it earlier, up to once every 15 minutes. A failed refresh keeps the previous catalog. WTP and WKD use local name matching. KM and SKM also need an online county check. Selecting a boarding place always requires live verification.

![Find a stop or station with Centrum entered](https://raw.githubusercontent.com/solarssk/ztm_warsaw/623fa8f7fe2c9322d3c21a9c8b33ca5a633d00a8/docs/images/onboarding-search.png)

### Check the stop number

Select the pole where you board and press **Submit**. In `Centrum 01`, the number identifies the pole. Railway stations can group several platforms under one name.

![Where do you board with Centrum 01 selected](https://raw.githubusercontent.com/solarssk/ztm_warsaw/623fa8f7fe2c9322d3c21a9c8b33ca5a633d00a8/docs/images/onboarding-boarding.png)

### Choose the direction

Check the line, destination and operator together. Select **Submit** to confirm. The options reflect scheduled service today and tomorrow.

![Line 131 towards Metro Politechnika with WTP as the operator](https://raw.githubusercontent.com/solarssk/ztm_warsaw/623fa8f7fe2c9322d3c21a9c8b33ca5a633d00a8/docs/images/onboarding-route.png)

### Add the dashboard card

Open **Edit dashboard → Add card → ZTM Warsaw**. Select the stop and line. Use **Destination** for one direction.

![Departure board and both tile sizes with sample data](https://raw.githubusercontent.com/solarssk/ztm_warsaw/99e70eca7b7278eb2e57281ce0ad857776915a67/docs/images/board-en.png)

*Card examples using sample data; the configuration dialog uses the native Home Assistant form.*

Use **Add stop** on an existing line to include another boarding place. Open a stop’s settings to adjust walking time or find it again after an update. For example, set six minutes if that is how long it takes to reach the stop. The next departure sensor skips trips too close to catch.

When selecting a saved stop again, check the suggested public name and confirm the same stop number. The form keeps the search text if a request fails. Walking time and location are saved together after a valid selection. To follow the other side of a street, choose **Add stop** instead.

## Rail services

| Service | Look for | What to check |
| --- | --- | --- |
| SKM | An S line such as **S1** | Pick the station and check the destination. |
| Koleje Mazowieckie | A line such as **R1** or **RE31** | A station can serve both directions. |
| WKD | **WKD** | Look for a separate WKD station entry near the main railway station. |

New setups offer WTP and WKD stops in the Warsaw area. For national rail stations, the integration checks the metropolitan county and offers only SKM Warszawa and Koleje Mazowieckie. The search area does not determine ticket validity. See [coverage and source restrictions](03-Data-Coverage.md). For some KM and WKD journeys Transitous provides an estimated departure. The Warsaw GPS layer does not track those trains. A green dot describes punctuality. Where supplied, the route picker includes the operator name. The departure sensor exposes the Transitous route ID, operator and transport mode instead of empty city API fields. Existing stop and entity IDs stay unchanged; the provider route ID is diagnostic and may change with timetable updates.

## Vehicle GPS

Open **Settings → Devices & services → Warsaw Public Transport → Configure** on the line. Save your selection to reload that line.

| Setting | What appears | When positions are requested |
| --- | --- | --- |
| Vehicle pins | Line badges on the Home Assistant map and a pin on matching departures | While vehicle pins are enabled |
| Vehicle distance | A sensor in metres for each stop | In distance-only mode, within 15 minutes of the scheduled departure plus walking time |

Both options start off on new lines. A 1.2 vehicle setting carries over to both. You can enable either or both. For live pins on the board, also enable predictions and the GPS indicator in the card editor. The dashboard user needs permission to read the pin.

**Where to find vehicles.** Open a line and expand **Vehicles**. All its map pins share this group, even when the line serves several configured stops. Earlier betas listed vehicles outside the stop sub-entries. The group appears automatically when vehicle pins are enabled. Removing it turns off pins and keeps the stops and vehicle distance setting. To restore it, enable **Vehicle pins** in the line settings.

**How to read a pin.** The badge and device show the line. A pin reads `Brigade 04 → Centre` when the assignment is confirmed or `Vehicle 1234 → Centre` otherwise. The fleet number is always available in the pin’s attributes. The destination follows the matched trip. A brigade identifies a scheduled duty and may stay the same as the vehicle changes direction. The Warsaw GPS feed currently supplies no explicit brigade assignment. The integration never uses a fleet number or a trip ID as a substitute.

**Why a pin can disappear.** A vehicle can keep its last position through one missed update. After 90 seconds, a pin with a confirmed schedule match and equally recent duty evidence can stay for one more minute. A clock marks the last known position. A new assignment takes precedence. Two distinct full snapshots without the vehicle retire its default registration. An individually customised pin keeps its settings while off the map. Renaming a line device does not preserve old default pins.

[Show a map](05-Examples.md#stops-on-a-map), [Check a missing vehicle](06-Troubleshooting.md#vehicle-distance-in-20)

## Shared stop markers

A stop has one map marker even when several lines or operators serve it. Open the marker’s entity settings to change its name or icon. A custom name replaces the automatic label. The **Lines** attribute still lists the lines serving the stop.

Removing one line keeps the marker and its settings while another configured line still serves the stop. Removing the last line removes the marker. Sensors and calendars keep their existing IDs.

Earlier versions had no registry record for stop markers. On the first upgrade, check any cards that reference a specific `geo_location` ID if the lines loaded in a different order. Maps using `geo_location_sources: [ztm_warsaw]` need no changes.

## Optional entities

In the stop’s entity settings, enable any of these if needed.

| Entity suffix | Use |
| --- | --- |
| `_next_1`, `_next_2`, `_next_3` | Each of the next three scheduled departures after the first |
| `_timetable` | A calendar event for each scheduled departure |
| `_last_update` | The last time the timetable was fetched |

## Matching existing stops

During an [upgrade](01-Installation.md#upgrading-from-12), the integration uses the saved public stop name and location to match your boarding place. If that information is missing or ambiguous, choose the same stop again in its settings. New stops use local IDs. Copy entity IDs from Home Assistant when building automations.

## Removal

Open **Settings → Devices & services → Warsaw Public Transport**. Before deleting anything, check which automations and dashboard cards use the affected entities. If you only need to correct a stop, use its settings to find it again and keep its entity IDs.

- **One stop.** Open the menu beside the stop under its line, choose **Delete** and confirm. Choosing **Remove device** on the stop device also deletes the corresponding stop and its entities. Other stops on that line stay configured. A shared map marker can remain while another line uses it.
- **Last stop.** The line stays in Home Assistant. You can add another stop later or delete the empty line.
- **One line.** Open the menu beside the line itself and choose **Delete**. This removes its stops and entities together. Deleting the **Vehicles** group only turns off vehicle pins for that line.
- **Entire integration.** Remove each line, then [uninstall the files](01-Installation.md#uninstall). Remove unused dashboard cards and update automations that refer to deleted entities.

[How times and positions work →](04-Concepts.md)
