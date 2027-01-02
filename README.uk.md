<h1 align="center">ZTM Варшава для Home Assistant</h1>

<p align="center">
  🇬🇧 <a href="README.md">English</a> · 🇵🇱 <a href="README.pl.md">Polski</a> · 🇺🇦 <strong>Українська</strong> · 🇷🇺 <a href="README.ru.md">Русский</a> · 🇩🇪 <a href="README.de.md">Deutsch</a> · 🇪🇸 <a href="README.es.md">Español</a> · 🇫🇷 <a href="README.fr.md">Français</a> · 🇮🇹 <a href="README.it.md">Italiano</a>
</p>

<p align="center"><strong>Чи встигнете дійти до зупинки? Переглядайте час відправлення, затримки й розташування транспорту у Варшаві на панелі Home Assistant.</strong></p>

![Табло відправлень і плитки двох розмірів із прикладами даних](docs/images/board-uk.png)

<p align="center"><a href="#-перші-кроки"><strong>Перші кроки</strong></a> &nbsp;·&nbsp; <a href="#-можливості"><strong>Можливості</strong></a> &nbsp;·&nbsp; <a href="#-на-панелі"><strong>На панелі</strong></a> &nbsp;·&nbsp; <a href="#-оновлення-з-версії-12"><strong>Оновлення з версії 1.2</strong></a> &nbsp;·&nbsp; <a href="#-інструкції-англійською"><strong>Інструкції англійською</strong></a></p>

<p align="center">
  <a href="https://github.com/solarssk/ztm_warsaw/releases"><img src="https://img.shields.io/github/v/release/solarssk/ztm_warsaw?include_prereleases&label=release&color=066fd1" alt="release"></a>
  &nbsp;
  <a href="https://hacs.xyz/"><img src="https://img.shields.io/badge/HACS-Default-41BDF5" alt="HACS Default"></a>
  &nbsp;
  <img src="https://img.shields.io/badge/Home%20Assistant-2026.1%2B-41BDF5?logo=homeassistant&logoColor=white" alt="Home Assistant 2026.1+">
  &nbsp;
  <a href="LICENSE"><img src="https://img.shields.io/github/license/solarssk/ztm_warsaw" alt="License: MIT"></a>
</p>

