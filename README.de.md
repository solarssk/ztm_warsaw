<h1 align="center">ZTM Warschau für Home Assistant</h1>

<p align="center">
  🇬🇧 <a href="README.md">English</a> · 🇵🇱 <a href="README.pl.md">Polski</a> · 🇺🇦 <a href="README.uk.md">Українська</a> · 🇷🇺 <a href="README.ru.md">Русский</a> · 🇩🇪 <strong>Deutsch</strong> · 🇪🇸 <a href="README.es.md">Español</a> · 🇫🇷 <a href="README.fr.md">Français</a> · 🇮🇹 <a href="README.it.md">Italiano</a>
</p>

<p align="center"><strong>Reicht die Zeit noch bis zur Haltestelle? Sieh Abfahrten, Verspätungen und Fahrzeugpositionen in Warschau direkt auf deinem Home Assistant-Dashboard.</strong></p>

![Abfahrtstafel und zwei Kachelgrößen mit Beispieldaten](docs/images/board-de.png)

<p align="center"><a href="#-erste-schritte"><strong>Erste Schritte</strong></a> &nbsp;·&nbsp; <a href="#-funktionen"><strong>Funktionen</strong></a> &nbsp;·&nbsp; <a href="#-auf-dem-dashboard"><strong>Auf dem Dashboard</strong></a> &nbsp;·&nbsp; <a href="#-update-von-version-12"><strong>Update von Version 1.2</strong></a> &nbsp;·&nbsp; <a href="#-anleitungen-auf-englisch"><strong>Anleitungen auf Englisch</strong></a></p>

<p align="center">
  <a href="https://github.com/solarssk/ztm_warsaw/releases"><img src="https://img.shields.io/github/v/release/solarssk/ztm_warsaw?include_prereleases&label=release&color=066fd1" alt="release"></a>
  &nbsp;
  <a href="https://hacs.xyz/"><img src="https://img.shields.io/badge/HACS-Default-41BDF5" alt="HACS Default"></a>
  &nbsp;
  <img src="https://img.shields.io/badge/Home%20Assistant-2026.1%2B-41BDF5?logo=homeassistant&logoColor=white" alt="Home Assistant 2026.1+">
  &nbsp;
  <a href="LICENSE"><img src="https://img.shields.io/github/license/solarssk/ztm_warsaw" alt="License: MIT"></a>
</p>

