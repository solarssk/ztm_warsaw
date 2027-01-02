<h1 align="center">ZTM Varsavia per Home Assistant</h1>

<p align="center">
  🇬🇧 <a href="README.md">English</a> · 🇵🇱 <a href="README.pl.md">Polski</a> · 🇺🇦 <a href="README.uk.md">Українська</a> · 🇷🇺 <a href="README.ru.md">Русский</a> · 🇩🇪 <a href="README.de.md">Deutsch</a> · 🇪🇸 <a href="README.es.md">Español</a> · 🇫🇷 <a href="README.fr.md">Français</a> · 🇮🇹 <strong>Italiano</strong>
</p>

<p align="center"><strong>Fai in tempo a raggiungere la fermata? Controlla partenze, ritardi e posizione dei mezzi di Varsavia dalla plancia di Home Assistant.</strong></p>

![Tabellone delle partenze e due formati di riquadro con dati di esempio](docs/images/board-it.png)

<p align="center"><a href="#-primi-passi"><strong>Primi passi</strong></a> &nbsp;·&nbsp; <a href="#-funzionalità"><strong>Funzionalità</strong></a> &nbsp;·&nbsp; <a href="#-sulla-plancia"><strong>Sulla plancia</strong></a> &nbsp;·&nbsp; <a href="#-aggiornamento-dalla-versione-12"><strong>Aggiornamento dalla versione 1.2</strong></a> &nbsp;·&nbsp; <a href="#-guide-in-inglese"><strong>Guide in inglese</strong></a></p>

<p align="center">
  <a href="https://github.com/solarssk/ztm_warsaw/releases"><img src="https://img.shields.io/github/v/release/solarssk/ztm_warsaw?include_prereleases&label=release&color=066fd1" alt="release"></a>
  &nbsp;
  <a href="https://hacs.xyz/"><img src="https://img.shields.io/badge/HACS-Default-41BDF5" alt="HACS Default"></a>
  &nbsp;
  <img src="https://img.shields.io/badge/Home%20Assistant-2026.1%2B-41BDF5?logo=homeassistant&logoColor=white" alt="Home Assistant 2026.1+">
  &nbsp;
  <a href="LICENSE"><img src="https://img.shields.io/github/license/solarssk/ztm_warsaw" alt="License: MIT"></a>
</p>

