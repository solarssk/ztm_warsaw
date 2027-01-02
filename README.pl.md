<h1 align="center">ZTM Warszawa w Home Assistant</h1>

<p align="center">
  🇬🇧 <a href="README.md">English</a> · 🇵🇱 <strong>Polski</strong> · 🇺🇦 <a href="README.uk.md">Українська</a> · 🇷🇺 <a href="README.ru.md">Русский</a> · 🇩🇪 <a href="README.de.md">Deutsch</a> · 🇪🇸 <a href="README.es.md">Español</a> · 🇫🇷 <a href="README.fr.md">Français</a> · 🇮🇹 <a href="README.it.md">Italiano</a>
</p>

<p align="center"><strong>Zdążysz jeszcze na autobus? Sprawdź odjazdy, opóźnienia i pozycje pojazdów w Warszawie prosto z pulpitu Home Assistant.</strong></p>

![Tablica odjazdów i dwa rozmiary kafelków na przykładowych danych](docs/images/board-pl.png)

<p align="center"><a href="#-pierwsze-kroki"><strong>Pierwsze kroki</strong></a> &nbsp;·&nbsp; <a href="#-funkcje"><strong>Funkcje</strong></a> &nbsp;·&nbsp; <a href="#-widok-na-pulpicie"><strong>Widok na pulpicie</strong></a> &nbsp;·&nbsp; <a href="#-aktualizacja-z-wersji-12"><strong>Aktualizacja z wersji 1.2</strong></a> &nbsp;·&nbsp; <a href="#-poradniki-po-angielsku"><strong>Poradniki po angielsku</strong></a></p>

<p align="center">
  <a href="https://github.com/solarssk/ztm_warsaw/releases"><img src="https://img.shields.io/github/v/release/solarssk/ztm_warsaw?include_prereleases&label=release&color=066fd1" alt="release"></a>
  &nbsp;
  <a href="https://hacs.xyz/"><img src="https://img.shields.io/badge/HACS-Default-41BDF5" alt="HACS Default"></a>
  &nbsp;
  <img src="https://img.shields.io/badge/Home%20Assistant-2026.1%2B-41BDF5?logo=homeassistant&logoColor=white" alt="Home Assistant 2026.1+">
  &nbsp;
  <a href="LICENSE"><img src="https://img.shields.io/github/license/solarssk/ztm_warsaw" alt="License: MIT"></a>
</p>

