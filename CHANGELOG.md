# Changelog

[Przejście z 1.x na 2.0](docs/releases/upgrade-2.0.md#polski) | [Upgrading from 1.x](docs/releases/upgrade-2.0.md#english)

## [Unreleased]

### Adopter action

- **Własne karty mapy.** Jeśli karta wskazuje konkretny identyfikator znacznika przystanku, po aktualizacji sprawdź, czy nadal pasuje.
- **Custom map cards.** If a card references a stop marker by entity ID, check that ID after upgrading.

### Polski

- **Metro.** Na Świętokrzyskiej wybierzesz właściwą linię dla danego peronu, a duże rozkłady łatwiej się wczytują.
- **Operator linii.** Gdy zmieni się identyfikator operatora warszawskiej linii, zobaczysz błąd aktualizacji zamiast pustego rozkładu.
- **Wyszukiwanie przystanków.** Znów można wybrać słupek po nazwie lub wpisać jego numer, np. `1146/03`.
- **Zapisane przystanki.** Rozkłady wracają po zmianie formatu danych bez ponownego dodawania przystanków.
- **Dostępność GPS.** Pojazdy widać na mapie linii, ale przy różnych identyfikatorach kursu w rozkładzie i GPS brakuje pozycji i odległości dla konkretnego odjazdu.
- **Mapa całej linii.** W szczegółach odjazdu sprawdzisz planowy start kursu, gdy brakuje GPS, i zobaczysz na mapie pojazdy linii w obu kierunkach.
- **Własna nazwa przystanku na mapie.** Nazwa i ikona znacznika zostają po usunięciu jednej z kilku linii na tym samym przystanku.
- **Mniejsze zużycie pamięci.** Po wyszukaniu wielu przystanków Home Assistant automatycznie zwalnia pamięć zajmowaną przez nieaktualne rozkłady.

### English

- **Metro.** At Świętokrzyska, each platform shows its own line, and large timetables load more reliably.
- **Line operator.** If the operator ID changes for a Warsaw line, you’ll see an update error instead of an empty timetable.
- **Stop search.** Find a stop by name again or enter its full number, such as `1146/03`.
- **Saved stops.** Timetables work again after the data format change without having to add your stops again.
- **GPS availability.** Vehicles still appear on the line map, but when the timetable and GPS use different trip IDs, the selected departure has no position or distance.
- **Line map.** Open a departure to see the scheduled start when GPS is missing or view vehicles in both directions on one map.
- **Custom stop names on the map.** A stop marker keeps its name and icon when one of several lines serving the stop is removed.
- **Lower memory use.** After a search across many stops, Home Assistant automatically frees the memory used by expired timetables.

## [2.0.1] - 2026-12-27

### Polski

Po aktualizacji do 2.0 na części przystanków mogło zabraknąć odjazdów. Teraz Home Assistant podpowiada, jak je przywrócić.

- 🛠️ **Przywracanie odjazdów.** Jeśli brakuje lokalizacji przystanku, w sekcji Naprawy pojawia się instrukcja ponownego wyboru przystanku.
- 🕒 **Przerwa w wyszukiwaniu.** Po przekroczeniu limitu zapytań wyszukiwanie przystanków zostaje wstrzymane na czas wskazany przez Transitous.

### English

Departures could disappear from some stops after the upgrade to 2.0. Home Assistant now explains how to restore them.

- 🛠️ **Restoring departures.** If a stop has no location, Repairs shows how to select the stop again.
- 🕒 **Stop searches pause automatically.** When Transitous limits requests, Home Assistant waits as long as the service recommends before searching again.

## [2.0.0] - 2026-12-27

### Polski

- **Przeniosłem rozkłady do Transitous.** Integracja działa bez klucza miejskiego API i pobierania plików GTFS. Obejmuje też połączenia KM i WKD w aglomeracji warszawskiej.
- **Zachowałem identyfikatory encji z 1.2.1.** Jeśli nie uda się dopasować przystanku, wybierz go ponownie w ustawieniach linii.
- **Dodałem tablicę odjazdów i kafelki** z edytorem w Home Assistant. Szczegóły kursu pokazują kolejne odjazdy, prognozy i potwierdzoną dostępność dla osób na wózkach.
- **Dodałem pozycje GPS ze zbiorkom.live.** Mapę i odległość pojazdu możesz włączyć osobno dla każdej linii.

### English

- **I moved timetables to Transitous.** The integration works without a city API key or GTFS downloads. It also covers KM and WKD services in the Warsaw area.
- **I kept entity IDs from 1.2.1.** If a stop cannot be matched, select it again in the line settings.
- **I added a departure board and tiles** with a visual editor in Home Assistant. Trip details show later departures, predictions and confirmed wheelchair access.
- **I added GPS positions from zbiorkom.live.** You can enable the map and vehicle distance separately for each line.

## [2.0.0b6] - 2026-12-26

### Polski

- **Usunąłem dwa ostrzeżenia** pojawiające się przy starcie Home Assistanta podczas grupowania pojazdów. Ustawienia linii pozostają bez zmian.

### English

- **I fixed two startup warnings** that Home Assistant logged when grouping vehicles. Your line settings stay the same.

## [2.0.0b5] - 2026-12-26

### Polski

- **Każda linia z włączoną mapą** ma osobną grupę pojazdów. Możesz wyłączyć pinezki i nadal mierzyć odległość.
- **Pinezka pojazdu** pokazuje numer taborowy i znany kierunek. Jeśli dostawca potwierdzi przydział brygady, jej numer zastąpi numer taborowy.
- **Wyszukiwanie przystanków** obejmuje aglomerację warszawską, a na wspólnych stacjach kolejowych znajdziesz SKM i KM. Zapisane przystanki zachowują identyfikatory.
- **Dostępność dla osób na wózkach** mogą teraz potwierdzić również dane pojazdu przypisanego do kursu.

### English

- **Each line with map pins** has its own vehicle group. You can turn off pins and keep distance tracking on.
- **Vehicle pins** show the fleet number and the destination when known. A confirmed brigade number replaces the fleet number.
- **Stop search** covers the Warsaw metropolitan area and offers SKM and KM at shared mainline stations. Saved stops keep their IDs.
- **Wheelchair access** can also be confirmed by data from the vehicle matched to a trip.

## [2.0.0b4] - 2026-12-25

### Polski

- **Rozszerzyłem testy** kart, czujników i obsługi dni bez odjazdów. Wygląd kart i ustawienia pozostają bez zmian.

### English

- **I expanded tests** for cards, sensors and days without departures. Card layouts and settings stay the same.

## [2.0.0b3] - 2026-12-25

### Polski

- **Wybierz przewoźnika**, gdy kilku operatorów używa tego samego numeru linii na przystanku. Jeśli po aktualizacji przystanek jest niedostępny, wyszukaj go ponownie w ustawieniach.
- **Status linii** pozostaje widoczny, nawet gdy brakuje części danych przewoźnika.

### English

- **Choose the operator** when several operators use the same line number at a stop. If a stop becomes unavailable after upgrading, search for it again in its settings.
- **Service status** stays visible when some operator details are missing.

## [2.0.0b2] - 2026-12-25

### Polski

- **Symbol wózka** pojawia się na tablicy, kafelku i w szczegółach kursu, gdy rozkład potwierdza dostępność, także bez prognozy na żywo.
- **Atrybuty odjazdu** pokazują przewoźnika, środek transportu i identyfikator trasy, jeśli są dostępne. Usunąłem puste pola po miejskim API.
- **W Marketplace** znajdziesz integrację w kategorii transportu publicznego.

### English

- **The wheelchair symbol** appears on boards, tiles and trip details when the timetable confirms access, even without a live prediction.
- **Departure attributes** show the operator, transport mode and route ID when available. I removed empty fields from the former city API.
- **In Marketplace**, find the integration under Public transport.

## [2.0.0b1] - 2026-12-25

### Polski

- **Transitous** dostarcza rozkłady i prognozy bez klucza miejskiego API. Możesz wyszukać również połączenia SKM, KM i WKD.
- **W edytorze pulpitu** wybierz tablicę odjazdów lub kafelek. Dotknij odjazdu, żeby zobaczyć kolejne kursy i mapę, jeśli pojazd ma potwierdzoną pozycję.
- **Mapa i odległość do pojazdu** działają niezależnie dla każdej linii. Pozycje pochodzą ze zbiorkom.live, bez pobierania pełnego rozkładu GTFS.

### English

- **Transitous** provides timetables and predictions without a city API key. You can also search for SKM, KM and WKD services.
- **In the dashboard editor**, choose a departure board or tile. Tap a departure to see later trips and a map when the vehicle position is confirmed.
- **Map pins and vehicle distance** can be enabled separately for each line. Positions come from zbiorkom.live without downloading the full GTFS timetable.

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
