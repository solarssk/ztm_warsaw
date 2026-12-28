# Changelog

[Przejście z 1.x na 2.0](docs/releases/upgrade-2.0.md#polski) | [Upgrading from 1.x](docs/releases/upgrade-2.0.md#english)

## [Unreleased]

## [2.0.2] - 2026-12-28

### Polski

#### ⚠️ Przy aktualizacji

- **Własne karty mapy.** Jeśli karta wskazuje znacznik przystanku po identyfikatorze encji, sprawdź, czy identyfikator nadal się zgadza.

#### ➕ Dodano

- **Mapa całej linii.** W szczegółach odjazdu można wyświetlić pojazdy z aktualną pozycją GPS w obu kierunkach.
- **Wyszukiwanie po numerze.** Wpisanie pełnego numeru, np. `1146/03`, pozwala wybrać konkretny słupek.

#### 🔄 Zmieniono

- **GPS autobusów i tramwajów.** Pozycje z mkuran.pl znów można powiązać z kursami w Transitous. Dotychczasowe ustawienia mapy i odległości pozostają bez zmian.
- **Szczegóły kursu.** Przed startem karta pokazuje planową godzinę rozpoczęcia kursu, jeśli jest znana. Po starcie pokazuje potwierdzoną pozycję z godziną pomiaru albo informację o braku pozycji.
- **Operator linii.** Gdy identyfikator zapisanego operatora nie pasuje już do kursów linii miejskiej, czujnik zgłasza błąd aktualizacji zamiast pustego rozkładu.

#### 🔧 Naprawiono

- **Zapisane przystanki.** Po zmianie formatu danych w Transitous rozkłady znów się wczytują bez ponownego dodawania przystanków.
- **Wyszukiwanie po nazwie.** Po wyborze przystanku znów widać dostępne słupki i perony metra.
- **Metro Świętokrzyska.** Wybór A14 pokazuje odjazdy M1, a C11 odjazdy M2. Każda lista obejmuje oba kierunki.
- **Duże rozkłady.** Zapytania o metro pomijają pobliskie przystanki uliczne. Jeśli rozkład przekracza limit rozmiaru, integracja pobiera go w dwóch częściach i zapisuje dopiero po otrzymaniu obu.
- **Wspólne znaczniki.** Usunięcie jednej z kilku linii na przystanku nie zmienia już identyfikatora, własnej nazwy ani ikony wspólnego znacznika.
- **Zużycie pamięci.** Home Assistant zwalnia pamięć po nieudanych wyszukiwaniach i usuwa nieaktualne rozkłady również po zamknięciu pulpitu.

#### 🔒 Bezpieczeństwo

- **Testy kart.** Serwer testowy Lovelace udostępnia tylko pliki z listy utworzonej przy starcie. Zmiana dotyczy wyłącznie testów.

#### ℹ️ Znane ograniczenia

- **GPS konkretnego kursu.** Jeśli brakuje aktualnej pozycji lub nie da się jednoznacznie przypisać pojazdu do odjazdu, karta nie pokazuje jego odległości. Mapa linii nadal pokazuje pojazdy z aktualną pozycją.

### English

#### ⚠️ Adopter action

- **Custom map cards.** If a card references a stop marker by entity ID, check that the ID still matches after updating.

#### ➕ Added

- **Line map.** Open a departure to see vehicles with recent GPS positions in both directions.
- **Search by number.** Enter the full boarding point number, such as `1146/03`, to select a specific stop pole.

#### 🔄 Changed

- **Bus and tram GPS.** Positions from mkuran.pl can now be matched to Transitous trips again. Existing map and distance settings are preserved.
- **Trip details.** Before a trip starts, the card shows its scheduled start time when known. Once the trip starts, it shows a confirmed position with its timestamp or indicates that no position is available.
- **Line operator.** If the saved operator ID no longer matches a city line’s trips, the sensor reports an update error instead of showing an empty timetable.

#### 🔧 Fixed

- **Saved stops.** Timetables load again after the Transitous data format change without having to add stops again.
- **Search by name.** Selecting a stop once again lists its boarding points and metro platforms.
- **Świętokrzyska metro station.** Selecting A14 shows M1 departures and C11 shows M2 departures. Each list covers both directions.
- **Large timetables.** Metro requests exclude nearby street stops. If a timetable exceeds the size limit, the integration fetches it in two parts and saves it only after both arrive.
- **Shared markers.** Removing one of several lines at a stop now preserves the shared marker’s entity ID, custom name and icon.
- **Memory use.** Home Assistant frees memory after unsuccessful searches and clears expired timetables even after the dashboard closes.

#### 🔒 Security

- **Card tests.** The Lovelace test server serves only files listed at startup. This change affects tests only.

#### ℹ️ Known limitations

- **GPS for individual trips.** If the position is stale or no single vehicle matches a departure, the distance is unavailable. The line map still shows vehicles with recent positions.

## [2.0.1] - 2026-12-27

### Polski

#### 🔄 Zmieniono

- **Przerwa w wyszukiwaniu.** Po przekroczeniu limitu zapytań wyszukiwanie przystanków zostaje wstrzymane na czas wskazany przez Transitous.

#### 🔧 Naprawiono

- **Przywracanie odjazdów.** Jeśli brakuje lokalizacji przystanku, w sekcji Naprawy pojawia się instrukcja ponownego wyboru przystanku.

### English

#### 🔄 Changed

- **Stop searches pause automatically.** When Transitous limits requests, Home Assistant waits as long as the service recommends before searching again.

#### 🔧 Fixed

- **Restoring departures.** If a stop has no location, Repairs shows how to select the stop again.

## [2.0.0] - 2026-12-27

### Polski

#### ➕ Dodano

- **Tablica odjazdów i kafelki.** Karty można skonfigurować w edytorze Home Assistanta. Szczegóły kursu pokazują kolejne odjazdy, prognozy i potwierdzoną dostępność dla osób na wózkach.
- **Pozycje GPS ze zbiorkom.live.** Mapę i odległość pojazdu możesz włączyć osobno dla każdej linii.

#### 🔄 Zmieniono

- **Rozkłady z Transitous.** Integracja działa bez klucza miejskiego API i pobierania plików GTFS. Obejmuje też połączenia KM i WKD w aglomeracji warszawskiej.
- **Identyfikatory encji z 1.2.1 pozostają bez zmian.** Jeśli nie uda się dopasować przystanku, wybierz go ponownie w ustawieniach linii.

### English

#### ➕ Added

- **Departure board and tiles.** Configure both in the Home Assistant visual editor. Trip details show later departures, predictions and confirmed wheelchair access.
- **GPS positions from zbiorkom.live.** You can enable the map and vehicle distance separately for each line.

#### 🔄 Changed

- **Timetables from Transitous.** The integration works without a city API key or GTFS downloads. It also covers KM and WKD services in the Warsaw area.
- **Entity IDs from 1.2.1 stay the same.** If a stop cannot be matched, select it again in the line settings.

## [2.0.0b6] - 2026-12-26

### Polski

#### 🔧 Naprawiono

- **Start Home Assistanta.** Grupowanie pojazdów nie powoduje już dwóch ostrzeżeń. Ustawienia linii pozostają bez zmian.

### English

#### 🔧 Fixed

- **Startup warnings.** Home Assistant no longer logs two warnings when grouping vehicles. Your line settings stay the same.

## [2.0.0b5] - 2026-12-26

### Polski

#### ➕ Dodano

- **Każda linia z włączoną mapą** ma osobną grupę pojazdów. Możesz wyłączyć pinezki i nadal mierzyć odległość.
- **Dostępność dla osób na wózkach** mogą teraz potwierdzić również dane pojazdu przypisanego do kursu.

#### 🔄 Zmieniono

- **Pinezka pojazdu** pokazuje numer taborowy i znany kierunek. Jeśli dostawca potwierdzi przydział brygady, jej numer zastąpi numer taborowy.
- **Wyszukiwanie przystanków** obejmuje aglomerację warszawską, a na wspólnych stacjach kolejowych znajdziesz SKM i KM. Zapisane przystanki zachowują identyfikatory.

#### 🔧 Naprawiono

- **Odpowiedzi Transitous.** Zbyt duża lub nieprawidłowa odpowiedź nie zastępuje już rozkładu pustą tablicą.

### English

#### ➕ Added

- **Each line with map pins** has its own vehicle group. You can turn off pins and keep distance tracking on.
- **Wheelchair access** can also be confirmed by data from the vehicle matched to a trip.

#### 🔄 Changed

- **Vehicle pins** show the fleet number and the destination when known. A confirmed brigade number replaces the fleet number.
- **Stop search** covers the Warsaw metropolitan area and offers SKM and KM at shared mainline stations. Saved stops keep their IDs.

#### 🔧 Fixed

- **Transitous responses.** An oversized or malformed response no longer replaces the timetable with an empty board.

## [2.0.0b4] - 2026-12-25

### Polski

#### 🔄 Zmieniono

- **Testy kart i czujników.** Dodatkowe testy obejmują też dni bez odjazdów. Wygląd kart i ustawienia pozostają bez zmian.

### English

#### 🔄 Changed

- **Card and sensor tests.** Additional tests cover days without departures. Card layouts and settings stay the same.

## [2.0.0b3] - 2026-12-25

### Polski

#### ➕ Dodano

- **Wybierz przewoźnika**, gdy kilku operatorów używa tego samego numeru linii na przystanku. Jeśli po aktualizacji przystanek jest niedostępny, wyszukaj go ponownie w ustawieniach.

#### 🔧 Naprawiono

- **Status linii** pozostaje widoczny, nawet gdy brakuje części danych przewoźnika.

### English

#### ➕ Added

- **Choose the operator** when several operators use the same line number at a stop. If a stop becomes unavailable after upgrading, search for it again in its settings.

#### 🔧 Fixed

- **Service status** stays visible when some operator details are missing.

## [2.0.0b2] - 2026-12-25

### Polski

#### ➕ Dodano

- **Symbol wózka** pojawia się na tablicy, kafelku i w szczegółach kursu, gdy rozkład potwierdza dostępność, także bez prognozy na żywo.

#### 🔄 Zmieniono

- **Atrybuty odjazdu** pokazują przewoźnika, środek transportu i identyfikator trasy, jeśli są dostępne. Puste pola po miejskim API zniknęły.
- **W Marketplace** znajdziesz integrację w kategorii transportu publicznego.

### English

#### ➕ Added

- **The wheelchair symbol** appears on boards, tiles and trip details when the timetable confirms access, even without a live prediction.

#### 🔄 Changed

- **Departure attributes** show the operator, transport mode and route ID when available. Empty fields from the former city API are gone.
- **In Marketplace**, find the integration under Public transport.

## [2.0.0b1] - 2026-12-25

### Polski

#### ➕ Dodano

- **Transitous** dostarcza rozkłady i prognozy bez klucza miejskiego API. Możesz wyszukać również połączenia SKM, KM i WKD.
- **W edytorze pulpitu** wybierz tablicę odjazdów lub kafelek. Dotknij odjazdu, żeby zobaczyć kolejne kursy i mapę, jeśli pojazd ma potwierdzoną pozycję.
- **Mapa i odległość do pojazdu** działają niezależnie dla każdej linii. Pozycje pochodzą ze zbiorkom.live, bez pobierania pełnego rozkładu GTFS.

### English

#### ➕ Added

- **Transitous** provides timetables and predictions without a city API key. You can also search for SKM, KM and WKD services.
- **In the dashboard editor**, choose a departure board or tile. Tap a departure to see later trips and a map when the vehicle position is confirmed.
- **Map pins and vehicle distance** can be enabled separately for each line. Positions come from zbiorkom.live without downloading the full GTFS timetable.

## [1.2.1] - 2026-11-04

### Polski

#### ⚠️ Przy aktualizacji

- **Instalacja.** Zaktualizuj integrację przez Marketplace lub HACS i uruchom ponownie Home Assistant. Linie i przystanki zachowują ustawienia, a minimalna wersja Home Assistanta to nadal 2026.1.
- **Przejście z HACS.** Po aktualizacji do Home Assistanta 2026.11 zainstalowane repozytoria HACS i ich aktualizacje trafiają automatycznie do Marketplace.

#### ➕ Dodano

- **Test na Home Assistant 2026.11.0.** Automatyczny test konfiguruje linię, pobiera rozkład z symulatora miejskiego API, sprawdza czujnik i wyładowuje integrację.

#### 🔄 Zmieniono

- **Marketplace i HACS.** Instrukcje w ośmiu wersjach językowych README i w wiki opisują instalację przez Marketplace od Home Assistanta 2026.11 oraz przez HACS na wcześniejszych wersjach.
- **Narzędzia projektu.** Zaktualizowano zależności używane do sprawdzania kodu i przygotowywania wydań.

#### ℹ️ Znane ograniczenia

- **Zakres testów.** Pełny zestaw testów przeszedł na wersjach 2026.1 i 2026.10.4. Na wersji 2026.11.0 narzędzia testowe pozwalały wówczas sprawdzić tylko podstawowy scenariusz.

### English

#### ⚠️ Adopter action

- **Installation.** Update through Marketplace or HACS and restart Home Assistant. Lines and stops keep their settings, and the minimum Home Assistant version remains 2026.1.
- **Moving from HACS.** Upgrading to Home Assistant 2026.11 automatically transfers installed HACS repositories and their updates to Marketplace.

#### ➕ Added

- **Home Assistant 2026.11.0 test.** An automated check sets up a line, fetches a timetable from a local simulation of the city API, checks the sensor and unloads the integration.

#### 🔄 Changed

- **Marketplace and HACS.** The README in all eight languages and the wiki cover Marketplace installation from Home Assistant 2026.11 and HACS on older versions.
- **Project tools.** Dependencies for code checks and release preparation were updated.

#### ℹ️ Known limitations

- **Test scope.** The full suite passed on 2026.1 and 2026.10.4. At the time, the test tools supported only the basic scenario on 2026.11.0.

## [1.2.0] - 2026-10-23

### Polski

#### ⚠️ Przy aktualizacji

- **Kopia zapasowa.** Przed aktualizacją z 1.1.4 przez HACS wykonaj kopię zapasową, bo migracji nie można cofnąć. Po aktualizacji uruchom ponownie Home Assistant.
- **Wersja Home Assistanta.** Wymagana jest wersja 2026.1 lub nowsza. Na starszych wersjach HACS pozostawia integrację w wersji 1.1.4.
- **Token zamiast klucza.** Stare API miasta przestało odpowiadać 21 października 2026 r. Wygeneruj bezpłatny [token](https://dane.um.warszawa.pl/pl/key-api) dla wszystkich linii i wklej go w sekcji Naprawy.
- **Urządzenia.** Czujniki zachowują nazwy, identyfikatory i ustawienia. W automatyzacjach i kartach wskazujących stare urządzenie wybierz je ponownie.
- **Powielone wpisy.** Jeśli sekcja Naprawy wskazuje drugi wpis tej samej linii i przystanku, usuń wpis bez czujnika.

#### ➕ Dodano

- **Nowe API miasta.** Integracja obsługuje tokeny i wysyła każde poświadczenie tylko do właściwego serwera.
- **Wybór przystanku.** Wpisz fragment nazwy lub miejski skrót, wybierz słupek i jedną z obsługujących go linii. Numery można też wpisać ręcznie.
- **Przystanki jednej linii.** Istniejące przystanki trafiają automatycznie pod jeden wpis linii. Każdy ma osobne urządzenie, a kolejne można dodać w ustawieniach linii.
- **Zmiana danych dostępowych.** Konfiguracja linii pozwala zmienić klucz lub token i ponownie użyć zapisanego tokenu.
- **Powiadomienie o starym kluczu.** W sekcji Naprawy i na stronie integracji pojawia się jedno zgłoszenie na linię. Można je zignorować, wkleić nowy token lub wybrać istniejący po czterech ostatnich znakach.
- **Brak odpowiedzi miasta.** Po kilku godzinach bez odpowiedzi w sekcji Naprawy pojawia się sugestia sprawdzenia ważności tokenu. Znika po wznowieniu odpowiedzi.
- **Stan kursowania.** Czujnik statusu informuje, czy linia dziś kursuje, czy odjechał ostatni pojazd lub czy trwa aktualizacja rozkładu.
- **Kolejne odjazdy.** W ustawieniach encji można osobno włączyć trzy domyślnie wyłączone czujniki kolejnych odjazdów do kart i automatyzacji.
- **Pierwszy i ostatni odjazd.** Atrybuty `Timetable, First Departure` i `Timetable, Last Departure` pozostają dostępne również po ostatnim kursie.
- **Czas dojścia.** Po ustawieniu czasu dojścia dla przystanku czujnik pomija odjazdy, na które nie można już zdążyć.
- **Kalendarz odjazdów.** Po włączeniu domyślnie wyłączonego kalendarza można przeglądać rozkład dnia i uruchamiać automatyzacje przed odjazdem.
- **Mapa.** Każdy słupek ma jeden znacznik. Po podaniu tokenu można włączyć pojazdy dla wybranej linii z oznaczeniami w kolorach ZTM.
- **Dane pojazdu.** Zależnie od danych miasta widać brygadę, kierunek, trasę, operatora, zajezdnię, rejestrację, rocznik, markę, model, rodzaj podłogi, liczbę miejsc, prędkość i kierunek jazdy.
- **Odległość od pojazdu.** Domyślnie wyłączony czujnik wymaga tokenu. Można go użyć do uruchomienia automatyzacji, gdy autobus zbliży się do przystanku na 500 m.
- **Nazwy encji.** Nazwy czujników i kalendarza są tłumaczone bez zmiany identyfikatorów encji.
- **Osiem języków.** Konfiguracja, komunikaty, okna i README są dostępne po angielsku, polsku, ukraińsku, rosyjsku, niemiecku, hiszpańsku, francusku i włosku. Nowe tłumaczenia przygotowano maszynowo.
- **Komunikaty błędów.** Dziennik i stan wpisu pokazują przetłumaczone informacje o braku odpowiedzi lub odrzuceniu zapytania.
- **Diagnostyka.** Plik dołączany do zgłoszenia błędu ukrywa klucz dostępu.
- **Usuwanie urządzeń.** Po usunięciu przystanku można usunąć pozostałe urządzenie. Urządzenia nadal używane są chronione przed usunięciem.
- **Logo i ikony.** Integracja ma własne logo, a kolejne odjazdy, ostatnia aktualizacja i kalendarz mają osobne ikony.
- **Podpisane wydania.** Do wydania dołączono podpisane archiwum ZIP. Instrukcja weryfikacji znajduje się w `SECURITY.md`.
- **Wiki.** Krótkie instrukcje obejmują pierwsze kroki, przykładowe karty i automatyzacje oraz odpowiedzi na częste pytania.

#### 🔄 Zmieniono

- **Tytuły wpisów.** Wpisy i komunikaty w sekcji Naprawy zawierają linię i przystanek. Własne tytuły pozostają bez zmian.
- **Teksty konfiguracji.** README i komunikaty w ośmiu językach dokładniej opisują konfigurację, dane dostępowe i błędy.
- **Źródło danych.** Czujnik podaje miasto Warszawę, ZTM i licencję. README wyjaśnia, że godziny pochodzą z rozkładu.

#### ➖ Usunięto

- **Wybór liczby odjazdów.** Każdy czujnik pokazuje najbliższy odjazd i trzy kolejne.

#### 🔧 Naprawiono

- **Linie nocne.** Po północy odjazdy uwzględniają dzień rozkładowy miasta, dzięki czemu nie znikają i nie pokazują wczorajszych godzin.
- **Błędy API.** Odrzucony klucz lub nieczytelna odpowiedź powodują stan `unavailable` zamiast informacji o braku kursów.
- **Ponawianie zapytań.** Po krótkiej awarii czujniki zachowują rozkład i ponawiają zapytanie po kilku minutach zamiast po godzinie.
- **Powolny start.** Opóźniona odpowiedź po restarcie nie usuwa już nazwy przystanku ani znacznika mapy.
- **Stare klucze.** Integracja nie odpytuje wyłączonego API, wyjaśnia przyczynę braku rozkładu i zapisuje komunikat raz. Stary klucz nie pozwala dodać nowej linii.
- **Dłuższe awarie.** Integracja zapisuje jedno ostrzeżenie i stopniowo wydłuża odstępy między próbami.
- **Lista przystanków.** Wszystkie czujniki korzystają ze wspólnie pobranej listy.
- **Duplikaty.** Nie można ponownie dodać tej samej linii na tym samym słupku.

### English

#### ⚠️ Adopter action

- **Backup.** Back up Home Assistant before updating from 1.1.4 through HACS because the migration cannot be undone. Restart Home Assistant after updating.
- **Home Assistant version.** Version 2026.1 or later is required. HACS keeps older installations on 1.1.4.
- **Token instead of a key.** The old city API stopped responding on 21 October 2026. Get a free [token](https://dane.um.warszawa.pl/pl/key-api) for all lines and enter it in Repairs.
- **Devices.** Sensors keep their names, IDs and settings. Select the device again in any automation or card that references the old device.
- **Duplicate entries.** If Repairs flags a second entry for the same line and stop, remove the entry without a sensor.

#### ➕ Added

- **New city API.** The integration accepts tokens and sends each credential only to the appropriate server.
- **Stop selection.** Enter part of a name or a city abbreviation, choose a boarding point and select a line that serves it. Numbers can also be entered manually.
- **Stops grouped by line.** Existing stops move under one entry per line. Each stop has its own device, and *Add stop* lets you add another.
- **Credential changes.** Use *Configure* or *Reconfigure* to change a key or token or reuse a saved token.
- **Old key notice.** Repairs and the integration page show one notice per line. Dismiss it, paste a token or choose a saved token by its last four characters.
- **No response from the city.** After hours without a response, Repairs suggests checking for an expired or revoked token. The notice clears when the city responds.
- **Service status.** A status sensor shows whether the line runs today, service has ended or the timetable is being updated.
- **Later departures.** Enable *Next 1*, *Next 2* or *Next 3* in entity settings to use individual departures in cards or automations. These sensors are off by default.
- **First and last departures.** The `Timetable, First Departure` and `Timetable, Last Departure` attributes remain available after the last trip.
- **Walking time.** Set a walking time for each stop to skip departures you can no longer catch.
- **Departure calendar.** Enable the optional calendar to see a full day of trips and trigger automations before departure.
- **Map.** Each boarding point has one pin. With a token, each line can show vehicles with badges in ZTM colours.
- **Vehicle details.** City data can include brigade, destination, route, operator, depot, registration, year, make, model, floor type, capacity, speed and heading.
- **Vehicle distance.** This optional sensor requires a token. Use it to trigger an automation when a bus is 500 m from the stop.
- **Entity names.** Sensor and calendar names are translated while entity IDs stay the same.
- **Eight languages.** Setup, notices, dialogs and README are available in English, Polish, Ukrainian, Russian, German, Spanish, French and Italian. The new translations were machine-generated.
- **Error messages.** Logs and entry status show translated messages when the city rejects a request or fails to respond.
- **Diagnostics.** Download a file for bug reports with the access key hidden.
- **Device removal.** Delete an unused device after removing its stop. Devices still in use are protected from deletion.
- **Logo and icons.** The integration has its own logo and separate icons for later departures, the last update and the calendar.
- **Signed releases.** Each release includes a signed ZIP archive. See `SECURITY.md` for verification instructions.
- **Wiki.** Short guides cover setup, sample cards and automations, and common questions.

#### 🔄 Changed

- **Entry titles.** Entries and Repairs notices identify the line and stop. Custom titles stay the same.
- **Setup text.** The README and setup messages explain configuration, credentials and errors in all eight languages.
- **Data source.** The sensor credits the City of Warsaw, ZTM and the licence. The README explains that departures are scheduled.

#### ➖ Removed

- **Departure count setting.** Each sensor now lists the next departure and the three after it.

#### 🔧 Fixed

- **Night lines.** After midnight, times follow the city’s timetable day to avoid gaps and departures from the previous day.
- **API errors.** Rejected keys and unreadable responses set the state to `unavailable` instead of indicating no service.
- **Retries.** During a brief outage, sensors keep the timetable and retry within minutes instead of an hour.
- **Slow startup.** A delayed response after restart no longer removes the stop name or map pin.
- **Old keys.** The integration stops querying the retired API, explains the missing timetable and logs the reason once. Old keys cannot be used to add a line.
- **Long outages.** The integration logs one warning and gradually increases the interval between retries.
- **Stop list.** All sensors share a single download of the stop list.
- **Duplicates.** The same line cannot be added twice at one boarding point.

## [1.1.4] - 2026-05-19

### Polski

#### ⚠️ Przy aktualizacji

- **Aktualizacja z 1.1.3.** Zaktualizuj integrację przez HACS i uruchom ponownie Home Assistant. Ponowna konfiguracja nie jest potrzebna.

#### 🔄 Zmieniono

- **Błędy połączenia.** Integracja ponawia zapytanie tak samo jak po przekroczeniu czasu oczekiwania. Podczas krótkiej awarii czujnik zachowuje ostatnie dane.
- **Rozmiar odpowiedzi.** Integracja odrzuca odpowiedzi API większe niż 2 MB.
- **Aktualizacja czujnika.** Czujnik zapisuje stan tylko po zmianie i planuje aktualizację na godzinę odjazdu zamiast sprawdzać stan co minutę.

#### 🔧 Naprawiono

- **Liczba odjazdów.** Zmiana liczby odjazdów w opcjach nie powoduje już błędu przeładowania.
- **Uruchamianie.** Przy starcie każda linia wysyła jedno zapytanie do miejskiego API zamiast dwóch.
- **Identyfikatory encji.** Nowe encje używają numerów, np. `sensor.line_28_from_5161_03`. Starszy identyfikator oparty na nazwie przystanku można zmienić w ustawieniach urządzeń i usług.
- **Przeładowanie.** Wyłączenie integracji anuluje godzinny harmonogram odświeżania, więc kolejne przeładowania nie tworzą dodatkowych zadań.

### English

#### ⚠️ Adopter action

- **Upgrading from 1.1.3.** Update through HACS and restart Home Assistant. No reconfiguration is needed.

#### 🔄 Changed

- **Connection errors.** The integration retries failed connections just like timeouts. The sensor keeps the last known data during short outages.
- **Response size.** The integration rejects API responses larger than 2 MB.
- **Sensor updates.** The sensor writes its state only when it changes and schedules an update at the next departure instead of checking every minute.

#### 🔧 Fixed

- **Departure count.** Changing the number of departures in the options no longer breaks reloading.
- **Startup.** Each line calls the city API once at startup instead of twice.
- **Entity IDs.** New entities use numbers, such as `sensor.line_28_from_5161_03`. Rename an older name-based ID under Settings → Devices & Services.
- **Reloading.** Unloading the integration cancels its hourly refresh timer so repeated reloads do not accumulate scheduled tasks.
