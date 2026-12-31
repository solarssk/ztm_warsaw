# Changelog

[Przejście z 1.x na 2.0](docs/releases/upgrade-2.0.md#polski) | [Upgrading from 1.x](docs/releases/upgrade-2.0.md#english)

## [Unreleased]

### Polski

#### 🔧 Naprawiono

- **Przerwy w działaniu GPS.** Przy dłuższej awarii zapasowego źródła integracja rzadziej ponawia połączenia, a pozycje ze Zbiorkomu nadal odświeżają się jak zwykle.

### English

#### 🔧 Fixed

- **GPS outages.** During a prolonged backup outage, the integration retries less often while positions from Zbiorkom continue to update as usual.

## [2.1.1] - 2026-12-29

### Polski

#### 🔄 Zmieniono

- **GPS pojazdów.** Po włączeniu GPS integracja pobiera pozycje najpierw ze Zbiorkomu, a w razie braków sprawdza aktualne dane z mkuran.pl.
- **Widok odjazdów.** Lista, oba kafelki i szczegóły kursu uwzględniają opóźnienia i odwołania ze Zbiorkomu, gdy brakuje prognozy z Transitous.

#### 🔧 Naprawiono

- **Rozkład podczas awarii.** Po nieudanym odświeżeniu nadal widać nadchodzące kursy z ostrzeżeniem, jeśli rozkład ma mniej niż dwie godziny.
- **Opóźnienia i odwołania.** Krótka przerwa w prognozach nie usuwa od razu ostatniej informacji o opóźnieniu lub odwołaniu.
- **Punktualność na liście.** Lista i kafelki pokazują ten sam status, a pusta kropka oznacza prognozę przed rozpoczęciem kursu.
- **Pętle autobusowe.** Prognoza może uwzględnić różne nazwy kierunku po potwierdzeniu przebiegu pętli.
- **Wyjazdy z zajezdni.** Łatwiej zobaczyć autobus przy właściwym odjeździe, gdy rozkład i GPS inaczej określają początek kursu.
- **Ostatnia pozycja GPS.** Przy krótkiej przerwie w śledzeniu kursu pinezka z zegarem pokazuje ostatnią znaną pozycję przez dodatkową minutę.
- **Punktualne odjazdy.** Zielona kropka na obu rozmiarach kafelka pojawia się także wtedy, gdy dodatkowa prognoza dokładnie pokrywa się z rozkładem.
- **Kafelki odjazdów.** Opóźnienie jest widoczne na obu rozmiarach kafelka bez dodatkowego wiersza pod godziną.
- **Brak odjazdów.** Gdy Transitous zwraca pusty rozkład, na tablicy widać brak kursów zamiast błędu pobierania danych.
- **GPS autobusów nocnych.** Przypisanie autobusu do kursu jest sprawdzane także przy zamkniętym panelu.
- **Prognozy odjazdów.** Na tablicy i kafelkach mogą pozostać także kursy opóźnione o ponad 10 minut.
- **Pozycje pojazdów.** Gdy brakuje pozycji jednej linii, zapasowe źródło może ją uzupełnić bez zmiany danych pozostałych linii.
- **Pinezki na mapie.** Po jednym pominiętym odczycie pinezka pozostaje na mapie, chyba że pojazd zmienił linię lub jego brygadę przejął inny pojazd.
- **Kompaktowa tablica.** Przy jednym odjeździe podpis źródła prognozy mieści się pod godziną bez przewijania.
- **GPS przy odjeździe.** Po odzyskaniu pozycji pinezka może wrócić przed kolejnym odświeżeniem tablicy.
- **Diagnostyka GPS.** Błąd zapasowego źródła widać także wtedy, gdy brakuje pozycji tylko jednej linii.
- **Wyszukiwanie przystanków.** Przystanki WTP można znaleźć również wtedy, gdy wyszukiwarka pokazuje przystanki innego przewoźnika o tej samej nazwie.
- **Dziennik Home Assistant.** Przy błędach rozkładu i GPS łatwiej sprawdzisz, co zawiodło i czy integracja ponowi próbę.
- **GPS przed odjazdem.** Autobus przypisany do kolejnego kursu tej samej linii widać na mapie już podczas poprzedniego przejazdu, także w nocy.
- **Link w szczegółach.** Mała ikona obok źródła danych zastępuje podkreślenie i wskazuje, że link otwiera się w nowej karcie.
- **Szczegóły odjazdu.** Gdy brakuje pozycji GPS, karta nie wyświetla już godziny rozpoczęcia kursu obok odjazdu z wybranego przystanku.
- **Pinezka GPS.** Lista i oba kafelki znów pokazują pinezkę, gdy znana jest aktualna pozycja pojazdu obsługującego dany kurs.
- **Minuty opóźnienia.** Karta oblicza opóźnienie i wcześniejszy odjazd na podstawie wyświetlanych godzin.
- **Punktualność.** Przy różnicy poniżej minuty karta pokazuje zieloną kropkę i oznacza kurs jako punktualny.
- **Kolejne pociągi.** W szczegółach wieczornego kursu znów widać poranne odjazdy w wybranym kierunku.
- **Opóźnione odjazdy.** Otwarte szczegóły pozostają przy wybranym kursie, nawet gdy inny pojazd odjedzie wcześniej.
- **GPS kursu.** W szczegółach odjazdu znów można zobaczyć pojazd, nawet gdy dwa kursy tej samej linii zaczynają się jednocześnie w przeciwnych kierunkach.
- **Ostatni kurs.** Do pokazania odległości od przystanku nie jest już potrzebny kolejny kurs tej samej brygady.
- **Mapa pojazdów.** Po restarcie znikają nieużywane wpisy pojazdów, w tym autobusy nocne po zakończeniu kursów.

### English

#### 🔄 Changed

- **Vehicle GPS.** With GPS enabled, the integration checks Zbiorkom first and uses fresh positions from mkuran.pl to fill gaps.
- **Departure overview.** The list, both tiles and trip details now use delays and cancellations from Zbiorkom when Transitous has no forecast.

#### 🔧 Fixed

- **Timetables during outages.** After a failed refresh, upcoming departures remain visible with a warning if the timetable is less than two hours old.
- **Delays and cancellations.** A brief gap in predictions no longer immediately clears the last reported delay or cancellation.
- **On-time departures on the list.** The list and tiles now agree, with a hollow dot for forecasts before the trip starts.
- **Bus loops.** A forecast can match different destination labels when the route through the loop is confirmed.
- **Buses leaving the depot.** More departures show their assigned bus when the timetable and GPS use different starting points.
- **Last known position.** During a brief gap in tracking a confirmed trip, a pin with a clock shows the last known position for one extra minute.
- **On-time departures.** Both tile sizes now show a green dot when a supplemental forecast exactly matches the timetable.
- **Departure tiles.** Both tile sizes show delays without adding a row below the departure time.
- **No departures.** When Transitous returns an empty timetable, the board shows that there are no departures instead of a download error.
- **Night bus GPS.** Night buses can now be matched to departures even with the dashboard closed.
- **Departure forecasts.** Trips delayed by more than ten minutes can now stay on the board and tiles.
- **Vehicle positions.** When positions disappear for one line, the backup can fill that gap without switching other lines.
- **Map pins.** A pin survives one missed update unless the vehicle changes lines or another vehicle takes over its duty.
- **Compact board.** A single departure and its forecast source fit without scrolling.
- **Departure GPS.** A recovered pin can reappear before the next board refresh.
- **GPS diagnostics.** Backup errors now appear even when only one line is missing.
- **Stop search.** Warsaw Public Transport stops can be found even when the name search returns stops with the same name from another operator.
- **Home Assistant logs.** Timetable and GPS errors now explain what went wrong and whether the integration will retry.
- **GPS before departure.** A bus assigned to a later trip on the same line now appears on the map while it finishes the previous trip, even across midnight.
- **Source link.** A small icon replaces the underline in trip details and shows that the link opens in a new tab.
- **Departure details.** When GPS is unavailable, the card no longer shows the time at the first stop alongside the departure time at your stop.
- **GPS indicator.** The list and both tile sizes show a pin whenever a fresh vehicle position matches that departure.
- **Delay in minutes.** The number of minutes early or late now matches the difference between the times shown on the card.
- **On time.** When the reported time differs by less than a minute, the card shows a green dot and marks the trip as on time.
- **Next trains.** Evening trip details can show the next morning’s departures in the selected direction.
- **Delayed departures.** Open trip details stay with the selected departure even when another service overtakes it.
- **Trip location.** Departure details can show the right vehicle even when two trips on the same line start at the same time in opposite directions.
- **Last trip.** Vehicle distance is available even when the vehicle has no later trip on the same duty.
- **Vehicle map.** After a restart, unused vehicles disappear from the map, including night buses that have finished service.

## [2.1.0] - 2026-12-28

### Polski

#### ➕ Dodano

- **Diagnostyka prognoz.** W diagnostyce przystanku widać, czy pobrano odjazdy z Transitous, czy Zbiorkom uzupełnił prognozy i kiedy można ponowić próbę.

#### 🔄 Zmieniono

- **Ponowny wybór przystanku.** Formularz podpowiada zapisaną nazwę, zachowuje wpisany tekst po błędzie i wyjaśnia, kiedy trzeba wybrać ten sam numer słupka.
- **Ustawienia GPS.** Opis wskazuje oba źródła pozycji i wyjaśnia, kiedy pojawi się odległość pojazdu.
- **Karta i kafelki.** Godziny i punktualność pochodzą z Transitous, a dodatkowe dane ze Zbiorkomu i link do źródła widać po otwarciu kursu.

#### 🔧 Naprawiono

- **Autobusy i tramwaje.** Przy włączonych prognozach szczegóły kursu mogą pokazać opóźnienie lub odwołanie ze Zbiorkomu nawet przy wyłączonym GPS.
- **Szczegóły opóźnionego kursu.** Po planowej godzinie odjazdu szczegóły pozostają otwarte, dopóki aktualna prognoza wskazuje późniejszy odjazd.
- **Ruchliwe przystanki.** Karta uwzględnia spóźnione kursy z ostatnich 10 minut i nadal sprawdza prognozy oraz odwołania dla 20 nadchodzących odjazdów.
- **Punktualność.** Karta pokazuje różnice poniżej minuty w sekundach i oznacza punktualny odjazd tylko wtedy, gdy prognoza zgadza się z rozkładem.
- **Kolej i metro.** W szczegółach kursu nie pojawia się już komunikat o braku GPS dla linii bez obsługi lokalizacji.
- **Dostępność prognoz.** Gdy jeden przystanek nie odpowiada na czas, karta nadal pobiera prognozy dla pozostałych przystanków.
- **Uruchamianie integracji.** Gdy nie uda się pobrać rozkładu, komunikat o automatycznym ponowieniu próby pojawia się w języku interfejsu.
- **Mapa kursu.** Przycisk wszystkich pojazdów ma osobny odstęp od mapy, a informacja o dopasowaniu i link do źródła zajmują mniej miejsca.

### English

#### ➕ Added

- **Forecast diagnostics.** Stop diagnostics show whether Transitous returned departures, whether Zbiorkom filled any gaps and how long to wait before retrying.

#### 🔄 Changed

- **Selecting a stop again.** The form suggests the saved name, keeps your search after an error and explains when to choose the same stop number.
- **GPS settings.** The description names both sources of vehicle positions and explains when distance is available.
- **Board and tiles.** Times and punctuality come from Transitous, and opening a departure reveals any extra data from Zbiorkom with a link to the source.

#### 🔧 Fixed

- **Buses and trams.** With predictions on, trip details can show a delay or cancellation from Zbiorkom even with GPS off.
- **Delayed trips.** After the scheduled departure time, trip details stay open as long as a fresh forecast still puts the departure ahead.
- **Busy stops.** The card checks for late trips from the past 10 minutes while keeping forecasts and cancellations for the next 20 departures.
- **Punctuality.** The card shows differences of less than a minute in seconds and marks a trip on time only if the prediction matches the timetable.
- **Rail and metro.** Trip details no longer report missing GPS for services without location support.
- **Forecast availability.** If a forecast request times out at one stop, the card continues checking other stops.
- **Setup.** If the timetable cannot be loaded, Home Assistant explains the automatic retry in the interface language.
- **Trip map.** The all-vehicles button has space above the map, and the trip-match note and source link take up less room.

## [2.0.3] - 2026-12-28

### Polski

#### 🔄 Zmieniono

- **Zapasowe źródło GPS.** Przy włączonym GPS karta, mapa i czujnik odległości korzystają ze Zbiorkomu, gdy mkuran.pl przestaje dostarczać aktualne dane.
- **Szczegóły odjazdu.** Karta informuje o awarii GPS i oznacza kursy dopasowane według rozkładu.
- **Prace serwisowe w Warszawie.** Gdy oba źródła GPS zawiodą, w szczegółach odjazdu pojawi się informacja o pracach serwisowych, jeśli miasto je potwierdzi.

#### 🔧 Naprawiono

- **Usuwanie urządzenia przystanku.** Opcja „Usuń urządzenie” usuwa powiązany przystanek z danej linii i zachowuje linię oraz pozostałe przystanki.
- **Mapa linii.** Gdy brakuje przydziałów do kursów, na mapie nadal widać pojazdy z aktualną pozycją GPS.
- **Przerwa w aktualizacji GPS.** Diagnostyka odróżnia stary plik, nieaktualne pozycje i brak danych dla całej Warszawy.

### English

#### 🔄 Changed

- **Backup GPS source.** If GPS is enabled and mkuran.pl stops providing current data, the card, map and distance sensor switch to Zbiorkom.
- **Departure details.** The card reports GPS outages and labels trips matched using the timetable.
- **City maintenance.** If both GPS feeds fail, departure details show any maintenance notice confirmed on Warsaw’s open data portal.

#### 🔧 Fixed

- **Removing a stop device.** Choosing “Remove device” removes the associated stop from that line and keeps the line and its other stops.
- **Line map.** Vehicles with fresh GPS positions remain visible when trip assignments are unavailable.
- **Stalled GPS updates.** Diagnostics distinguish an outdated file, expired vehicle positions and a citywide loss of GPS data.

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

- **Tablica odjazdów i kafelki.** Karty można skonfigurować w edytorze Home Assistant. Szczegóły kursu pokazują kolejne odjazdy, prognozy i potwierdzoną dostępność dla osób na wózkach.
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

- **Start Home Assistant.** Grupowanie pojazdów nie powoduje już dwóch ostrzeżeń. Ustawienia linii pozostają bez zmian.

### English

#### 🔧 Fixed

- **Startup warnings.** Home Assistant no longer logs two warnings when grouping vehicles. Your line settings stay the same.

## [2.0.0b5] - 2026-12-26

### Polski

#### ➕ Dodano

- **Grupowanie pojazdów.** Każda linia z włączoną mapą ma osobną grupę pojazdów. Możesz wyłączyć pinezki i nadal mierzyć odległość.
- **Dostępność dla osób na wózkach.** Karta może potwierdzić dostępność kursu także na podstawie danych przypisanego pojazdu.

#### 🔄 Zmieniono

- **Oznaczenie pojazdu.** Pinezka pokazuje numer taborowy i znany kierunek. Jeśli dostawca potwierdzi przydział brygady, jej numer zastąpi numer taborowy.
- **Wyszukiwanie przystanków.** Wyszukiwarka obejmuje aglomerację warszawską, a na wspólnych stacjach kolejowych znajdziesz SKM i KM. Zapisane przystanki zachowują identyfikatory.

#### 🔧 Naprawiono

- **Odpowiedzi Transitous.** Zbyt duża lub nieprawidłowa odpowiedź nie zastępuje już rozkładu pustą tablicą.

### English

#### ➕ Added

- **Vehicle groups.** Each line with map pins has its own vehicle group. You can turn off pins and keep distance tracking on.
- **Wheelchair access.** Data from the vehicle matched to a trip can also confirm accessibility.

#### 🔄 Changed

- **Vehicle details.** Map pins show the fleet number and the destination when known. A confirmed brigade number replaces the fleet number.
- **Stop search.** The search covers the Warsaw metropolitan area and offers SKM and KM at shared mainline stations. Saved stops keep their IDs.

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

- **Wybór przewoźnika.** Wybierz przewoźnika, gdy kilku operatorów używa tego samego numeru linii na przystanku. Jeśli po aktualizacji przystanek jest niedostępny, wyszukaj go ponownie w ustawieniach.

#### 🔧 Naprawiono

- **Status linii.** Brak części danych przewoźnika nie ukrywa już informacji o kursowaniu linii.

### English

#### ➕ Added

- **Operator selection.** Choose the operator when several operators use the same line number at a stop. If a stop becomes unavailable after upgrading, search for it again in its settings.

#### 🔧 Fixed

- **Service status.** Missing operator details no longer hide the service status.

## [2.0.0b2] - 2026-12-25

### Polski

#### ➕ Dodano

- **Dostępność.** Symbol wózka pojawia się na tablicy, kafelku i w szczegółach kursu, gdy rozkład potwierdza dostępność, także bez prognozy na żywo.

#### 🔄 Zmieniono

- **Dane kursu.** Atrybuty odjazdu pokazują przewoźnika, środek transportu i identyfikator trasy, jeśli są dostępne. Puste pola po miejskim API zniknęły.
- **Marketplace.** Integrację znajdziesz w kategorii transportu publicznego.

### English

#### ➕ Added

- **Accessibility.** The wheelchair symbol appears on boards, tiles and trip details when the timetable confirms access, even without a live prediction.

#### 🔄 Changed

- **Trip details.** Departure attributes show the operator, transport mode and route ID when available. Empty fields from the former city API are gone.
- **Marketplace.** Find the integration under Public transport.

## [2.0.0b1] - 2026-12-25

### Polski

#### ➕ Dodano

- **Rozkłady i prognozy.** Transitous dostarcza rozkłady i prognozy bez klucza miejskiego API. Możesz wyszukać również połączenia SKM, KM i WKD.
- **Karty odjazdów.** W edytorze pulpitu wybierz tablicę odjazdów lub kafelek. Dotknij odjazdu, żeby zobaczyć kolejne kursy i mapę, jeśli pojazd ma potwierdzoną pozycję.
- **Mapa i odległość.** Dla każdej linii można osobno włączyć mapę i pomiar odległości do pojazdu. Pozycje pochodzą ze zbiorkom.live, bez pobierania pełnego rozkładu GTFS.

### English

#### ➕ Added

- **Timetables and predictions.** Transitous provides timetables and predictions without a city API key. You can also search for SKM, KM and WKD services.
- **Departure cards.** In the dashboard editor, choose a departure board or tile. Tap a departure to see later trips and a map when the vehicle position is confirmed.
- **Vehicle locations.** Map pins and distance tracking can be enabled separately for each line. Positions come from zbiorkom.live without downloading the full GTFS timetable.

## [1.2.1] - 2026-11-05

### Polski

#### ⚠️ Przy aktualizacji

- **Instalacja.** Zaktualizuj integrację przez Marketplace lub HACS i uruchom ponownie Home Assistant. Linie i przystanki zachowują ustawienia, a minimalna wersja Home Assistant to nadal 2026.1.
- **Przejście z HACS.** Po aktualizacji do Home Assistant 2026.11 zainstalowane repozytoria HACS i ich aktualizacje trafiają automatycznie do Marketplace.

#### ➕ Dodano

- **Test na Home Assistant 2026.11.0.** Automatyczny test konfiguruje linię, pobiera rozkład z symulatora miejskiego API, sprawdza czujnik i wyładowuje integrację.

#### 🔄 Zmieniono

- **Marketplace i HACS.** Instrukcje w ośmiu wersjach językowych README i w wiki opisują instalację przez Marketplace od Home Assistant 2026.11 oraz przez HACS na wcześniejszych wersjach.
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
- **Wersja Home Assistant.** Wymagana jest wersja 2026.1 lub nowsza. Na starszych wersjach HACS pozostawia integrację w wersji 1.1.4.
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

## [1.2.0b10] - 2026-10-23

### Polski

#### ➕ Dodano

- **Szczegóły pojazdu.** Na mapie można sprawdzić kierunek, trasę, planowany przyjazd, prędkość i dostępne dane o pojeździe oraz przewoźniku.

#### 🔄 Zmieniono

- **Nazwy encji.** Nazwy czujników i kalendarza są dostępne w ośmiu językach bez zmiany identyfikatorów encji.
- **Odległość.** Home Assistant nie zapisuje już długoterminowych statystyk chwilowej odległości pojazdu.
- **Lista pojazdów.** Pojazdy jednej linii są zgrupowane na jednym urządzeniu i znikają z listy, gdy miasto przestaje je zgłaszać.

#### 🔧 Naprawiono

- **Powielone znaczniki.** Po wyłączeniu jednej z linii na wspólnym przystanku na mapie pozostaje tylko jeden znacznik słupka.

### English

#### ➕ Added

- **Vehicle details.** The map shows the destination, route, scheduled arrival, speed and available vehicle and operator details.

#### 🔄 Changed

- **Entity names.** Sensor and calendar names are available in eight languages without changing entity IDs.
- **Distance.** Home Assistant no longer keeps long-term statistics for live vehicle distance.
- **Vehicle list.** Vehicles on the same line share a device and leave the list when the city stops reporting them.

#### 🔧 Fixed

- **Duplicate markers.** Unloading a line at a shared stop now leaves just one marker for that boarding point.

## [1.2.0b9] - 2026-10-23

### Polski

#### ➕ Dodano

- **Kierunek podróży.** Po wpisaniu nazwy przystanku można wybrać kierunek i linię kursującą danego dnia.
- **Skróty nazw.** Wyszukiwanie rozpoznaje pełne nazwy, np. „Dworzec Centralny” znajduje „Dw. Centralny”.

#### 🔄 Zmieniono

- **Wybór tokenu.** Na początku konfiguracji można wybrać zapisany token lub wkleić nowy.
- **Czujniki odległości.** Włączenie pojazdów na mapie tworzy aktywne czujniki odległości z nazwami przystanków.

#### 🔧 Naprawiono

- **Odnośnik do portalu.** Adres strony do pobrania tokenu nie dzieli się już w połowie w oknach konfiguracji.

### English

#### ➕ Added

- **Travel direction.** Enter the stop name and choose a direction and a line running that day.
- **Stop abbreviations.** Search accepts full names, so “Dworzec Centralny” finds “Dw. Centralny”.

#### 🔄 Changed

- **Token selection.** At the start of setup, select a saved token or paste a new one.
- **Distance sensors.** Showing vehicles on the map enables distance sensors named after their stops.

#### 🔧 Fixed

- **Portal link.** The link to the token portal no longer breaks in the middle of the address during setup.

## [1.2.0b8] - 2026-10-22

### Polski

#### ➕ Dodano

- **Mapa linii.** Widoczność pojazdów można włączyć już podczas konfiguracji linii z tokenem.

#### 🔄 Zmieniono

- **Wybór przystanku.** Przystanek, słupek i linię można wybrać z list na podstawie danych miasta.

#### 🔧 Naprawiono

- **Powiadomienia.** Linia ze starym kluczem wyświetla jedno powiadomienie o potrzebie wymiany klucza.

### English

#### ➕ Added

- **Line map.** Enable vehicle positions when setting up a line with a token.

#### 🔄 Changed

- **Stop selection.** Choose a stop, boarding point and line from lists based on city data.

#### 🔧 Fixed

- **Notifications.** A line with a legacy key now shows a single replacement notice.

## [1.2.0b7] - 2026-10-22

### Polski

#### ⚠️ Przy aktualizacji

- **Stary klucz.** Po wyłączeniu starego API miasta zastąp klucz tokenem w sekcji Naprawy, aby ponownie pobierać rozkłady.

#### ➕ Dodano

- **Odległość pojazdu.** Opcjonalny czujnik podaje odległość pojazdu od przystanku do wykorzystania w automatyzacjach.

#### 🔄 Zmieniono

- **Znaczniki.** Każdy słupek ma jeden znacznik z numerem, a pojazdy mają oznaczenia swoich linii.
- **Stare API.** Integracja przestaje wysyłać zapytania ze starym kluczem i zgłasza problem na stronie linii.

### English

#### ⚠️ Adopter action

- **Legacy key.** After the old city API stopped responding, a token in Repairs is required to resume timetable updates.

#### ➕ Added

- **Vehicle distance.** An optional sensor reports the distance to the stop for use in automations.

#### 🔄 Changed

- **Markers.** Each boarding point has one numbered marker and vehicles display their line badges.
- **Legacy API.** The integration stops sending requests with an old key and flags the problem on the line page.

## [1.2.0b6] - 2026-10-22

### Polski

#### ➕ Dodano

- **Pojazd na mapie.** Po włączeniu opcjonalnej encji z tokenem można zobaczyć pojazd najbliższego kursu, jego numer i odległość od przystanku.

#### 🔄 Zmieniono

- **Wybór tokenu.** Jeśli linie korzystają z różnych tokenów, w sekcji Naprawy można wybrać właściwy token.
- **Instrukcja.** Wiki zawiera krótsze strony z opisem pierwszych kroków i przykładami kart.

#### 🔧 Naprawiono

- **Przerwy w dostępie.** Po krótkiej przerwie integracja szybko ponawia zapytanie, a podczas dłuższej awarii ogranicza powtarzające się wpisy w dzienniku.

### English

#### ➕ Added

- **Vehicle map.** Enable the optional vehicle entity with a token to see the next vehicle, its number and its distance from the stop.

#### 🔄 Changed

- **Token selection.** When lines use different tokens, Repairs lets you choose which one to reuse.
- **Guide.** The wiki has shorter pages with setup instructions and example cards.

#### 🔧 Fixed

- **Outages.** The integration retries promptly after a brief interruption and limits repeated log messages during longer outages.

## [1.2.0b5] - 2026-10-21

### Polski

#### ➕ Dodano

- **Wyszukiwanie przystanków.** Wpisz fragment nazwy przystanku, wybierz słupek, a następnie linię.
- **Stan rozkładu.** Czujnik stanu informuje, czy linia dziś kursuje i czy pozostały jeszcze odjazdy.
- **Pierwszy i ostatni kurs.** Atrybuty czujnika pokazują godzinę pierwszego i ostatniego odjazdu.

#### 🔄 Zmieniono

- **Dane dostępowe.** W menu linii można zmienić klucz, a w sekcji Naprawy wybrać token używany już przez inną linię.
- **Lista linii.** Nazwy wpisów zawierają obsługiwane przystanki, a kalendarz i dodatkowe czujniki mają własne ikony.
- **Błędy miasta.** Komunikaty w wybranym języku wyjaśniają problemy z dostępem do miejskich danych.

### English

#### ➕ Added

- **Stop search.** Enter part of a stop name, select a boarding point and then choose a line.
- **Service status.** A status sensor indicates whether the line runs today and whether any departures remain.
- **First and last trips.** Sensor attributes show the first and last departure times.

#### 🔄 Changed

- **Credentials.** Change the key from the line menu or reuse another line’s token in Repairs.
- **Line list.** Entry titles list the stops served, and the calendar and additional sensors have their own icons.
- **City data errors.** Messages explain problems accessing city data in your selected language.

## [1.2.0b4] - 2026-10-19

### Polski

#### ➕ Dodano

- **Języki.** Konfiguracja, komunikaty i instrukcje są dostępne w ośmiu językach.
- **Usuwanie urządzeń.** Po usunięciu przystanku z linii można usunąć również pozostałe po nim urządzenie.

#### 🔄 Zmieniono

- **Wygląd.** Integracja ma własne logo i ikonę, a wszystkie linie mają okrągłe oznaczenia.
- **Naprawy.** Powiadomienie o starym kluczu można zignorować lub od razu podać token.

#### 🔒 Bezpieczeństwo

- **Weryfikacja pobrania.** Podpis dołączony do archiwum ZIP umożliwia sprawdzenie pochodzenia paczki.

### English

#### ➕ Added

- **Languages.** Setup, messages and instructions are available in eight languages.
- **Removing devices.** After removing a stop from a line, you can also delete its leftover device.

#### 🔄 Changed

- **Appearance.** The integration has its own logo and icon, and all lines use round badges.
- **Repairs.** Dismiss the legacy key notice or enter a token directly.

#### 🔒 Security

- **Download verification.** The signature supplied with the ZIP lets you verify the origin of the package.

## [1.2.0b3] - 2026-10-19

### Polski

#### ➕ Dodano

- **Czas dojścia.** Dla każdego przystanku można ustawić czas dojścia, aby czujnik pomijał kursy, na które nie da się już zdążyć.
- **Osobne czujniki.** Trzy kolejne odjazdy można włączyć jako niezależne encje.
- **Wymiana klucza.** Token można wkleić bezpośrednio w powiadomieniu w sekcji Naprawy.

#### 🔄 Zmieniono

- **Oznaczenia linii.** Mapa i karty pokazują numer linii w kolorach oznaczeń ZTM.
- **Numer przystanku.** Pole numeru przystanku jest początkowo puste przy konfiguracji i dodawaniu kolejnego przystanku.

### English

#### ➕ Added

- **Walking time.** Set a walking time for each stop to skip departures you can no longer catch.
- **Separate sensors.** The three following departures can be enabled as individual entities.
- **Key replacement.** Paste a token directly into the Repairs notice.

#### 🔄 Changed

- **Line badges.** The map and cards display the line number in ZTM colours.
- **Stop ID.** The stop ID field starts empty during setup and when adding another stop.

## [1.2.0b2] - 2026-10-19

### Polski

#### ⚠️ Przy aktualizacji

- **Kopia zapasowa.** Przed migracją z 1.1.4 wykonaj kopię zapasową, bo powrót do poprzedniego układu urządzeń wymaga jej przywrócenia.
- **Karty i automatyzacje.** Po migracji ponownie wybierz urządzenia w kartach i automatyzacjach, które odwołują się do urządzeń zamiast encji.
- **Wersja systemu.** Wymagana jest wersja Home Assistant 2026.1 lub nowsza.

#### ➕ Dodano

- **Dodawanie przystanków.** Do istniejącej linii można dodać kolejny przystanek bez tworzenia osobnego wpisu.
- **Oznaczenia linii.** Kolorowe znaczniki na mapie pokazują numer linii.

#### 🔄 Zmieniono

- **Grupowanie.** Przystanki są zgrupowane według linii, a czujniki zachowują nazwy, identyfikatory i ustawienia.
- **Konfiguracja.** Nazwa wpisu zawiera przystanek, a opcje podpowiadają zamianę starego klucza na token.

### English

#### ⚠️ Adopter action

- **Backup.** Back up before migrating from 1.1.4 because restoring the old device layout requires that backup.
- **Cards and automations.** After migration, select the devices again in cards and automations that refer to devices instead of entities.
- **System version.** Home Assistant 2026.1 or later is required.

#### ➕ Added

- **Adding stops.** Add another stop to an existing line without creating a separate entry.
- **Line badges.** Coloured map markers show the line number.

#### 🔄 Changed

- **Grouping.** Stops are grouped by line while sensors retain their names, IDs and settings.
- **Setup.** The entry title includes the stop and the options suggest replacing a legacy key with a token.

## [1.2.0b1] - 2026-10-19

### Polski

#### ⚠️ Przy aktualizacji

- **Powtórzone wpisy.** Jeśli ta sama linia i słupek są dodane dwukrotnie, usuń wpis bez czujnika.

#### ➕ Dodano

- **Nowe API miasta.** Można użyć tokenu z nowego portalu i zmienić dane dostępowe w opcjach bez usuwania linii.
- **Kalendarz.** Opcjonalny kalendarz pokazuje odjazdy z wybranego przystanku.
- **Mapa.** Współrzędne w atrybutach czujnika pozwalają wyświetlić przystanek na mapie.
- **Diagnostyka.** Można pobrać plik diagnostyczny bez klucza API i tokenu.
- **Naprawy.** Home Assistant sygnalizuje powtarzające się odrzucenia starego klucza.
- **Polski formularz.** Konfiguracja jest dostępna po polsku, a wiki opisuje kolejne kroki instalacji.

#### 🔄 Zmieniono

- **Liczba odjazdów.** Każdy czujnik pokazuje najbliższy odjazd i trzy kolejne, więc formularz nie pyta już o ich liczbę.
- **Urządzenia.** W Home Assistant 2026.10 każdy wpis ma osobne urządzenie.
- **Źródło danych.** Opis rozróżnia godziny rozkładowe i dane na żywo, a czujnik podaje źródło danych i licencję.

#### 🔧 Naprawiono

- **Linie nocne.** Odjazdy po północy są przypisane do właściwego dnia rozkładowego.
- **Błędy API.** Po odrzuceniu klucza lub otrzymaniu nieczytelnej odpowiedzi czujnik zgłasza niedostępność zamiast braku kursów.
- **Uruchamianie.** Integracja ponawia połączenie po nieudanym starcie i pobiera wspólną listę przystanków dla wszystkich czujników.
- **Konfiguracja.** Formularz pomija zbędne spacje i blokuje ponowne dodanie tej samej linii na tym samym słupku.

### English

#### ⚠️ Adopter action

- **Duplicate entries.** If a line and boarding point appear twice, remove the entry without a sensor.

#### ➕ Added

- **New city API.** Use a token from the new portal and change credentials in the options without removing the line.
- **Calendar.** An optional calendar shows departures from the selected stop.
- **Map.** Coordinates in the sensor attributes let you display the stop on a map.
- **Diagnostics.** The downloadable diagnostics file excludes the API key and token.
- **Repairs.** Home Assistant flags repeated rejections of a legacy key.
- **Polish setup.** Setup is available in Polish and the wiki covers installation step by step.

#### 🔄 Changed

- **Departure count.** Each sensor shows the next departure and three more, so setup no longer asks how many to display.
- **Devices.** On Home Assistant 2026.10 each entry has its own device.
- **Data source.** The description distinguishes scheduled times from live data, and the sensor lists the source and licence.

#### 🔧 Fixed

- **Night routes.** Departures after midnight now belong to the correct service day.
- **API errors.** A rejected key or unreadable response marks the sensor as unavailable instead of reporting no service.
- **Startup.** The integration retries after a failed startup and shares one stop list across all sensors.
- **Setup.** The form trims extra spaces and prevents adding the same line at the same boarding point twice.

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

## [1.1.4b7] - 2026-05-19

### Polski

#### 🔧 Naprawiono

- **Uruchamianie.** Przy starcie czujnik korzysta z już pobranego rozkładu i nie wysyła drugiego zapytania.
- **Zatrzymanie.** Wyłączenie integracji anuluje okresowe odświeżanie, a ponowne przeładowanie nie powiela zadań.

### English

#### 🔧 Fixed

- **Startup.** The sensor reuses the timetable fetched at startup instead of sending a second request.
- **Shutdown.** Unloading cancels scheduled refreshes so reloading does not create duplicate tasks.

## [1.1.4b6] - 2026-05-19

### Polski

#### 🔄 Zmieniono

- **Instalacja.** Instrukcja opisuje instalację z domyślnego katalogu HACS bez ręcznego dodawania repozytorium.

#### 🔧 Naprawiono

- **Przeładowanie.** Integrację można wyłączyć również wtedy, gdy dane przystanku zapisano w starszym formacie.

#### 🔒 Bezpieczeństwo

- **Rozmiar odpowiedzi.** Integracja odrzuca odpowiedzi większe niż 2 MB, również gdy miasto wysyła dane w częściach.

### English

#### 🔄 Changed

- **Installation.** The instructions cover installation from the default HACS catalog without adding a custom repository.

#### 🔧 Fixed

- **Reloading.** The integration can unload stops whose data still uses the older format.

#### 🔒 Security

- **Response size.** The integration rejects responses larger than 2 MB even when the city sends data in chunks.

## [1.1.4b5] - 2026-05-19

### Polski

#### 🔧 Naprawiono

- **Opcje linii.** Zmiana liczby odjazdów przeładowuje integrację i od razu uwzględnia nowe ustawienie.

### English

#### 🔧 Fixed

- **Line options.** Changing the number of departures reloads the integration and applies the new setting immediately.

## [1.1.4b4] - 2026-05-19

### Polski

#### 🔄 Zmieniono

- **Odświeżanie.** Czujnik planuje aktualizację na godzinę odjazdu i zapisuje stan tylko po zmianie, co odciąża pulpit.

### English

#### 🔄 Changed

- **Refresh.** The sensor schedules an update for departure time and writes only changed states to reduce dashboard load.

## [1.1.4b3] - 2026-05-19

### Polski

#### 🔄 Zmieniono

- **Identyfikatory encji.** Nowe czujniki używają numeru przystanku zamiast jego nazwy, np. `sensor.line_28_from_5161_03`.

### English

#### 🔄 Changed

- **Entity IDs.** New sensors use the stop number instead of the stop name, for example `sensor.line_28_from_5161_03`.

## [1.1.4b2] - 2026-05-19

### Polski

#### 🔧 Naprawiono

- **Konfiguracja.** Podczas sprawdzania ustawień integracja prawidłowo stosuje limit czasu oczekiwania na odpowiedź miasta.

### English

#### 🔧 Fixed

- **Setup.** The integration applies the request timeout correctly when checking settings against the city API.

## [1.1.4b1] - 2026-05-19

### Polski

#### 🔧 Naprawiono

- **Utrata połączenia.** Po chwilowej awarii sieci integracja ponawia zapytanie, a czujnik zachowuje ostatnie dane.

### English

#### 🔧 Fixed

- **Connection loss.** After a temporary network failure the integration retries the request and the sensor retains its last data.

## [1.1.3] - 2025-10-16

### Polski

#### 🔧 Naprawiono

- **Rozkłady.** Po zmianie w miejskim API integracja znów pobiera odjazdy z właściwego źródła.

### English

#### 🔧 Fixed

- **Timetables.** The integration retrieves departures from the correct resource again after a change to the city API.

## [1.1.3b1] - 2025-10-16

### Polski

#### 🔧 Naprawiono

- **Dane miasta.** Wersja testowa pobiera rozkłady z nowego adresu zasobu po zmianie w miejskim API.

### English

#### 🔧 Fixed

- **City data.** The beta retrieves timetables from the new resource after the city changed its API.

## [1.1.2] - 2025-08-26

### Polski

#### 🔄 Zmieniono

- **Dziennik.** Zwykłe zmiany są widoczne dopiero po włączeniu rejestrowania debugowania.
- **Dane przystanku.** Integracja pobiera informacje o przystanku tylko wtedy, gdy są potrzebne.

#### 🔧 Naprawiono

- **Rozkład.** Błąd pobierania danych przystanku nie zakłóca już godzinnego odświeżania rozkładu.
- **Wyłączenie integracji.** Po zatrzymaniu integracji nie pozostają zaplanowane odświeżenia.

### English

#### 🔄 Changed

- **Logs.** Routine changes appear only when debug logging is enabled.
- **Stop details.** The integration requests stop information only when needed.

#### 🔧 Fixed

- **Timetable.** Failure to fetch stop information no longer disrupts hourly timetable updates.
- **Shutdown.** Stopping the integration also cancels pending refreshes.

## [1.1.2b1] - 2025-08-10

### Polski

#### 🔄 Zmieniono

- **Nazwy przystanków.** Integracja zapamiętuje nazwę przystanku i ponawia próbę pobrania po chwilowym błędzie.
- **Diagnostyka.** Komunikaty rozróżniają błędy połączenia i problemy z odpowiedzią miasta.

#### 🔧 Naprawiono

- **Przerwy w dostępie.** Po nieudanej aktualizacji czujnik zachowuje ostatni pobrany rozkład.
- **Nocne odświeżanie.** Przekroczenie czasu oczekiwania nie blokuje już integracji ani nie przerywa aktualizacji o 02:30.
- **Dane przystanku.** Niepoprawny format nazwy przystanku nie zatrzymuje integracji.

### English

#### 🔄 Changed

- **Stop names.** The integration caches the stop name and retries after a temporary failure.
- **Diagnostics.** Log messages distinguish connection problems from errors in the city response.

#### 🔧 Fixed

- **Service interruptions.** The sensor keeps the last timetable when a refresh fails.
- **Nightly refresh.** Network timeouts no longer stall the integration or interrupt the 02:30 refresh.
- **Stop details.** An unexpected stop name format no longer stops the integration.

## [1.1.1] - 2025-06-19

### Polski

#### 🔄 Zmieniono

- **Dziennik.** Komunikaty ułatwiają rozpoznanie problemów z rozkładem.

#### 🔧 Naprawiono

- **Ostatni kurs nocny.** Po ostatnim odjeździe czujnik przechodzi w stan `unknown` i przestaje pokazywać poprzedni kierunek i godzinę.
- **Północ.** Pierwsze pobranie danych po północy nie rozpoczyna już przedwcześnie nowego dnia rozkładowego.
- **Dane przystanku.** Brak odjazdów nie powoduje już błędów przy odczycie danych przystanku i strefy czasowej.

### English

#### 🔄 Changed

- **Logs.** More consistent messages make timetable problems easier to diagnose.

#### 🔧 Fixed

- **Last night departure.** After the last departure the sensor switches to `unknown` and clears the previous destination and time.
- **Midnight.** The first refresh after midnight no longer starts a new service day too early.
- **Stop details.** Missing departures no longer cause errors when reading stop details and the time zone.

## [1.1.0] - 2025-05-16

### Polski

#### ⚠️ Przy aktualizacji

- **Automatyzacje.** Jeżeli automatyzacja odczytuje liczbę minut ze stanu czujnika, dostosuj ją do nowego formatu daty i godziny.

#### ➕ Dodano

- **Kolejne odjazdy.** Dla każdego kursu można odczytać dzień, godzinę, kierunek, trasę i numer brygady.
- **Dane przystanku.** Atrybuty zawierają nazwę i położenie przystanku, typ linii, strefę czasową oraz odnośnik do rozkładu.
- **Ostatnia aktualizacja.** Osobny czujnik pokazuje czas ostatniego udanego pobrania danych dla przystanku.

#### 🔄 Zmieniono

- **Stan czujnika.** Stanem jest dokładna data i godzina odjazdu, którą można wykorzystać w automatyzacjach.
- **Urządzenia.** Czujniki przystanków jednej linii są razem na urządzeniu, którego nazwa wynika z numeru linii.
- **Brak kursów.** Czujnik pozostaje widoczny i informuje o braku rozkładu.

#### 🔧 Naprawiono

- **Czas warszawski.** Godziny po północy i zmiany czasu są rozliczane według strefy Warszawy i dnia rozkładowego rozpoczynającego się o 05:00.
- **Odświeżanie.** Wspólne pobieranie danych ogranicza liczbę zapytań i usuwa powtórne zapisy stanu.

### English

#### ⚠️ Adopter action

- **Automations.** If an automation reads minutes from the sensor state, update it to use the new departure timestamp.

#### ➕ Added

- **Upcoming departures.** Each departure includes its day, time, destination, route and duty number.
- **Stop details.** Attributes include the stop name and location, line type, time zone and a timetable link.
- **Last update.** A separate sensor shows when stop data was last fetched successfully.

#### 🔄 Changed

- **Sensor state.** The state now holds the exact departure date and time for use in automations.
- **Devices.** Stop sensors for the same line are grouped under a device named after the line.
- **No service.** The sensor stays visible and indicates when no timetable is available.

#### 🔧 Fixed

- **Warsaw time.** Overnight departures and clock changes follow Warsaw local time and the service day starting at 05:00.
- **Refresh.** Coordinated updates reduce API requests and prevent duplicate state writes.

## [1.0.3] - 2025-04-24

### Polski

#### 🔄 Zmieniono

- **Linie nocne.** Instrukcja i opis w HACS dokładniej wyjaśniają, jak odczytywać rozkład po północy.

### English

#### 🔄 Changed

- **Night routes.** The instructions and HACS description explain how to read the timetable after midnight.

## [1.0.2] - 2025-04-21

### Polski

#### ➕ Dodano

- **Nocne odjazdy.** Czujnik rozpoznaje godziny takie jak `25:00` i pokazuje kursy po północy do końca dnia rozkładowego.

#### 🔧 Naprawiono

- **Nieprawidłowe dane.** Błędna odpowiedź miejskiego API nie zatrzymuje czujnika.

### English

#### ➕ Added

- **Night departures.** The sensor understands times such as `25:00` and shows departures after midnight until the end of the service day.

#### 🔧 Fixed

- **Invalid data.** An invalid response from the city API no longer stops the sensor.

## [1.0.1] - 2025-04-20

### Polski

#### 🔧 Naprawiono

- **Brak rozkładu.** Gdy miasto nie zwraca rozkładu, czujnik pokazuje `60+` z wyjaśnieniem i pozostaje dostępny.
- **Błędne odpowiedzi.** Nieoczekiwany format danych nie przerywa pracy integracji, a znane błędy API powodują mniej ostrzeżeń.

### English

#### 🔧 Fixed

- **Missing timetable.** When the city returns no timetable, the sensor stays available and shows `60+` with an explanation.
- **Unexpected responses.** Malformed data no longer stops the integration, and known API errors produce fewer warnings.

## [1.0.0] - 2025-04-19

### Polski

#### ➕ Dodano

- **Rozkład na przystanku.** Czujnik pokazuje czas do najbliższego odjazdu, godzinę i kierunek na podstawie danych miasta Warszawy.
- **Linie.** Można śledzić autobusy dzienne i nocne, tramwaje, SKM oraz linie ekspresowe i zastępcze.
- **Konfiguracja.** W Home Assistant można podać klucz API, numer przystanku, słupek i linię oraz wybrać od jednego do trzech odjazdów.
- **Kilka przystanków.** Każda para linii i słupka ma osobny czujnik z ikoną rodzaju transportu.
- **Sprawdzanie danych.** Formularz zgłasza nieprawidłowy klucz, błędny słupek lub linię, która się tam nie zatrzymuje.
- **Odświeżanie.** Stan aktualizuje się co minutę, a przy braku kursów czujnik pokazuje `60+` i wskazówkę, gdzie sprawdzić rozkład.

### English

#### ➕ Added

- **Stop timetable.** The sensor shows the wait, departure time and destination using City of Warsaw data.
- **Lines.** Day and night buses, trams, SKM trains, express services and replacement lines are supported.
- **Setup.** Enter the API key, stop ID, boarding point and line in Home Assistant and choose one to three departures.
- **Multiple stops.** Each line and boarding point has its own sensor with a transport icon.
- **Input checks.** Setup flags an invalid key, an unknown boarding point or a line that does not stop there.
- **Refresh.** The sensor updates every minute and shows `60+` with guidance on checking the timetable when no service is available.