> Цей посібник стосується версії 2.x. Досі користуєтеся 1.x? [Відкрити посібник для версії 1.2](https://github.com/solarssk/ztm_warsaw/blob/v1.2.1/README.uk.md)

## 🚀 Перші кроки

1. Установіть **Warsaw Public Transport** через Marketplace або HACS і перезапустіть Home Assistant.
2. Перейдіть до **Налаштування → Пристрої та служби → Додати інтеграцію** і виберіть **Громадський транспорт Варшави**.
3. Знайдіть зупинку або станцію, виберіть місце посадки й маршрут, а потім додайте картку **ZTM Warsaw** на панель. Ключ API та налаштування YAML не потрібні.

## ✨ Можливості

| Функція | Що можна зробити |
| --- | --- |
| 🚋 **Міський транспорт** | Об’єднайте на одному табло відправлення автобусів, трамваїв і метро з різних зупинок. |
| 🚆 **Залізниця** | Виберіть станцію SKM, Koleje Mazowieckie (R і RE) або WKD. Наявність прогнозу залежить від рейсу. |
| 🚶 **Час на дорогу** | Укажіть, скільки хвилин іти до кожної зупинки, щоб приховати рейси, на які вже не встигнете. |
| 🔔 **Автоматизації** | Налаштуйте в календарі нагадування за вісім хвилин до відправлення за розкладом. |

**Покриття:** автобуси, трамваї й метро WTP, а також SKM, Koleje Mazowieckie і WKD. [Transitous](https://transitous.org/) надає розклади та доступні прогнози. Якщо GPS увімкнено, інтеграція отримує від [Zbiorkom](https://zbiorkom.live/) координати транспорту та дані про призначення на рейси. Якщо координат бракує, інтеграція може використати свіжі дані з [mkuran.pl](https://mkuran.pl/gtfs/). Якщо обидва джерела GPS недоступні, інтеграція перевіряє, чи є на [порталі даних Варшави](https://dane.um.warszawa.pl/) повідомлення про технічні роботи. [Мережі, обмеження пошуку та доступність даних](docs/wiki/03-Data-Coverage.md) (англійською).

Якщо прогнози ввімкнено, видима на екрані картка надсилає до Zbiorkom координати ділянки навколо зупинки та її ідентифікатор, коли Transitous не надає прогнозу для автобуса або трамвая. Картка також надсилає ці дані, якщо на табло є нескасований рейс варшавського нічного автобуса, навіть коли прогноз Transitous уже доступний. В обох випадках GPS може бути вимкнено. Якщо GPS увімкнено, незадовго до відправлення нічного автобуса й невдовзі після нього інтеграція надсилає до Zbiorkom координати ділянки навколо зупинки та її ідентифікатор, навіть коли панель закрито.

## 📱 На панелі

**Мала плитка** займає один рядок, **велика** — два. На **табло** можна порівняти до 20 відправлень, вибрати напрямок, зафіксувати висоту й додати завтрашні рейси.

На табло, на обох плитках і в деталях рейсу перевагу мають прогнози Transitous. Якщо для автобуса чи трамвая прогнозу немає, картка враховує підтверджену затримку або скасування рейсу за даними Zbiorkom. Посилання на джерело є лише в деталях рейсу.

## 🕘 Деталі відправлення

![Автобус 101 із позначкою крісла колісного та мапою, затримка поїзда S1 і нічні рейси](docs/images/trips-uk.jpg)

*Приклад із вигаданими даними* · © [OpenStreetMap](https://www.openstreetmap.org/copyright) · [VersaTiles](https://versatiles.org/)

Ліворуч значок біля назви зупинки означає, що в розкладі цей рейс автобуса **101** позначено як доступний для людей у кріслах колісних. Рейс без значка теж може бути доступним. Якщо ввімкнено прогнози в реальному часі, значок можна приховати в редакторі картки.

Натисніть **S1**. Через затримку на п’ять хвилин час відправлення змінюється з **08:21 на 08:26**. Можна показати ще до п’яти наступних рейсів. На нічному табло видно останній рейс сьогодні й перші рейси завтра.

## 📍 Розташування транспорту

**Зелена крапка** означає, що за прогнозом транспорт вирушить вчасно. **Позначка на мапі** з’являється, коли свіжі дані GPS відповідають рейсу. Позначки й датчики відстані вмикаються окремо в налаштуваннях маршруту. Для деяких потягів KM і WKD доступні прогнози без позиції на мапі.

## 🔄 Оновлення з версії 1.2

Перед оновленням створіть резервну копію Home Assistant. Зупинки, час на дорогу та ідентифікатори сутностей збережуться. Під час оновлення ключ міського API видаляється з перенесених записів. Він може залишитися в старих резервних копіях і пропущених записах, наприклад якщо їх було вимкнено або не вдалося згрупувати за маршрутом. За потреби знову виберіть те саме місце посадки. Щоб повернутися до 1.x, відновіть резервну копію.

## 🩺 Усунення проблем

Досі бачите стару картку? Видаліть окремо встановлену копію з ресурсів панелі й оновіть сторінку. Якщо прогнозу немає, орієнтуйтеся на розклад.

## 📚 Інструкції англійською

- [Установлення й оновлення](docs/wiki/01-Installation.md)
- [Додавання зупинки чи станції](docs/wiki/02-Configuration.md)
- [Видалення зупинки, маршруту або інтеграції](docs/wiki/02-Configuration.md#removal)
- [Робота датчиків](docs/wiki/04-Concepts.md)
- [Картки й сповіщення](docs/wiki/05-Examples.md)
- [Перевірка GPS і відсутніх даних](docs/wiki/06-Troubleshooting.md)
- [2.x](docs/wiki/Home.md) · [Wiki](https://github.com/solarssk/ztm_warsaw/wiki) · [CHANGELOG](CHANGELOG.md)

## 🧑‍💻 Участь і безпека

Ви можете пропонувати ідеї, повідомляти про помилки й надсилати pull request. Правила участі наведено в [CONTRIBUTING.md](CONTRIBUTING.md). Про вразливості повідомляйте за інструкцією в [SECURITY.md](SECURITY.md).

<p align="center">
  <a href="https://github.com/solarssk/ztm_warsaw/actions/workflows/ci.yml"><img src="https://github.com/solarssk/ztm_warsaw/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  &nbsp;
  <a href="https://codecov.io/gh/solarssk/ztm_warsaw"><img src="https://codecov.io/gh/solarssk/ztm_warsaw/graph/badge.svg" alt="Codecov"></a>
  &nbsp;
  <a href="https://sonarcloud.io/summary/new_code?id=solarssk_ztm_warsaw"><img src="https://sonarcloud.io/api/project_badges/measure?project=solarssk_ztm_warsaw&metric=alert_status" alt="Quality Gate Status"></a>
  &nbsp;
  <a href="https://securityscorecards.dev/viewer/?uri=github.com/solarssk/ztm_warsaw"><img src="https://api.securityscorecards.dev/projects/github.com/solarssk/ztm_warsaw/badge" alt="OpenSSF Scorecard"></a>
</p>

## 🙌 Дані та подяки

**Джерела даних** · [Transitous](https://transitous.org/sources/) · © [OpenStreetMap](https://www.openstreetmap.org/copyright) · [mkuran.pl](https://mkuran.pl/gtfs/) · [Zbiorkom](https://zbiorkom.live/) · [Miasto Stołeczne Warszawa](https://api.um.warszawa.pl/)

Дякуємо Домініку за [Zbiorkom](https://zbiorkom.live/) і за те, що він ділиться даними! Ще до виходу з дому пасажири можуть перевірити в Home Assistant, де зараз їхній автобус і чи прибуде він вчасно.

<details>
<summary>Історія проєкту й подяки за версію 1.x</summary>

Дані: Місто Варшава (**Miasto Stołeczne Warszawa**) та Управління міського транспорту Варшави (**Zarząd Transportu Miejskiego**, ZTM) через портал відкритих даних міста ([dane.um.warszawa.pl](https://dane.um.warszawa.pl)) за ліцензією [Creative Commons Attribution](https://creativecommons.org/licenses/by/4.0/deed.uk).

Я сам розробив концепцію, функції, структуру інтеграції та спосіб роботи з публічним API міста Варшави. Я не професійний розробник Python, але базові знання дали мені змогу спланувати роботу проєкту.

ChatGPT допомагав мені із синтаксисом, пошуком помилок і деталями реалізації. Рішення щодо структури та роботи проєкту я ухвалював сам.

Дякую [@peetereczek](https://github.com/peetereczek/ztm), чий попередній проєкт став для мене джерелом натхнення. Цю інтеграцію створено з нуля як незалежний проєкт.

Запрошую долучатися до розвитку проєкту: пропонувати ідеї, повідомляти про помилки та надсилати вдосконалення.

</details>

### 📈 Історія встановлень

[![Встановлення зі статистикою](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fanalytics.home-assistant.io%2Fcustom_integrations.json&query=%24.ztm_warsaw.total&label=%D0%92%D1%81%D1%82%D0%B0%D0%BD%D0%BE%D0%B2%D0%BB%D0%B5%D0%BD%D0%BD%D1%8F%20%D0%B7%D1%96%20%D1%81%D1%82%D0%B0%D1%82%D0%B8%D1%81%D1%82%D0%B8%D0%BA%D0%BE%D1%8E&color=066fd1&logo=homeassistant&logoColor=white&cacheSeconds=21600)](https://analytics.home-assistant.io/custom_integrations.json)

![Кількість встановлень ZTM Warsaw у Home Assistant за днями](https://raw.githubusercontent.com/solarssk/ztm_warsaw/refs/heads/docs/installation-stats/installations.svg)

[Home Assistant Analytics](https://www.home-assistant.io/integrations/analytics/) враховує лише встановлення, для яких увімкнено надсилання статистики використання інтеграцій. Одним встановленням можуть користуватися кілька людей. Графік оновлюється щодня.

[Дані за днями](https://github.com/solarssk/ztm_warsaw/blob/docs/installation-stats/history.json)

## 📄 Ліцензія

Код і документація проєкту доступні за [ліцензією MIT](LICENSE). Для даних і доступу до API діють [окремі умови](NOTICE.md). Якщо ви створюєте власну картку чи мапу, розмістіть посилання [Data: zbiorkom.live](https://zbiorkom.live/) на видноті поруч із даними Zbiorkom.