> Questa guida riguarda la versione 2.x. Usi ancora la 1.x? [Leggi la guida per la versione 1.2](https://github.com/solarssk/ztm_warsaw/blob/v1.2.1/README.it.md)

## 🚀 Primi passi

1. Installa **Warsaw Public Transport** da Marketplace o HACS e riavvia Home Assistant.
2. Vai in **Impostazioni → Dispositivi e servizi → Aggiungi integrazione** e seleziona **Trasporto pubblico di Varsavia**.
3. Cerca una fermata o una stazione, scegli il punto di partenza e la linea, poi aggiungi la scheda **ZTM Warsaw** alla plancia. Non servono chiavi API né configurazioni YAML.

## ✨ Funzionalità

| Funzione | Cosa puoi fare |
| --- | --- |
| 🚋 **Trasporto urbano** | Riunisci le partenze di autobus, tram e metropolitana da più fermate in un unico tabellone. |
| 🚆 **Treni** | Scegli una stazione servita da SKM, Koleje Mazowieckie (R e RE) o WKD. Le previsioni dipendono dalla corsa. |
| 🚶 **Tempo a piedi** | Indica quanto impieghi a raggiungere ogni fermata per nascondere le corse che non fai più in tempo a prendere. |
| 🔔 **Automazioni** | Usa il calendario per ricevere un promemoria otto minuti prima della partenza programmata. |

**Copertura:** autobus, tram e metropolitana WTP, oltre a SKM, Koleje Mazowieckie e WKD. [Transitous](https://transitous.org/) fornisce orari e previsioni disponibili. Se il GPS è attivo, [Zbiorkom](https://zbiorkom.live/) fornisce le posizioni dei veicoli e le corse assegnate. In caso di dati mancanti, l’integrazione può usare le posizioni recenti di [mkuran.pl](https://mkuran.pl/gtfs/). Se entrambe le fonti GPS non sono disponibili, l’integrazione verifica se il [portale dei dati di Varsavia](https://dane.um.warszawa.pl/) segnala lavori di manutenzione. [Reti servite, limiti della ricerca e disponibilità dei dati](docs/wiki/03-Data-Coverage.md) (in inglese).

Con le previsioni attive, la scheda visibile invia a Zbiorkom la zona della fermata e il suo identificativo quando Transitous non fornisce una previsione per un autobus o un tram. Lo fa anche se il tabellone include una corsa non annullata di un autobus notturno di Varsavia, anche quando Transitous fornisce già una previsione. In entrambi i casi il GPS può essere disattivato. Con il GPS attivo, poco prima e dopo la partenza degli autobus notturni l’integrazione invia a Zbiorkom la zona e l’identificativo della fermata anche se la plancia è chiusa.

## 📱 Sulla plancia

Il **riquadro piccolo** occupa una riga, quello **grande** due. Sul **tabellone** puoi confrontare fino a 20 partenze, filtrare per destinazione, fissare l’altezza e includere le corse di domani.

Il tabellone, entrambi i riquadri e i dettagli della corsa danno la precedenza alle previsioni di Transitous. Se manca la previsione per un autobus o un tram, la scheda tiene conto di eventuali ritardi o cancellazioni confermati da Zbiorkom per quella corsa. Il link alla fonte compare solo nei dettagli della corsa.

## 🕘 Dettagli della partenza

![Autobus 101 con simbolo della sedia a rotelle e mappa, treno S1 in ritardo e partenze notturne](docs/images/trips-it.jpg)

*Dati di esempio* · © [OpenStreetMap](https://www.openstreetmap.org/copyright) · [VersaTiles](https://versatiles.org/)

A sinistra, il simbolo accanto alla fermata indica che, secondo l’orario, questa corsa del **101** è accessibile in sedia a rotelle. Anche le corse senza simbolo potrebbero esserlo. Con le previsioni in tempo reale attive, puoi nascondere il simbolo nell’editor della scheda.

Tocca **S1** per vedere come cinque minuti di ritardo spostano la partenza dalle **08:21 alle 08:26**. Puoi mostrare fino a cinque partenze successive. Di notte il tabellone distingue l’ultima corsa di oggi dalle prime di domani.

## 📍 Posizione dei mezzi

Il **punto verde** indica che è prevista una partenza puntuale. Il **segnaposto** compare quando una posizione GPS recente corrisponde alla corsa. Attiva separatamente i segnaposto e i sensori di distanza nelle impostazioni della linea. Alcuni treni KM e WKD hanno previsioni senza posizione sulla mappa.

## 🔄 Aggiornamento dalla versione 1.2

Esegui un backup di Home Assistant prima di aggiornare. Le fermate, i tempi a piedi e gli ID delle entità rimangono invariati. L’aggiornamento elimina la chiave dell’API comunale dalle voci migrate. La chiave può rimanere nei vecchi backup e nelle voci ignorate, ad esempio quelle disattivate o che non è stato possibile raggruppare per linea. Se richiesto, seleziona di nuovo lo stesso punto di partenza. Per tornare alla versione 1.x, ripristina il backup.

## 🩺 Risoluzione dei problemi

Vedi ancora la vecchia scheda? Rimuovi la copia installata separatamente dalle risorse della plancia e ricarica la pagina. Se manca la previsione, consulta l’orario programmato.

## 📚 Guide in inglese

- [Installazione e aggiornamento](docs/wiki/01-Installation.md)
- [Aggiungere una fermata o stazione](docs/wiki/02-Configuration.md)
- [Rimuovere una fermata, una linea o l’integrazione](docs/wiki/02-Configuration.md#removal)
- [Capire i sensori](docs/wiki/04-Concepts.md)
- [Configurare schede e avvisi](docs/wiki/05-Examples.md)
- [Verificare il GPS e i dati mancanti](docs/wiki/06-Troubleshooting.md)
- [2.x](docs/wiki/Home.md) · [Wiki](https://github.com/solarssk/ztm_warsaw/wiki) · [CHANGELOG](CHANGELOG.md)

## 🧑‍💻 Contribuire e sicurezza

Idee, segnalazioni di errori e pull request sono benvenute. Le indicazioni per contribuire sono in [CONTRIBUTING.md](CONTRIBUTING.md). Per segnalare una vulnerabilità, segui le istruzioni in [SECURITY.md](SECURITY.md).

<p align="center">
  <a href="https://github.com/solarssk/ztm_warsaw/actions/workflows/ci.yml"><img src="https://github.com/solarssk/ztm_warsaw/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  &nbsp;
  <a href="https://codecov.io/gh/solarssk/ztm_warsaw"><img src="https://codecov.io/gh/solarssk/ztm_warsaw/graph/badge.svg" alt="Codecov"></a>
  &nbsp;
  <a href="https://sonarcloud.io/summary/new_code?id=solarssk_ztm_warsaw"><img src="https://sonarcloud.io/api/project_badges/measure?project=solarssk_ztm_warsaw&metric=alert_status" alt="Quality Gate Status"></a>
  &nbsp;
  <a href="https://securityscorecards.dev/viewer/?uri=github.com/solarssk/ztm_warsaw"><img src="https://api.securityscorecards.dev/projects/github.com/solarssk/ztm_warsaw/badge" alt="OpenSSF Scorecard"></a>
</p>

## 🙌 Dati e ringraziamenti

**Fonti dei dati** · [Transitous](https://transitous.org/sources/) · © [OpenStreetMap](https://www.openstreetmap.org/copyright) · [mkuran.pl](https://mkuran.pl/gtfs/) · [Zbiorkom](https://zbiorkom.live/) · [Miasto Stołeczne Warszawa](https://api.um.warszawa.pl/)

Grazie, Dominik, per aver creato [Zbiorkom](https://zbiorkom.live/) e per aver messo a disposizione i dati! Prima di uscire di casa, i passeggeri possono controllare in Home Assistant dove si trova il loro autobus e se è previsto che arrivi in orario.

<details>
<summary>Storia del progetto e ringraziamenti per la versione 1.x</summary>

Dati: la città di Varsavia (**Miasto Stołeczne Warszawa**) e l’Autorità del trasporto pubblico di Varsavia (**Zarząd Transportu Miejskiego**, ZTM), tramite il portale dei dati aperti della città ([dane.um.warszawa.pl](https://dane.um.warszawa.pl)), con licenza [Creative Commons Attribution](https://creativecommons.org/licenses/by/4.0/deed.it).

Ho progettato il concetto, le funzionalità, la struttura e il collegamento con l’API pubblica della città di Varsavia. Non sono uno sviluppatore Python professionista, ma le mie conoscenze di base mi hanno permesso di pianificare il funzionamento del progetto.

Ho utilizzato ChatGPT come supporto per la sintassi, il debug e i dettagli di implementazione. Ho preso personalmente le decisioni sul progetto e sul suo funzionamento.

Grazie a [@peetereczek](https://github.com/peetereczek/ztm), il cui progetto precedente mi ha ispirato. Questa integrazione è stata sviluppata da zero come progetto indipendente.

Puoi contribuire allo sviluppo del progetto con idee, segnalazioni di errori e proposte di miglioramento.

</details>

### 📈 Andamento delle installazioni

[![Installazioni rilevate](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fanalytics.home-assistant.io%2Fcustom_integrations.json&query=%24.ztm_warsaw.total&label=Installazioni%20rilevate&color=066fd1&logo=homeassistant&logoColor=white&cacheSeconds=21600)](https://analytics.home-assistant.io/custom_integrations.json)

![Installazioni di ZTM Warsaw rilevate ogni giorno in Home Assistant](https://raw.githubusercontent.com/solarssk/ztm_warsaw/refs/heads/docs/installation-stats/installations.svg)

[Home Assistant Analytics](https://www.home-assistant.io/integrations/analytics/) conta solo le installazioni per cui è attiva la condivisione delle statistiche di utilizzo delle integrazioni. Più persone possono usare la stessa installazione. Il grafico si aggiorna ogni giorno.

[Dati giornalieri](https://github.com/solarssk/ztm_warsaw/blob/docs/installation-stats/history.json)

## 📄 Licenza

Il codice e la documentazione del progetto sono distribuiti con [licenza MIT](LICENSE). I dati e l’accesso alle API sono soggetti a [condizioni separate](NOTICE.md). Se crei una scheda o una mappa personalizzata, mantieni il link [Data: zbiorkom.live](https://zbiorkom.live/) ben visibile accanto ai dati di Zbiorkom.