> Ten opis dotyczy wersji 2.x. Nadal korzystasz z 1.x? [Otwórz instrukcję dla wersji 1.2](https://github.com/solarssk/ztm_warsaw/blob/v1.2.1/README.pl.md)

## 🚀 Pierwsze kroki

1. Zainstaluj **Warsaw Public Transport** z Marketplace lub HACS i uruchom ponownie Home Assistant.
2. Przejdź do **Ustawienia → Urządzenia i usługi → Dodaj integrację** i wybierz **Warszawski Transport Publiczny**.
3. Wyszukaj przystanek lub stację, wybierz miejsce odjazdu i linię, a potem dodaj kartę **ZTM Warsaw** do pulpitu. Nie potrzebujesz klucza API ani pliku YAML.

## ✨ Funkcje

| Funkcja | Co możesz zrobić |
| --- | --- |
| 🚋 **Komunikacja miejska** | Zestaw odjazdy autobusów, tramwajów i metra z kilku przystanków na jednej tablicy. |
| 🚆 **Kolej** | Wybierz stację SKM, Kolei Mazowieckich (linie R i RE) lub WKD. Dostępność prognoz zależy od kursu. |
| 🚶 **Czas dojścia** | Ustaw czas dojścia osobno dla każdego przystanku, żeby pominąć kursy, na które już nie zdążysz. |
| 🔔 **Automatyzacje** | Użyj kalendarza odjazdów, żeby dostać przypomnienie osiem minut przed planowanym odjazdem. |

**Zasięg:** autobusy, tramwaje i metro WTP oraz SKM, Koleje Mazowieckie i WKD. [Transitous](https://transitous.org/) dostarcza rozkłady i dostępne prognozy. Po włączeniu GPS integracja pobiera pozycje i przydziały pojazdów ze [Zbiorkomu](https://zbiorkom.live/). Braki może uzupełnić aktualnymi pozycjami z [mkuran.pl](https://mkuran.pl/gtfs/). Gdy zawiodą oba źródła GPS, integracja sprawdzi, czy [miejski portal danych](https://dane.um.warszawa.pl/) informuje o pracach serwisowych. [Sprawdź obsługiwane sieci, ograniczenia wyszukiwania i dostępność danych](docs/wiki/03-Data-Coverage.md) (po angielsku).

Przy włączonych prognozach widoczna karta wysyła do Zbiorkomu współrzędne okolicy przystanku i identyfikator słupka, gdy w Transitous brakuje prognozy dla autobusu lub tramwaju. Robi to również wtedy, gdy na tablicy jest nieodwołany kurs warszawskiej linii nocnej, nawet jeśli Transitous podaje już prognozę. W obu przypadkach GPS może być wyłączony. Przy włączonym GPS integracja przed odjazdem autobusu nocnego i krótko po nim wysyła do Zbiorkomu współrzędne okolicy przystanku i identyfikator słupka, nawet gdy panel jest zamknięty.

## 📱 Widok na pulpicie

**Mały kafelek** zajmuje jeden wiersz, a **duży** dwa. Na **tablicy** porównasz do 20 odjazdów. W edytorze możesz wybrać kierunek, ustawić stałą wysokość i włączyć kursy na jutro.

Na tablicy, na obu kafelkach i w szczegółach kursu pierwszeństwo mają prognozy z Transitous. Gdy brakuje prognozy dla autobusu lub tramwaju, karta uwzględnia potwierdzone opóźnienie lub odwołanie kursu ze Zbiorkomu. Link do źródła jest widoczny tylko w szczegółach kursu.

## 🕘 Szczegóły odjazdu

![Autobus 101 z oznaczeniem dostępności i mapą, opóźniony pociąg S1 i nocna tablica odjazdów](docs/images/trips-pl.jpg)

*Dane przykładowe* · © [OpenStreetMap](https://www.openstreetmap.org/copyright) · [VersaTiles](https://versatiles.org/)

Symbol wózka przy nazwie przystanku oznacza, że według rozkładu ten konkretny kurs **101** jest dostępny dla osób na wózkach. Kurs bez symbolu też może być dostępny. Przy włączonych prognozach oznaczenie można ukryć w sekcji **Szczegóły odjazdu**.

Dotknij **S1**, żeby zobaczyć, jak pięć minut opóźnienia przesuwa odjazd z **08:21 na 08:26**. W szczegółach możesz pokazać do pięciu kolejnych kursów. Na nocnej tablicy od razu widać ostatni odjazd dzisiaj i pierwsze kursy jutro.

## 📍 Pozycja pojazdu

**Zielona kropka** oznacza, że według prognozy pojazd odjedzie punktualnie. **Pinezka** pojawia się, gdy do kursu pasuje świeża pozycja GPS. Mapę pojazdów i czujniki odległości włączysz osobno w ustawieniach linii. Dla KM i WKD dostępne są prognozy dla części kursów, bez pozycji na mapie.

## 🔄 Aktualizacja z wersji 1.2

Przed aktualizacją zrób kopię zapasową Home Assistant. Zachowasz przystanki, czasy dojścia i identyfikatory encji. Integracja usuwa klucz miejskiego API z przeniesionych wpisów. Klucz może pozostać w starszych kopiach zapasowych i w pominiętych wpisach, np. wyłączonych lub takich, których nie udało się przypisać do linii. Jeśli pojawi się prośba o potwierdzenie, wybierz ponownie to samo miejsce odjazdu. Powrót do 1.x wymaga przywrócenia kopii.

## 🩺 Rozwiązywanie problemów

Wciąż widzisz starą kartę? Usuń jej osobno zainstalowaną wersję z zasobów pulpitu i odśwież stronę. Jeśli brakuje prognozy, tablica pokazuje godzinę z rozkładu.

## 📚 Poradniki po angielsku

- [Instalacja i aktualizacja](docs/wiki/01-Installation.md)
- [Dodawanie przystanku lub stacji](docs/wiki/02-Configuration.md)
- [Usuwanie przystanku, linii lub integracji](docs/wiki/02-Configuration.md#removal)
- [Działanie czujników](docs/wiki/04-Concepts.md)
- [Karty i powiadomienia](docs/wiki/05-Examples.md)
- [Diagnostyka GPS i brakujących danych](docs/wiki/06-Troubleshooting.md)
- [2.x](docs/wiki/Home.md) · [Wiki](https://github.com/solarssk/ztm_warsaw/wiki) · [CHANGELOG](CHANGELOG.md)

## 🧑‍💻 Współpraca i bezpieczeństwo

Chcesz zgłosić błąd, zaproponować funkcję lub przesłać poprawkę? Zasady współpracy znajdziesz w [CONTRIBUTING.md](CONTRIBUTING.md). Luki w zabezpieczeniach zgłaszaj zgodnie z instrukcją w [SECURITY.md](SECURITY.md).

<p align="center">
  <a href="https://github.com/solarssk/ztm_warsaw/actions/workflows/ci.yml"><img src="https://github.com/solarssk/ztm_warsaw/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  &nbsp;
  <a href="https://codecov.io/gh/solarssk/ztm_warsaw"><img src="https://codecov.io/gh/solarssk/ztm_warsaw/graph/badge.svg" alt="Codecov"></a>
  &nbsp;
  <a href="https://sonarcloud.io/summary/new_code?id=solarssk_ztm_warsaw"><img src="https://sonarcloud.io/api/project_badges/measure?project=solarssk_ztm_warsaw&metric=alert_status" alt="Quality Gate Status"></a>
  &nbsp;
  <a href="https://securityscorecards.dev/viewer/?uri=github.com/solarssk/ztm_warsaw"><img src="https://api.securityscorecards.dev/projects/github.com/solarssk/ztm_warsaw/badge" alt="OpenSSF Scorecard"></a>
</p>

## 🙌 Dane i podziękowania

**Źródła danych** · [Transitous](https://transitous.org/sources/) · © [OpenStreetMap](https://www.openstreetmap.org/copyright) · [mkuran.pl](https://mkuran.pl/gtfs/) · [Zbiorkom](https://zbiorkom.live/) · [Miasto Stołeczne Warszawa](https://api.um.warszawa.pl/)

Dominiku, dzięki za [Zbiorkom](https://zbiorkom.live/) i za to, że dzielisz się danymi! Jeszcze przed wyjściem z domu pasażerowie mogą sprawdzić w Home Assistant, gdzie jest ich autobus i czy przyjedzie na czas.

<details>
<summary>Historia projektu i podziękowania za wersję 1.x</summary>

Dane: Miasto Stołeczne Warszawa i Zarząd Transportu Miejskiego (ZTM), z portalu otwartych danych ([dane.um.warszawa.pl](https://dane.um.warszawa.pl)), na licencji [Creative Commons Uznanie autorstwa](https://creativecommons.org/licenses/by/4.0/deed.pl).

Sam opracowałem koncepcję integracji, jej funkcje, strukturę i sposób korzystania z publicznego API Warszawy. Nie jestem zawodowym programistą Pythona, ale znajomość jego podstaw pozwoliła mi zaplanować działanie projektu.

Podczas pisania kodu korzystałem z pomocy ChatGPT, przede wszystkim przy składni, diagnozowaniu błędów i szczegółach implementacji. Decyzje dotyczące projektu i jego działania podejmowałem sam.

Dziękuję [@peetereczek](https://github.com/peetereczek/ztm), którego wcześniejszy projekt był dla mnie inspiracją. Ta integracja powstała od podstaw jako niezależny projekt.

Zapraszam do rozwijania projektu — zgłaszania pomysłów, błędów i propozycji poprawek.

</details>

### 📈 Historia instalacji

[![Zgłoszone instalacje](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fanalytics.home-assistant.io%2Fcustom_integrations.json&query=%24.ztm_warsaw.total&label=Zg%C5%82oszone%20instalacje&color=066fd1&logo=homeassistant&logoColor=white&cacheSeconds=21600)](https://analytics.home-assistant.io/custom_integrations.json)

![Liczba instalacji ZTM Warszawa raportowanych każdego dnia przez Home Assistant](https://raw.githubusercontent.com/solarssk/ztm_warsaw/refs/heads/docs/installation-stats/installations.svg)

[Home Assistant Analytics](https://www.home-assistant.io/integrations/analytics/) uwzględnia tylko instalacje, które udostępniają statystyki użycia integracji. Z jednej instalacji może korzystać kilka osób. Wykres aktualizuje się codziennie.

[Dane dzienne](https://github.com/solarssk/ztm_warsaw/blob/docs/installation-stats/history.json)

## 📄 Licencja

Kod i dokumentacja projektu są dostępne na [licencji MIT](LICENSE). Dane i dostęp do API mają [osobne warunki korzystania](NOTICE.md). Jeśli tworzysz własną kartę lub mapę, umieść widoczny link [Dane: zbiorkom.live](https://zbiorkom.live/) obok danych ze Zbiorkomu.
