<h1 align="center">ZTM Варшава для Home Assistant</h1>

<p align="center">
  🇬🇧 <a href="README.md">English</a> · 🇵🇱 <a href="README.pl.md">Polski</a> · 🇺🇦 <a href="README.uk.md">Українська</a> · 🇷🇺 <strong>Русский</strong> · 🇩🇪 <a href="README.de.md">Deutsch</a> · 🇪🇸 <a href="README.es.md">Español</a> · 🇫🇷 <a href="README.fr.md">Français</a> · 🇮🇹 <a href="README.it.md">Italiano</a>
</p>

<p align="center"><strong>Успеете дойти до остановки? Проверяйте время отправления, задержки и местоположение транспорта в Варшаве на панели Home Assistant.</strong></p>

![Табло отправлений и плитки двух размеров с примерами данных](docs/images/board-ru.png)

<p align="center"><a href="#-первые-шаги"><strong>Первые шаги</strong></a> &nbsp;·&nbsp; <a href="#-возможности"><strong>Возможности</strong></a> &nbsp;·&nbsp; <a href="#-на-панели"><strong>На панели</strong></a> &nbsp;·&nbsp; <a href="#-обновление-с-версии-12"><strong>Обновление с версии 1.2</strong></a> &nbsp;·&nbsp; <a href="#-инструкции-на-английском"><strong>Инструкции на английском</strong></a></p>

<p align="center">
  <a href="https://github.com/solarssk/ztm_warsaw/releases"><img src="https://img.shields.io/github/v/release/solarssk/ztm_warsaw?include_prereleases&label=release&color=066fd1" alt="release"></a>
  &nbsp;
  <a href="https://hacs.xyz/"><img src="https://img.shields.io/badge/HACS-Default-41BDF5" alt="HACS Default"></a>
  &nbsp;
  <img src="https://img.shields.io/badge/Home%20Assistant-2026.1%2B-41BDF5?logo=homeassistant&logoColor=white" alt="Home Assistant 2026.1+">
  &nbsp;
  <a href="LICENSE"><img src="https://img.shields.io/github/license/solarssk/ztm_warsaw" alt="License: MIT"></a>
</p>

