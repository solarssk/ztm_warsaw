<h1 align="center">ZTM Varsovie pour Home Assistant</h1>

<p align="center">
  🇬🇧 <a href="README.md">English</a> · 🇵🇱 <a href="README.pl.md">Polski</a> · 🇺🇦 <a href="README.uk.md">Українська</a> · 🇷🇺 <a href="README.ru.md">Русский</a> · 🇩🇪 <a href="README.de.md">Deutsch</a> · 🇪🇸 <a href="README.es.md">Español</a> · 🇫🇷 <strong>Français</strong> · 🇮🇹 <a href="README.it.md">Italiano</a>
</p>

<p align="center"><strong>Avez-vous le temps de rejoindre votre arrêt ? Consultez les départs, les retards et la position des véhicules à Varsovie sur votre tableau de bord Home Assistant.</strong></p>

![Tableau des départs et deux tailles de tuiles avec des données d’exemple](docs/images/board-fr.png)

<p align="center"><a href="#-premiers-pas"><strong>Premiers pas</strong></a> &nbsp;·&nbsp; <a href="#-fonctionnalités"><strong>Fonctionnalités</strong></a> &nbsp;·&nbsp; <a href="#-tableau-de-bord"><strong>Tableau de bord</strong></a> &nbsp;·&nbsp; <a href="#-mise-à-jour-depuis-la-version-12"><strong>Mise à jour depuis la version 1.2</strong></a> &nbsp;·&nbsp; <a href="#-guides-en-anglais"><strong>Guides en anglais</strong></a></p>

<p align="center">
  <a href="https://github.com/solarssk/ztm_warsaw/releases"><img src="https://img.shields.io/github/v/release/solarssk/ztm_warsaw?include_prereleases&label=release&color=066fd1" alt="release"></a>
  &nbsp;
  <a href="https://hacs.xyz/"><img src="https://img.shields.io/badge/HACS-Default-41BDF5" alt="HACS Default"></a>
  &nbsp;
  <img src="https://img.shields.io/badge/Home%20Assistant-2026.1%2B-41BDF5?logo=homeassistant&logoColor=white" alt="Home Assistant 2026.1+">
  &nbsp;
  <a href="LICENSE"><img src="https://img.shields.io/github/license/solarssk/ztm_warsaw" alt="License: MIT"></a>
</p>

