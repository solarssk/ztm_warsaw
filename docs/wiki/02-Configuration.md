# Configure your first line

**Settings → Devices & services → Add integration → Warsaw Public Transport**

## Choose a boarding place

1. In Home Assistant, open **Settings → Devices & services → Add integration**. Search for **Warsaw Public Transport** (in Polish: **Warszawski Transport Publiczny**).
2. In **Find a stop or station**, enter a public name, for example `Dw. Zachodni` or `Warszawa Zachodnia`. No city API key is needed.
3. In **Where do you board?**, choose the exact street pole or railway station. For example, `Dw. Zachodni 52` is a street boarding place; `Warszawa Zachodnia` is a railway station. Check the number on the sign, not just the name. A station may have several platforms.
4. In **Line, destination and operator**, check the line number, direction and operator before confirming. The list is based on scheduled service today and tomorrow, not all lines in Poland.
5. Open **Edit dashboard → Add card → ZTM Warsaw**. Select the stop and line. Use **Destination** for one direction.

![Departure board and both tile sizes with sample data](https://raw.githubusercontent.com/solarssk/ztm_warsaw/99e70eca7b7278eb2e57281ce0ad857776915a67/docs/images/board-en.png)

*Card examples using sample data; the configuration dialog uses the native Home Assistant form.*

Use **Add stop** on an existing line to include another boarding place. Open a stop’s settings to adjust walking time or find it again after an update. For example, set six minutes if that is how long it takes to reach the stop. The next departure sensor skips trips too close to catch.

## Rail services

| Service | Look for | What to check |
| --- | --- | --- |
| SKM | An S line such as **S1** | Pick the station and check the destination. |
| Koleje Mazowieckie | A line such as **R1** or **RE31** | A station can serve both directions. |
| WKD | **WKD** | Look for a separate WKD station entry near the main railway station. |

Search is limited to a rectangular Warsaw-area boundary and three source namespaces; the national railway source can also return other operators at a local station. This is not an official WTP tariff-zone boundary. See [coverage and source restrictions](03-Data-Coverage.md). For some KM and WKD journeys Transitous provides an estimated departure. The Warsaw GPS layer does not track those trains. A green dot describes punctuality. Where supplied, the route picker includes the operator name. The departure sensor exposes the Transitous route ID, operator and transport mode instead of empty city API fields. Existing stop and entity IDs stay unchanged; the provider route ID is diagnostic and may change with timetable updates.

## Vehicle GPS

Open **Settings → Devices & services → Warsaw Public Transport → Configure** on the line. Save your selection to reload that line.

| Setting | What appears | When positions are requested |
| --- | --- | --- |
| Vehicle pins | Line badges on the Home Assistant map and a pin on matching departures | While vehicle pins are enabled |
| Vehicle distance | A sensor in metres for each stop | In distance-only mode, within 15 minutes of the scheduled departure plus walking time |

Both options start off on new lines. A 1.2 vehicle setting carries over to both. You can enable either or both. For live pins on the board, also enable predictions and the GPS indicator in the card editor. The dashboard user needs permission to read the pin.

**What the label means.** The line and fleet number identify the vehicle. The destination follows the matched trip when it appears in a configured timetable. The feed does not report brigade assignments.

**Why a pin can disappear.** A stale position expires after 90 seconds. Two distinct full snapshots without the vehicle retire its default registration. An individually customised pin keeps its settings while off the map. Renaming a line device does not preserve old default pins.

[Show a map](05-Examples.md#stops-on-a-map) · [Check a missing vehicle](06-Troubleshooting.md#vehicle-distance-in-20)

## Optional entities

In the stop’s entity settings, enable any of these if needed.

| Entity suffix | Use |
| --- | --- |
| `_next_1`, `_next_2`, `_next_3` | Each of the next three scheduled departures after the first |
| `_timetable` | A calendar event for each scheduled departure |
| `_last_update` | The last time the timetable was fetched |

## Matching existing stops

During an [upgrade](01-Installation.md#upgrading-from-12), the integration uses the saved public stop name and location to match your boarding place. If that information is missing or ambiguous, choose the same stop again in its settings. New stops use local IDs. Copy entity IDs from Home Assistant when building automations.

[How times and positions work →](04-Concepts.md)