> Diese Anleitung gilt für 2.x. Du nutzt noch 1.x? [Zur Anleitung für 1.2](https://github.com/solarssk/ztm_warsaw/blob/v1.2.1/README.de.md)

## 🚀 Erste Schritte

1. Installiere **Warsaw Public Transport** über Marketplace oder HACS und starte Home Assistant neu.
2. Öffne **Einstellungen → Geräte & Dienste → Integration hinzufügen** und wähle **Öffentlicher Nahverkehr Warschau**.
3. Suche eine Haltestelle oder einen Bahnhof, wähle die Einstiegsstelle und die Linie aus und füge deinem Dashboard die Karte **ZTM Warsaw** hinzu. Du brauchst weder einen API-Schlüssel noch YAML.

## ✨ Funktionen

| Funktion | Was du damit machen kannst |
| --- | --- |
| 🚋 **Nahverkehr** | Zeige Busse, Straßenbahnen und U-Bahnen mehrerer Haltestellen auf einer Tafel an. |
| 🚆 **Bahn** | Wähle einen Bahnhof für SKM, Koleje Mazowieckie (R und RE) oder WKD. Prognosen sind je nach Fahrt verfügbar. |
| 🚶 **Fußweg** | Gib für jede Haltestelle die Gehzeit an, um Abfahrten auszublenden, die du nicht mehr erreichst. |
| 🔔 **Automatisierungen** | Lass dich über den Fahrplankalender acht Minuten vor der planmäßigen Abfahrt erinnern. |

**Abdeckung:** Busse, Straßenbahnen und U-Bahn des WTP sowie SKM, Koleje Mazowieckie und WKD. [Transitous](https://transitous.org/) liefert Fahrpläne und verfügbare Prognosen. Bei aktiviertem GPS liefert [Zbiorkom](https://zbiorkom.live/) Fahrzeugpositionen und Fahrtzuordnungen. Bei Lücken ruft die Integration aktuelle Positionen von [mkuran.pl](https://mkuran.pl/gtfs/) ab. Fallen beide GPS-Quellen aus, prüft die Integration, ob das [Datenportal der Stadt Warschau](https://dane.um.warszawa.pl/) Wartungsarbeiten meldet. [Netze, Einschränkungen der Suche und Datenverfügbarkeit](docs/wiki/03-Data-Coverage.md) (auf Englisch).

Bei aktivierten Prognosen sendet die sichtbare Karte den Bereich um die Haltestelle und die Haltestellenkennung an Zbiorkom, wenn bei Transitous eine Bus- oder Straßenbahnprognose fehlt. Das gilt auch, wenn die Abfahrtstafel eine nicht abgesagte Fahrt eines Warschauer Nachtbusses enthält, selbst wenn Transitous bereits eine Prognose liefert. Beide Abfragen sind auch ohne GPS möglich. Ist GPS aktiviert, fragt die Integration rund um die Abfahrtszeit von Nachtbussen bei Zbiorkom nach. Dabei übermittelt sie die Umgebung und die Kennung der Haltestelle auch bei geschlossenem Dashboard.

## 📱 Auf dem Dashboard

Die **kleine Kachel** belegt eine Zeile, die **große** zwei. Auf der **Abfahrtstafel** kannst du bis zu 20 Abfahrten vergleichen, nach Ziel filtern, die Höhe fest einstellen und Fahrten für morgen einblenden.

Auf der Tafel, auf beiden Kacheln und in den Fahrtdetails haben Prognosen von Transitous Vorrang. Fehlt eine Prognose für Bus oder Straßenbahn, berücksichtigt die Karte eine von Zbiorkom gemeldete Verspätung oder einen Ausfall für diese Fahrt. Der Link zur Quelle steht nur in den Fahrtdetails.

## 🕘 Abfahrtsdetails

![Bus 101 mit Rollstuhlsymbol und Karte, verspätete S1 und Nachtabfahrten](docs/images/trips-de.jpg)

*Beispieldaten* · © [OpenStreetMap](https://www.openstreetmap.org/copyright) · [VersaTiles](https://versatiles.org/)

Das Rollstuhlsymbol neben der Haltestelle links zeigt, dass diese Fahrt der Linie **101** im Fahrplan als rollstuhlgerecht gekennzeichnet ist. Auch Fahrten ohne Symbol können rollstuhlgerecht sein. Bei aktivierten Echtzeitprognosen kannst du das Symbol im Karteneditor ausblenden.

Tippe auf **S1**. Fünf Minuten Verspätung verschieben die Abfahrt von **08:21 auf 08:26 Uhr**. Du kannst bis zu fünf weitere Fahrten anzeigen. Nachts erkennst du die letzte Abfahrt heute und die ersten Fahrten morgen.

## 📍 Fahrzeugpositionen

Ein **grüner Punkt** bedeutet, dass eine pünktliche Abfahrt erwartet wird. Eine **Stecknadel** zeigt, dass eine aktuelle GPS-Position zur Fahrt passt. Aktiviere Fahrzeugmarkierungen und Entfernungssensoren getrennt in den Linieneinstellungen. Für KM und WKD gibt es teilweise Prognosen, aber keine Fahrzeugpositionen auf der Karte.

## 🔄 Update von Version 1.2

Erstelle vor dem Update ein Backup von Home Assistant. Haltestellen, Gehzeiten und Entitäts-IDs bleiben erhalten. Beim Update wird der städtische API-Schlüssel aus den übernommenen Einträgen entfernt. In älteren Backups und übersprungenen Einträgen kann er erhalten bleiben, etwa wenn ein Eintrag deaktiviert war oder keiner Linie zugeordnet werden konnte. Wähle bei Bedarf dieselbe Einstiegsstelle erneut aus. Für die Rückkehr zu 1.x brauchst du das Backup.

## 🩺 Fehlerbehebung

Du siehst noch die alte Karte? Entferne die separat installierte Version aus den Dashboard-Ressourcen und lade die Seite neu. Orientiere dich bei fehlender Prognose am Fahrplan.

## 📚 Anleitungen auf Englisch

- [Installation und Updates](docs/wiki/01-Installation.md)
- [Haltestelle oder Bahnhof hinzufügen](docs/wiki/02-Configuration.md)
- [Haltestelle, Linie oder Integration entfernen](docs/wiki/02-Configuration.md#removal)
- [Sensoren verstehen](docs/wiki/04-Concepts.md)
- [Karten und Benachrichtigungen](docs/wiki/05-Examples.md)
- [GPS und fehlende Daten prüfen](docs/wiki/06-Troubleshooting.md)
- [2.x](docs/wiki/Home.md) · [Wiki](https://github.com/solarssk/ztm_warsaw/wiki) · [CHANGELOG](CHANGELOG.md)

## 🧑‍💻 Mitwirken und Sicherheit

Ideen, Fehlermeldungen und Pull Requests sind willkommen. Hinweise zur Mitarbeit findest du in [CONTRIBUTING.md](CONTRIBUTING.md). Sicherheitslücken meldest du nach der Anleitung in [SECURITY.md](SECURITY.md).

<p align="center">
  <a href="https://github.com/solarssk/ztm_warsaw/actions/workflows/ci.yml"><img src="https://github.com/solarssk/ztm_warsaw/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  &nbsp;
  <a href="https://codecov.io/gh/solarssk/ztm_warsaw"><img src="https://codecov.io/gh/solarssk/ztm_warsaw/graph/badge.svg" alt="Codecov"></a>
  &nbsp;
  <a href="https://sonarcloud.io/summary/new_code?id=solarssk_ztm_warsaw"><img src="https://sonarcloud.io/api/project_badges/measure?project=solarssk_ztm_warsaw&metric=alert_status" alt="Quality Gate Status"></a>
  &nbsp;
  <a href="https://securityscorecards.dev/viewer/?uri=github.com/solarssk/ztm_warsaw"><img src="https://api.securityscorecards.dev/projects/github.com/solarssk/ztm_warsaw/badge" alt="OpenSSF Scorecard"></a>
</p>

## 🙌 Daten und Danksagung

**Datenquellen** · [Transitous](https://transitous.org/sources/) · © [OpenStreetMap](https://www.openstreetmap.org/copyright) · [mkuran.pl](https://mkuran.pl/gtfs/) · [Zbiorkom](https://zbiorkom.live/) · [Miasto Stołeczne Warszawa](https://api.um.warszawa.pl/)

Danke, Dominik, für [Zbiorkom](https://zbiorkom.live/) und dafür, dass du die Daten teilst! So können Fahrgäste schon vor dem Losgehen in Home Assistant nachsehen, wo ihr Bus gerade ist und ob er voraussichtlich pünktlich ankommt.

<details>
<summary>Projektgeschichte und Dank für Version 1.x</summary>

Daten: Die Stadt Warschau (**Miasto Stołeczne Warszawa**) und die Warschauer Verkehrsbehörde (**Zarząd Transportu Miejskiego**, ZTM) über das Open-Data-Portal der Stadt ([dane.um.warszawa.pl](https://dane.um.warszawa.pl)), unter der Lizenz [Creative Commons Attribution](https://creativecommons.org/licenses/by/4.0/deed.de).

Konzept, Funktionen, Struktur und die Anbindung an die öffentliche API der Stadt Warschau habe ich selbst entworfen. Ich bin kein professioneller Python-Entwickler, konnte aber mit meinen Grundkenntnissen die Funktionsweise des Projekts planen.

ChatGPT hat mich bei Syntax, Fehlersuche und Implementierungsdetails unterstützt. Die Entscheidungen zu Aufbau und Funktionsweise des Projekts habe ich selbst getroffen.

Vielen Dank an [@peetereczek](https://github.com/peetereczek/ztm), dessen früheres Projekt mich inspiriert hat. Diese Integration wurde als eigenständiges Projekt von Grund auf neu entwickelt.

Du kannst das Projekt mit Ideen, Fehlermeldungen und Verbesserungsvorschlägen unterstützen.

</details>

### 📈 Installationen im Zeitverlauf

[![Gemeldete Installationen](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fanalytics.home-assistant.io%2Fcustom_integrations.json&query=%24.ztm_warsaw.total&label=Gemeldete%20Installationen&color=066fd1&logo=homeassistant&logoColor=white&cacheSeconds=21600)](https://analytics.home-assistant.io/custom_integrations.json)

![Täglich gemeldete Installationen von ZTM Warsaw in Home Assistant](https://raw.githubusercontent.com/solarssk/ztm_warsaw/refs/heads/docs/installation-stats/installations.svg)

[Home Assistant Analytics](https://www.home-assistant.io/integrations/analytics/) zählt nur Installationen, die Nutzungsdaten zu Integrationen teilen. Mehrere Personen können dieselbe Installation nutzen. Das Diagramm wird täglich aktualisiert.

[Tageswerte](https://github.com/solarssk/ztm_warsaw/blob/docs/installation-stats/history.json)

## 📄 Lizenz

Für Code und Dokumentation gilt die [MIT-Lizenz](LICENSE). Für Daten und API-Zugriff gelten [eigene Bedingungen](NOTICE.md). Wenn du eine eigene Karte oder Kartenansicht erstellst, platziere den Link [Data: zbiorkom.live](https://zbiorkom.live/) gut sichtbar neben den Daten von Zbiorkom.