> Это руководство для версии 2.x. Ещё используете 1.x? [Открыть руководство для версии 1.2](https://github.com/solarssk/ztm_warsaw/blob/v1.2.1/README.ru.md)

## 🚀 Первые шаги

1. Установите **Warsaw Public Transport** через Marketplace или HACS и перезапустите Home Assistant.
2. Откройте **Настройки → Устройства и службы → Добавить интеграцию** и выберите **Общественный транспорт Варшавы**.
3. Найдите остановку или станцию, выберите место посадки и маршрут, затем добавьте карточку **ZTM Warsaw** на панель. Ключ API и настройка YAML не нужны.

## ✨ Возможности

| Функция | Что можно сделать |
| --- | --- |
| 🚋 **Городской транспорт** | Соберите на одном табло отправления автобусов, трамваев и метро с разных остановок. |
| 🚆 **Поезда** | Выберите станцию SKM, Koleje Mazowieckie (R и RE) или WKD. Доступность прогноза зависит от рейса. |
| 🚶 **Время в пути пешком** | Укажите, сколько минут идти до каждой остановки, чтобы скрыть рейсы, на которые уже не успеете. |
| 🔔 **Автоматизации** | Настройте в календаре напоминание за восемь минут до отправления по расписанию. |

**Охват:** автобусы, трамваи и метро WTP, а также SKM, Koleje Mazowieckie и WKD. [Transitous](https://transitous.org/) предоставляет расписания и доступные прогнозы. Если GPS включён, интеграция получает от [Zbiorkom](https://zbiorkom.live/) координаты транспорта и данные о назначении на рейсы. Недостающие координаты можно дополнить свежими данными с [mkuran.pl](https://mkuran.pl/gtfs/). Если оба источника GPS недоступны, интеграция проверяет, есть ли на [портале данных Варшавы](https://dane.um.warszawa.pl/) сообщение о технических работах. [Сети, ограничения поиска и доступность данных](docs/wiki/03-Data-Coverage.md) (на английском).

Если прогнозы включены, видимая на экране карточка отправляет в Zbiorkom координаты участка вокруг остановки и её идентификатор, когда Transitous не даёт прогноза для автобуса или трамвая. Карточка также отправляет эти данные, если на табло есть неотменённый рейс варшавского ночного автобуса, даже когда прогноз Transitous уже доступен. В обоих случаях GPS может быть отключён. При включённом GPS незадолго до отправления ночного автобуса и вскоре после него интеграция передаёт в Zbiorkom координаты участка вокруг остановки и её идентификатор, даже если панель закрыта.

## 📱 На панели

**Малая плитка** занимает одну строку, **большая** — две. На **табло** можно сравнить до 20 отправлений, выбрать направление, зафиксировать высоту и добавить завтрашние рейсы.

На табло, на обеих плитках и в описании рейса приоритет имеют прогнозы Transitous. Если для автобуса или трамвая нет прогноза, карточка учитывает подтверждённую задержку или отмену рейса по данным Zbiorkom. Ссылка на источник доступна только в описании рейса.

## 🕘 Подробности отправления

![Автобус 101 со значком инвалидной коляски и картой, опоздание поезда S1 и ночные рейсы](docs/images/trips-ru.jpg)

*Условные данные* · © [OpenStreetMap](https://www.openstreetmap.org/copyright) · [VersaTiles](https://versatiles.org/)

Слева значок рядом с остановкой означает, что в расписании этот рейс автобуса **101** отмечен как доступный для пассажиров на инвалидных колясках. Рейс без значка тоже может быть доступен. Если включены прогнозы в реальном времени, значок можно скрыть в редакторе карточки.

Нажмите **S1**. Из-за задержки на пять минут отправление переносится с **08:21 на 08:26**. Можно показать ещё до пяти следующих рейсов. На ночном табло видны последний рейс сегодня и первые рейсы завтра.

## 📍 Местоположение транспорта

**Зелёная точка** означает, что по прогнозу транспорт отправится вовремя. **Метка** появляется, когда свежие данные GPS соответствуют рейсу. Метки и датчики расстояния включаются отдельно в настройках маршрута. Для некоторых поездов KM и WKD доступны прогнозы без отображения на карте.

## 🔄 Обновление с версии 1.2

Перед обновлением создайте резервную копию Home Assistant. Остановки, время на дорогу и идентификаторы сущностей сохранятся. При обновлении ключ городского API удаляется из перенесённых записей. Он может остаться в старых резервных копиях и пропущенных записях, например если они были отключены или их не удалось сгруппировать по маршруту. При необходимости снова выберите то же место посадки. Чтобы вернуться к версии 1.x, восстановите резервную копию.

## 🩺 Решение проблем

По-прежнему видите старую карточку? Удалите отдельно установленную копию из ресурсов панели и обновите страницу. Если прогноза нет, ориентируйтесь на расписание.

## 📚 Инструкции на английском

- [Установка и обновление](docs/wiki/01-Installation.md)
- [Добавление остановки или станции](docs/wiki/02-Configuration.md)
- [Удаление остановки, маршрута или интеграции](docs/wiki/02-Configuration.md#removal)
- [Работа датчиков](docs/wiki/04-Concepts.md)
- [Карточки и уведомления](docs/wiki/05-Examples.md)
- [Проверка GPS и отсутствующих данных](docs/wiki/06-Troubleshooting.md)
- [2.x](docs/wiki/Home.md) · [Wiki](https://github.com/solarssk/ztm_warsaw/wiki) · [CHANGELOG](CHANGELOG.md)

## 🧑‍💻 Участие и безопасность

Вы можете предлагать идеи, сообщать об ошибках и отправлять pull request. Правила участия приведены в [CONTRIBUTING.md](CONTRIBUTING.md). Об уязвимостях сообщайте по инструкции в [SECURITY.md](SECURITY.md).

<p align="center">
  <a href="https://github.com/solarssk/ztm_warsaw/actions/workflows/ci.yml"><img src="https://github.com/solarssk/ztm_warsaw/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  &nbsp;
  <a href="https://codecov.io/gh/solarssk/ztm_warsaw"><img src="https://codecov.io/gh/solarssk/ztm_warsaw/graph/badge.svg" alt="Codecov"></a>
  &nbsp;
  <a href="https://sonarcloud.io/summary/new_code?id=solarssk_ztm_warsaw"><img src="https://sonarcloud.io/api/project_badges/measure?project=solarssk_ztm_warsaw&metric=alert_status" alt="Quality Gate Status"></a>
  &nbsp;
  <a href="https://securityscorecards.dev/viewer/?uri=github.com/solarssk/ztm_warsaw"><img src="https://api.securityscorecards.dev/projects/github.com/solarssk/ztm_warsaw/badge" alt="OpenSSF Scorecard"></a>
</p>

## 🙌 Данные и благодарности

**Источники данных** · [Transitous](https://transitous.org/sources/) · © [OpenStreetMap](https://www.openstreetmap.org/copyright) · [mkuran.pl](https://mkuran.pl/gtfs/) · [Zbiorkom](https://zbiorkom.live/) · [Miasto Stołeczne Warszawa](https://api.um.warszawa.pl/)

Спасибо Доминику за [Zbiorkom](https://zbiorkom.live/) и за то, что он делится данными! Ещё до выхода из дома пассажиры могут проверить в Home Assistant, где сейчас их автобус и приедет ли он вовремя.

<details>
<summary>История проекта и благодарности за версию 1.x</summary>

Данные: Город Варшава (**Miasto Stołeczne Warszawa**) и Управление городского транспорта Варшавы (**Zarząd Transportu Miejskiego**, ZTM) через портал открытых данных города ([dane.um.warszawa.pl](https://dane.um.warszawa.pl)) по лицензии [Creative Commons Attribution](https://creativecommons.org/licenses/by/4.0/deed.ru).

Я сам разработал концепцию, функции, структуру интеграции и способ работы с публичным API города Варшавы. Я не профессиональный разработчик Python, но базовые знания позволили мне спланировать работу проекта.

ChatGPT помогал мне с синтаксисом, поиском ошибок и деталями реализации. Решения о структуре и работе проекта я принимал сам.

Спасибо [@peetereczek](https://github.com/peetereczek/ztm), чей предыдущий проект послужил для меня источником вдохновения. Эта интеграция создана с нуля как независимый проект.

Приглашаю участвовать в развитии проекта: предлагать идеи, сообщать об ошибках и присылать улучшения.

</details>

### 📈 История установок

[![Установки со статистикой](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fanalytics.home-assistant.io%2Fcustom_integrations.json&query=%24.ztm_warsaw.total&label=%D0%A3%D1%81%D1%82%D0%B0%D0%BD%D0%BE%D0%B2%D0%BA%D0%B8%20%D1%81%D0%BE%20%D1%81%D1%82%D0%B0%D1%82%D0%B8%D1%81%D1%82%D0%B8%D0%BA%D0%BE%D0%B9&color=066fd1&logo=homeassistant&logoColor=white&cacheSeconds=21600)](https://analytics.home-assistant.io/custom_integrations.json)

![Число установок ZTM Warsaw в Home Assistant по дням](https://raw.githubusercontent.com/solarssk/ztm_warsaw/refs/heads/docs/installation-stats/installations.svg)

[Home Assistant Analytics](https://www.home-assistant.io/integrations/analytics/) учитывает только установки, для которых включена отправка статистики использования интеграций. Одной установкой могут пользоваться несколько человек. График обновляется ежедневно.

[Данные по дням](https://github.com/solarssk/ztm_warsaw/blob/docs/installation-stats/history.json)

## 📄 Лицензия

Код и документация проекта доступны по [лицензии MIT](LICENSE). Для данных и доступа к API действуют [отдельные условия](NOTICE.md). Если вы создаёте свою карточку или карту, разместите ссылку [Data: zbiorkom.live](https://zbiorkom.live/) на видном месте рядом с данными Zbiorkom.
