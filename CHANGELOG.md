# Changelog

What changed, written for the people who use the integration. Entries are grouped under `### Added`, `### Changed`, `### Fixed` and `### Removed` ([Keep a Changelog](https://keepachangelog.com/en/1.1.0/)), and each is a bold title with one short, friendly sentence: what you can do now, not how it was built. The details are in the pull requests.

This file is the source of the GitHub Release notes, and a published Release is what makes Marketplace and HACS offer an update. A beta (`X.Y.ZbN`) takes its notes from `[Unreleased]`. A version that needs something from you starts with an `### Adopter action` list.

Releases before 1.1.4 are described on the [GitHub Releases](https://github.com/solarssk/ztm_warsaw/releases) page.

## [Unreleased]

### Adopter action

- **Back up before upgrading**: Version 2.0 removes saved city credentials from your lines, so restore your backup if you need to return to 1.x.
- **Check your stops**: If a stop could not be matched, open its settings and look it up again by name.
- **Shared line numbers**: If an existing stop becomes unavailable because several operators use its line number, open the stop settings, enable “Find this stop again in Transitous”, search for the stop and select the operator; your existing entity IDs stay the same.
- **Check vehicle automations**: Lines that showed vehicles keep their map and distance settings using GPS from zbiorkom.live.
- **Check timetable attributes**: City route, brigade, street ID and WTP timetable link attributes are retired; use the Transitous route ID when provided, and remember that first and last departures use the Warsaw calendar day.

### Added

- **Vehicles**: Each line with map pins enabled groups its vehicles separately from stops. Removing the group turns off pins and keeps distance settings.

- **Marketplace category**: Find Warsaw Public Transport under Public transport.
- **Wheelchair access**: Look for the wheelchair symbol on boards, tiles and trip details even without live predictions when the timetable confirms access.
- **Departure details**: Choose whether to show other destinations and keep the selected trip in view when times change.
- **Suburban trains**: Search for a WKD station or pick a Koleje Mazowieckie line at a railway station without an API key.
- **Next departures**: Choose how many later trips to see when you tap a departure and whether to include other destinations.
- **Departure tile**: Choose a small or large tile, highlight the countdown or clock and tap to open a dashboard view.
- **Trip details**: Tap a departure to compare times and see the vehicle on a map when its GPS position is confirmed.
- **Vehicle GPS**: Choose map pins and distance to the next scheduled vehicle separately in each line’s settings.
- **Departure board**: Add ZTM Warsaw from the dashboard card picker and choose stops, lines and a direction in the visual editor.
- **Live departures**: See delays, early departures and cancellations automatically while the card is visible.

### Changed

- **Vehicle groups**: Home Assistant now finds each line’s map device within its own entry without registry warnings at startup.
- **Vehicle pins**: Pins show the brigade when confirmed or the fleet number otherwise, with the line on the badge.
- **Warsaw rail**: New mainline searches offer SKM Warszawa and Koleje Mazowieckie while saved selections keep their IDs.
- **Map labels**: Vehicle numbers and directions are easier to distinguish, and matching vehicles can confirm wheelchair access.

- **Lines from different operators**: Choose the provider when multiple operators share a line number at the same stop; existing stops keep their entity IDs.
- **Departure information**: See the operator, transport mode and provider route ID where available, without empty city-only attributes.

- **Departure boards and tiles**: See when departures are loading, a line is unavailable or your filters hide every trip.
- **Large departure tile**: Read longer destinations on two lines and choose whether to show the boarding stop above them.
- **Vehicle map**: A loading indicator keeps the map controls out of the way while the map opens.
- **Vehicle list**: Pins disappear when GPS expires, and two consecutive updates must confirm an absence before unused entries are removed.
- **Trip map**: A small pin on the line badge opens into a map that follows the vehicle as its position changes.
- **Card updates**: Reload the dashboard after an update to see the latest tile layout.
- **Vehicle distance**: Ambiguous GPS matches leave the distance unknown.
- **Departure updates**: Changing stops clears old predictions, and the last departure accounts for cancellations and delays past midnight.
- **Destinations**: Moving the pointer over a departure no longer underlines its destination.
- **Last departure today**: Spot the last trip before it leaves and see tomorrow’s first line, destination and time when available.
- **Fixed card height**: Cards below the board stay in place as departures disappear, unless you turn off Fixed height in Appearance.
- **Card settings**: Each switch explains what it does and the preview keeps fresh predictions as you edit.
- **Departure times**: See the countdown and clock together, with tomorrow clearly marked and later days hidden.
- **Data sources**: Open the source links in the card editor without adding a footer to each departure board.
- **Departure board**: Spot changes beside each departure time and adjust the layout and predictions in two collapsible sections.
- **Later departures**: The card keeps later scheduled departures when predictions cover only the first few trips.
- **Clock changes**: Each later departure now has a timestamp so you can tell the two autumn hours apart.
- **Daily status**: The status shows when today’s service ends even if tomorrow’s timetable is already available.
- **Timetables without a key**: Use Transitous for stops, scheduled departures and tomorrow’s calendar without a city API token.

## [1.2.1] - 2026-11-04

Update through Marketplace or HACS and restart Home Assistant. No reconfiguration is needed.

### Changed

- **Installation with Marketplace**: the installation guide now covers Home Assistant 2026.11 and keeps the HACS instructions for older versions.

## [1.2.0] - 2026-10-23

Upgrading from 1.1.4: update through HACS and restart Home Assistant. Nothing has to be set up again.

### Adopter action

- **Your stops are grouped by line**: each line becomes one entry with its stops under it, and your sensors keep their names, IDs and settings. An automation or card that points at the old *device* needs choosing again, and there is no way back to 1.1.4, so take a backup first.
- **Home Assistant 2026.1 or newer**: this version needs it, and HACS will not offer the update on an older one, so you stay on 1.1.4 until you upgrade Home Assistant.
- **Replace an old key with a token now**: the City's old API stopped answering on 21 October 2026, so a line with an old key gets no new timetables. Get a token at [dane.um.warszawa.pl/pl/key-api](https://dane.um.warszawa.pl/pl/key-api) and paste it in the notice in Repairs.
- **More departures on every sensor**: each sensor now lists the next departure and the three after it, so the "number of departures" choice is gone.
- **Two entries for the same stop and line?** The second one never had a sensor, so remove it when Repairs tells you.

### Added

- **Works with the City's new API**: log in with a token from the new portal, and each key goes only to the right server.
- **A friendlier setup**: type a part of the stop's name, pick the pole and then a line that really stops there, and the City's abbreviations are understood. Tick *I know the numbers* to type them yourself.
- **Every stop of a line under one entry**: add another with **Add stop**, and each stop is a device of its own. Entries you already have are grouped for you.
- **Change your key any time**: **Configure** or **Reconfigure** swaps the key or token, and a token you already use is offered again instead of being pasted twice.
- **One notice for an old key**: Repairs and the integration page ask once for the whole line, and you can paste a token, reuse another line's (picked by its last four characters) or ignore the notice.
- **A notice when the City stays silent**: if a line gets no answer for hours (a revoked or expired token looks exactly like that), Repairs says so and tells you what to check. It goes by itself when the City answers.
- **A status in words**: every stop has a *Status* sensor that says what is going on (runs today, no more today, does not run today, timetables are being updated ...) in your language.
- **Next departures as their own entities** (off by default): switch on *Next 1*, *Next 2* or *Next 3* in the entity settings to use each following departure in a card or an automation.
- **First and last bus of the day**: every sensor has `Timetable, First Departure` and `Timetable, Last Departure`, so a card can still say "the last bus left at 23:41" after the last departure.
- **A walking time for every stop**: set how many minutes it takes you to walk to a stop (*Reconfigure* on the stop), and its sensor skips the departures you could not catch any more.
- **A calendar of departures** (off by default): switch it on in the entity settings to see the whole day in Home Assistant's calendar, or start an automation "8 minutes before the bus".
- **Stops and vehicles on the map**: every stop pole is one pin, and a line can show its vehicles too (*Configure* on the line, token needed) with the badge of its line in the colours of ZTM's own signs.
- **Everything the City says about a vehicle**: its brigade and planned destination, route, operator, depot, registration, year, make, model, floor, number of places, speed and course.
- **How far the bus is** (off by default, needs a token): switch on *Vehicle distance* in a stop's entity settings for an automation such as "the bus is 500 m away".
- **Entity names in your language**: the names of the sensors and the calendar are translated, and their IDs stay the same, so nothing you built on them breaks.
- **Eight languages**: the setup, notices, dialogs and README are now in Polish, Ukrainian, Russian, German, Spanish, French and Italian too. The new languages are machine-translated, so corrections are welcome.
- **Error messages in your language**: when the City does not answer or refuses a request, the message in the log and in the entry's state is translated too.
- **Download diagnostics**: one click gives you a file for bug reports, with your key hidden.
- **Delete a stop's old device**: when a stop is gone from a line, its leftover device has a *Delete* button, and a device still in use cannot be deleted by mistake.
- **Logo and icons**: the integration carries its own logo, and the next departures, the last update and the calendar have icons of their own.
- **Releases you can check**: each release has the integration as a signed zip, and the steps to verify it are in SECURITY.md.
- **A real manual**: the wiki is rewritten in short pages with a quick start, cards and automations to copy, and answers to common questions.

### Changed

- **The stop's name where you look for it**: entries are titled "Line 176 from Rondo Daszyńskiego 15" (a title you chose stays), and notices in Repairs name the line and the stop.
- **Clearer texts**: the README and the setup messages explain configuration, keys and errors more naturally in all eight languages.
- **Proper credits**: the sensor names the City of Warsaw, ZTM and the licence, and the README says plainly that these are scheduled departures.

### Fixed

- **Provider responses**: An oversized or malformed Transitous response is rejected without replacing the timetable with an empty board.

- **Night lines and midnight**: times after midnight follow the City's own timetable day, so no more "No service" gaps or yesterday's times.
- **Errors look like errors**: a rejected key or an unreadable answer shows as `unavailable`, not as a misleading "No service".
- **A quick second try after a hiccup**: if the City cannot be reached for a moment (right after Home Assistant starts, say), your sensors keep their timetable and ask again within minutes instead of an hour.
- **The stop's name stays after a slow start**: a sensor no longer loses its stop name and map pin when the City is slow to answer after a restart.
- **No more requests to the old API**: a line with an old key says why it has no timetable, the log says it once, and a new line cannot be set up with an old key.
- **A quiet log during an outage**: when the City is out for hours, the log says so once and the integration asks less and less often.
- **Lighter on the City**: the stop list is downloaded once for all your sensors, not once each.
- **No duplicate entries**: you can no longer add the same stop, pole and line twice.

## [1.1.4] - 2026-05-19

Upgrading from 1.1.3: update through HACS and restart Home Assistant. No reconfiguration is needed.

### Fixed

- Changing the number of departures in the options no longer crashes the reload.
- Every coordinator called the City of Warsaw API twice on startup; each line now fetches once.
- New entities always get a numeric entity ID such as `sensor.line_28_from_5161_03`, never one derived from the stop name. An existing entity with a name-based ID can be renamed in Settings > Devices & Services.
- The hourly refresh timer is cancelled when the integration is unloaded instead of leaking on every reload.

### Changed

- Connection errors are retried like timeouts; the sensor keeps the last known data during a short outage.
- API responses larger than 2 MB are refused.
- A sensor writes its state only when something changed, and schedules its own update at the next departure time instead of ticking every minute.