> Ce guide concerne la version 2.x. Vous utilisez encore la version 1.x ? [Consulter le guide de la version 1.2](https://github.com/solarssk/ztm_warsaw/blob/v1.2.1/README.fr.md)

## 🚀 Premiers pas

1. Installez **Warsaw Public Transport** depuis Marketplace ou HACS, puis redémarrez Home Assistant.
2. Dans **Paramètres → Appareils et services → Ajouter une intégration**, sélectionnez **Transports publics de Varsovie**.
3. Recherchez un arrêt ou une gare, choisissez le point de départ et la ligne, puis ajoutez la carte **ZTM Warsaw** au tableau de bord. Aucune clé API ni configuration YAML n’est nécessaire.

## ✨ Fonctionnalités

| Fonction | Ce que vous pouvez faire |
| --- | --- |
| 🚋 **Transports urbains** | Regroupez les départs de bus, de tramway et de métro de plusieurs arrêts sur un seul tableau. |
| 🚆 **Trains** | Choisissez une gare desservie par SKM, Koleje Mazowieckie (R et RE) ou WKD. Les estimations dépendent du trajet. |
| 🚶 **Temps de marche** | Indiquez le temps de marche pour chaque arrêt afin de masquer les départs que vous ne pouvez plus prendre. |
| 🔔 **Automatisations** | Utilisez le calendrier pour recevoir un rappel huit minutes avant le départ prévu. |

**Couverture :** bus, tramways et métro du réseau WTP, ainsi que SKM, Koleje Mazowieckie et WKD. [Transitous](https://transitous.org/) fournit les horaires et les prévisions disponibles. Si le GPS est activé, [Zbiorkom](https://zbiorkom.live/) fournit les positions des véhicules et leur affectation aux trajets. Les positions récentes de [mkuran.pl](https://mkuran.pl/gtfs/) peuvent compléter les données manquantes. Si les deux sources GPS sont indisponibles, l’intégration vérifie si le [portail de données de Varsovie](https://dane.um.warszawa.pl/) signale une maintenance. [Réseaux, limites de recherche et disponibilité des données](docs/wiki/03-Data-Coverage.md) (en anglais).

Lorsque les prévisions sont activées, la carte visible envoie à Zbiorkom la zone autour du point d’arrêt et son identifiant si Transitous ne fournit pas de prévision pour un bus ou un tramway. Elle le fait aussi si le tableau comporte un départ de bus de nuit à Varsovie qui n’a pas été annulé, même si Transitous fournit déjà une prévision. Dans les deux cas, le GPS peut être désactivé. Si le GPS est activé, l’intégration transmet à Zbiorkom la zone et l’identifiant du point d’arrêt peu avant et après le départ des bus de nuit, même si le tableau de bord est fermé.

## 📱 Tableau de bord

La **petite tuile** occupe une ligne et la **grande**, deux. Le **tableau des départs** permet de comparer jusqu’à 20 départs, de filtrer par destination, de fixer la hauteur et d’inclure les départs du lendemain.

Le tableau, les deux tuiles et le détail du trajet privilégient les prévisions de Transitous. En l’absence de prévision pour un bus ou un tramway, la carte tient compte du retard ou de l’annulation signalés par Zbiorkom pour ce trajet. Le lien vers la source figure uniquement dans le détail du trajet.

## 🕘 Détails du départ

![Bus 101 avec pictogramme de fauteuil roulant et carte, train S1 en retard et départs de nuit](docs/images/trips-fr.jpg)

*Données fictives* · © [OpenStreetMap](https://www.openstreetmap.org/copyright) · [VersaTiles](https://versatiles.org/)

À gauche, le pictogramme à côté de l’arrêt indique que ce départ du **101** est annoncé comme accessible en fauteuil roulant. Son absence n’exclut pas cette possibilité. Lorsque les prévisions en temps réel sont activées, vous pouvez masquer le pictogramme dans l’éditeur de la carte.

Appuyez sur **S1**. Avec cinq minutes de retard, le départ passe de **08 h 21 à 08 h 26**. Vous pouvez afficher jusqu’à cinq départs suivants. La nuit, le tableau distingue le dernier départ du jour des premiers départs du lendemain.

## 📍 Position des véhicules

Le **point vert** indique que le véhicule devrait partir à l’heure. Une **épingle** signale qu’une position GPS récente correspond au trajet. Activez les repères et les capteurs de distance séparément dans les paramètres de la ligne. Certains trains KM et WKD ont une heure estimée, sans localisation sur la carte.

## 🔄 Mise à jour depuis la version 1.2

Sauvegardez Home Assistant avant la mise à jour. Vous conservez les arrêts, les temps de marche et les identifiants des entités. La mise à jour supprime la clé de l’API municipale des entrées migrées. Elle peut subsister dans les anciennes sauvegardes et les entrées ignorées, par exemple si elles étaient désactivées ou si elles n’ont pas pu être regroupées par ligne. Si nécessaire, sélectionnez à nouveau le même point de départ. Pour revenir à la version 1.x, restaurez la sauvegarde.

## 🩺 Dépannage

L’ancienne carte s’affiche toujours ? Retirez la version installée séparément des ressources du tableau de bord et rechargez la page. En l’absence d’estimation, consultez l’horaire prévu.

## 📚 Guides en anglais

- [Installation et mise à jour](docs/wiki/01-Installation.md)
- [Ajouter un arrêt ou une gare](docs/wiki/02-Configuration.md)
- [Supprimer un arrêt, une ligne ou l’intégration](docs/wiki/02-Configuration.md#removal)
- [Comprendre les capteurs](docs/wiki/04-Concepts.md)
- [Configurer les cartes et les alertes](docs/wiki/05-Examples.md)
- [Vérifier le GPS et les données manquantes](docs/wiki/06-Troubleshooting.md)
- [2.x](docs/wiki/Home.md) · [Wiki](https://github.com/solarssk/ztm_warsaw/wiki) · [CHANGELOG](CHANGELOG.md)

## 🧑‍💻 Contribuer et sécurité

Les idées, signalements de bugs et pull requests sont les bienvenus. Les consignes de contribution figurent dans [CONTRIBUTING.md](CONTRIBUTING.md). Pour signaler une vulnérabilité, suivez les instructions de [SECURITY.md](SECURITY.md).

<p align="center">
  <a href="https://github.com/solarssk/ztm_warsaw/actions/workflows/ci.yml"><img src="https://github.com/solarssk/ztm_warsaw/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  &nbsp;
  <a href="https://codecov.io/gh/solarssk/ztm_warsaw"><img src="https://codecov.io/gh/solarssk/ztm_warsaw/graph/badge.svg" alt="Codecov"></a>
  &nbsp;
  <a href="https://sonarcloud.io/summary/new_code?id=solarssk_ztm_warsaw"><img src="https://sonarcloud.io/api/project_badges/measure?project=solarssk_ztm_warsaw&metric=alert_status" alt="Quality Gate Status"></a>
  &nbsp;
  <a href="https://securityscorecards.dev/viewer/?uri=github.com/solarssk/ztm_warsaw"><img src="https://api.securityscorecards.dev/projects/github.com/solarssk/ztm_warsaw/badge" alt="OpenSSF Scorecard"></a>
</p>

## 🙌 Données et remerciements

**Sources des données** · [Transitous](https://transitous.org/sources/) · © [OpenStreetMap](https://www.openstreetmap.org/copyright) · [mkuran.pl](https://mkuran.pl/gtfs/) · [Zbiorkom](https://zbiorkom.live/) · [Miasto Stołeczne Warszawa](https://api.um.warszawa.pl/)

Merci à Dominik d’avoir créé [Zbiorkom](https://zbiorkom.live/) et de partager ses données ! Avant de partir de chez eux, les voyageurs peuvent consulter Home Assistant pour savoir où se trouve leur bus et s’il devrait arriver à l’heure.

<details>
<summary>Historique du projet et remerciements pour la version 1.x</summary>

Données : la ville de Varsovie (**Miasto Stołeczne Warszawa**) et l’autorité des transports publics de Varsovie (**Zarząd Transportu Miejskiego**, ZTM), via le portail de données ouvertes de la ville ([dane.um.warszawa.pl](https://dane.um.warszawa.pl)), sous licence [Creative Commons Attribution](https://creativecommons.org/licenses/by/4.0/deed.fr).

J’ai conçu le principe, les fonctionnalités, la structure et la connexion à l’API publique de la ville de Varsovie. Je ne suis pas développeur Python professionnel, mais mes connaissances de base m’ont permis de définir le fonctionnement du projet.

J’ai utilisé ChatGPT pour m’aider avec la syntaxe, le débogage et les détails de l’implémentation. J’ai pris moi-même les décisions concernant la conception et le fonctionnement du projet.

Merci à [@peetereczek](https://github.com/peetereczek/ztm), dont le projet précédent m’a inspiré. Cette intégration a été créée de toutes pièces comme un projet indépendant.

Vous pouvez contribuer au projet en proposant des idées, en signalant des bugs ou en soumettant des améliorations.

</details>

### 📈 Évolution des installations

[![Installations recensées](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fanalytics.home-assistant.io%2Fcustom_integrations.json&query=%24.ztm_warsaw.total&label=Installations%20recens%C3%A9es&color=066fd1&logo=homeassistant&logoColor=white&cacheSeconds=21600)](https://analytics.home-assistant.io/custom_integrations.json)

![Nombre quotidien d’installations de ZTM Warsaw recensées dans Home Assistant](https://raw.githubusercontent.com/solarssk/ztm_warsaw/refs/heads/docs/installation-stats/installations.svg)

[Home Assistant Analytics](https://www.home-assistant.io/integrations/analytics/) recense uniquement les installations qui partagent les statistiques d’utilisation des intégrations. Plusieurs personnes peuvent utiliser la même installation. Le graphique est mis à jour chaque jour.

[Données quotidiennes](https://github.com/solarssk/ztm_warsaw/blob/docs/installation-stats/history.json)

## 📄 Licence

Le code et la documentation du projet sont sous [licence MIT](LICENSE). Les données et l’accès aux API sont soumis à des [conditions distinctes](NOTICE.md). Si vous créez votre propre carte ou plan, placez le lien [Data: zbiorkom.live](https://zbiorkom.live/) bien en vue à côté des données de Zbiorkom.
