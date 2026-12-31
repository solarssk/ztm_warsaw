// Keep the existing ztm-warsaw-card tag, badge palette and entity configuration.
// transport icon per leading code
const codeToIcon = {
  'T': 'mdi:tram',
  'M': 'mdi:subway-variant',
  'S': 'mdi:train',
  'R': 'mdi:train',
  'WKD': 'mdi:train',
  'default': 'mdi:bus'
};

// background colour for line badge
const codeToColor = {
  'T': '#1565c0',       // tram (dark blue)
  'M': '#00766a',       // metro (teal)
  'R': '#287347',
  'WKD': '#38539b',
  'S': '#b94700',       // SKM (orange)
  'N': '#512da8',       // night bus (purple)

  'C': '#455a64',       // cemetery
  'Z': '#6d4c41',       // replacement
  'L': '#5d4037',       // local suburban

  '4': '#d32f2f',       // fast periodic (red)
  '5': '#b71c1c',       // fast bus (dark red)
  'E': '#c62828',       // express (red)

  '7': '#388e3c',       // zone buses (green)
  '8': '#2e7d32',       // zone periodic
  '9': '#1b5e20',       // special

  'default': '#1976d2'  // default blue
};


const messages = {
  en: ["No more departures today or tomorrow", "Departure data unavailable"],
  pl: ["Brak kolejnych odjazdów dziś i jutro", "Dane o odjazdach są niedostępne"],
  de: ["Heute und morgen keine weiteren Abfahrten", "Abfahrtsdaten nicht verfügbar"],
  es: ["No hay más salidas hoy ni mañana", "Datos de salidas no disponibles"],
  fr: ["Aucun autre départ aujourd’hui ou demain", "Données de départ indisponibles"],
  it: ["Nessun’altra partenza oggi o domani", "Dati sulle partenze non disponibili"],
  ru: ["Сегодня и завтра отправлений больше нет", "Данные об отправлениях недоступны"],
  uk: ["Сьогодні й завтра відправлень більше немає", "Дані про відправлення недоступні"],
};

const defaults = {
  title: "", tile:false, tile_time:"auto", show_gps:true, tile_status:true, tile_stop:true, limit: 5, compact: false, fixed_height: true, show_tomorrow: true, realtime: true, show_cancelled: true,
  detail_count:3, detail_direction:true, detail_plan:true, detail_map:true, detail_no_gps:true, detail_accessibility:true,
  show_plan: true, icons: true, colors: true, walking: true, direction: "",
};

const labels = {
  en: "Title|Stops|Lines|Destination|Departures|Compact layout|Show live predictions|Show cancelled trips|Show scheduled times|Transport icons|Line colours|Allow for walking time|All destinations|Data sources|Cancelled|On time|Live data unavailable|Select a departure sensor|Appearance|Predictions|Fixed height|Include tomorrow’s departures|That’s all for today|No matching departures|No matching departures today|Last departure today|Small tile|View to open on tap|Scheduled|Expected|Vehicle|No confirmed GPS position|GPS position|No departures|No data|Display|Departure board|Large tile|Main time|Automatic|Time remaining|Departure time|GPS indicator|Punctuality|Boarding stop|Trip details|Later departures (0–5)|Same destination only|Scheduled time|Vehicle map|Missing GPS notice|Next departures|Wheelchair access|This trip is wheelchair accessible|Loading departures|Updates resume automatically|Some departures unavailable|Check filters|No matches",
  pl: "Tytuł|Przystanki|Linie|Kierunek|Liczba odjazdów|Widok kompaktowy|Pokazuj prognozowane odjazdy|Pokaż odwołane kursy|Pokaż godziny rozkładowe|Ikony środków transportu|Kolory linii|Uwzględnij czas dojścia|Wszystkie kierunki|Źródła danych|Odwołany|Punktualnie|Prognozy niedostępne|Wybierz czujnik odjazdów|Wygląd|Prognozy|Stała wysokość|Pokaż też jutrzejsze odjazdy|Na dziś to już wszystko|Brak pasujących odjazdów|Brak pasujących odjazdów na dziś|Ostatni odjazd dzisiaj|Mały kafelek|Po dotknięciu otwórz widok|Plan|Prognoza|Pojazd|Brak potwierdzonej pozycji GPS|Pozycja GPS|Brak odjazdów|Brak danych|Widok|Tablica odjazdów|Duży kafelek|Główny czas|Automatycznie|Czas do odjazdu|Godzina odjazdu|Wskaźnik GPS|Punktualność|Przystanek odjazdu|Szczegóły odjazdu|Liczba kolejnych odjazdów (0–5)|Tylko ten sam kierunek|Godzina rozkładowa|Mapa pojazdu|Informacja o braku GPS|Kolejne odjazdy|Dostępność dla osób na wózkach|Kurs dostępny dla osób na wózkach|Wczytywanie odjazdów|Dane odświeżą się automatycznie|Brakuje części odjazdów|Sprawdź filtry|Brak wyników",
  de: "Titel|Haltestellen|Linien|Richtung|Anzahl der Abfahrten|Kompaktansicht|Echtzeitprognosen anzeigen|Ausfälle anzeigen|Planzeiten anzeigen|Verkehrsmittelsymbole|Linienfarben|Fußweg einplanen|Alle Richtungen|Datenquellen|Entfällt|Pünktlich|Keine Echtzeitdaten verfügbar|Abfahrtssensor auswählen|Darstellung|Prognosen|Feste Höhe|Morgige Abfahrten anzeigen|Für heute war’s das|Keine passenden Abfahrten|Heute keine passenden Abfahrten|Letzte Abfahrt heute|Kleine Kachel|Ansicht beim Tippen öffnen|Fahrplan|Prognose|Fahrzeug|Keine bestätigte GPS-Position|GPS-Position|Keine Abfahrten|Keine Daten|Ansicht|Abfahrtstafel|Große Kachel|Zeitangabe im Vordergrund|Automatisch|Restzeit|Abfahrtszeit|GPS-Anzeige|Pünktlichkeit|Einstiegshaltestelle|Abfahrtsdetails|Weitere Abfahrten (0–5)|Nur dasselbe Ziel|Planmäßige Abfahrt|Fahrzeugkarte|Hinweis bei fehlender GPS-Position|Nächste Abfahrten|Rollstuhlgerechte Fahrten|Rollstuhlgerechte Fahrt|Abfahrten werden geladen|Die Anzeige aktualisiert sich automatisch|Einige Abfahrten fehlen|Filter prüfen|Keine Treffer",
  fr: "Titre|Arrêts|Lignes|Direction|Nombre de départs|Affichage compact|Afficher les prévisions en temps réel|Afficher les départs supprimés|Afficher les horaires prévus|Icônes de transport|Couleurs des lignes|Tenir compte du trajet à pied|Toutes les directions|Sources des données|Supprimé|À l’heure|Prévisions indisponibles|Sélectionnez un capteur de départs|Apparence|Prévisions|Hauteur fixe|Inclure les départs de demain|C’est tout pour aujourd’hui|Aucun départ correspondant|Aucun départ correspondant aujourd’hui|Dernier départ du jour|Petite tuile|Vue à ouvrir au toucher|Horaire prévu|Estimation|Véhicule|Aucune position GPS confirmée|Position GPS|Aucun départ|Aucune donnée|Affichage|Tableau des départs|Grande tuile|Heure mise en avant|Automatique|Temps restant|Heure de départ|Indicateur GPS|Ponctualité|Arrêt de départ|Détails du départ|Départs suivants (0–5)|Même destination uniquement|Horaire prévu|Carte du véhicule|Position GPS indisponible|Prochains départs|Accès en fauteuil roulant|Trajet accessible en fauteuil roulant|Chargement des départs|Les données se mettront à jour automatiquement|Certains départs sont indisponibles|Vérifiez les filtres|Aucun résultat",
  es: "Título|Paradas|Líneas|Dirección|Número de salidas|Vista compacta|Mostrar previsiones en tiempo real|Mostrar salidas canceladas|Mostrar horarios previstos|Iconos de transporte|Colores de las líneas|Incluir el tiempo a pie|Todas las direcciones|Fuentes de datos|Cancelada|En hora|Previsiones no disponibles|Elige un sensor de salidas|Aspecto|Previsiones|Altura fija|Incluir las salidas de mañana|Por hoy no hay más salidas|No hay salidas que coincidan|Hoy no hay salidas que coincidan|Última salida de hoy|Tarjeta pequeña|Vista que se abre al tocar|Hora prevista|Estimación|Vehículo|Sin posición GPS confirmada|Posición GPS|Sin salidas|Sin datos|Vista|Panel de salidas|Tarjeta grande|Hora destacada|Automática|Tiempo restante|Hora de salida|Indicador GPS|Puntualidad|Parada de salida|Detalles de la salida|Salidas posteriores (0–5)|Solo el mismo destino|Hora programada|Mapa del vehículo|Aviso de GPS no disponible|Próximas salidas|Acceso en silla de ruedas|Viaje accesible en silla de ruedas|Cargando salidas|Los datos se actualizarán automáticamente|Faltan algunas salidas|Revisa los filtros|Sin resultados",
  it: "Titolo|Fermate|Linee|Direzione|Numero di partenze|Vista compatta|Mostra le previsioni in tempo reale|Mostra le corse soppresse|Mostra gli orari programmati|Icone dei mezzi|Colori delle linee|Considera il tempo a piedi|Tutte le direzioni|Fonti dei dati|Soppressa|In orario|Previsioni non disponibili|Scegli un sensore delle partenze|Aspetto|Previsioni|Altezza fissa|Includi le partenze di domani|Per oggi è tutto|Nessuna partenza corrispondente|Nessuna partenza corrispondente per oggi|Ultima partenza di oggi|Riquadro piccolo|Vista da aprire al tocco|Orario previsto|Stima|Veicolo|Posizione GPS non confermata|Posizione GPS|Nessuna partenza|Dati assenti|Vista|Tabellone delle partenze|Riquadro grande|Orario in evidenza|Automatico|Tempo rimanente|Ora di partenza|Indicatore GPS|Puntualità|Fermata di partenza|Dettagli della partenza|Partenze successive (0–5)|Solo stessa destinazione|Orario programmato|Mappa del veicolo|Avviso di GPS non disponibile|Prossime partenze|Accessibilità in sedia a rotelle|Corsa accessibile in sedia a rotelle|Caricamento delle partenze|I dati si aggiorneranno automaticamente|Mancano alcune partenze|Controlla i filtri|Nessun risultato",
  uk: "Заголовок|Зупинки|Маршрути|Напрямок|Кількість відправлень|Компактний вигляд|Показувати прогнози в реальному часі|Показувати скасовані рейси|Показувати час за розкладом|Значки транспорту|Кольори маршрутів|Урахувати час до зупинки|Усі напрямки|Джерела даних|Скасовано|Вчасно|Прогнози недоступні|Виберіть сенсор відправлень|Вигляд|Прогнози|Фіксована висота|Показувати й завтрашні відправлення|На сьогодні це все|Немає відповідних відправлень|На сьогодні немає відповідних відправлень|Останнє відправлення сьогодні|Мала плитка|Екран після натискання|За розкладом|Прогноз|Транспорт|Немає підтверджених даних GPS|Позиція GPS|Немає відправлень|Немає даних|Вигляд|Табло відправлень|Велика плитка|Основний час|Автоматично|Час до відправлення|Час відправлення|Індикатор GPS|Пунктуальність|Зупинка відправлення|Деталі відправлення|Кількість наступних рейсів (0–5)|Лише в тому самому напрямку|Час за розкладом|Мапа руху транспорту|Повідомлення про відсутність GPS|Наступні відправлення|Доступність для людей у кріслах колісних|Рейс доступний для людей у кріслах колісних|Завантаження відправлень|Дані оновляться автоматично|Деякі рейси недоступні|Перевірте фільтри|Немає збігів",
  ru: "Заголовок|Остановки|Маршруты|Направление|Число отправлений|Компактный вид|Показывать прогнозы в реальном времени|Показывать отменённые рейсы|Показывать время по расписанию|Значки транспорта|Цвета маршрутов|Учитывать время до остановки|Все направления|Источники данных|Отменён|Вовремя|Прогнозы недоступны|Выберите датчик отправлений|Внешний вид|Прогнозы|Фиксированная высота|Показывать и завтрашние отправления|На сегодня всё|Нет подходящих отправлений|Сегодня нет подходящих отправлений|Последнее отправление сегодня|Малая плитка|Экран при нажатии|По расписанию|Прогноз|Транспорт|Нет подтверждённых данных GPS|Позиция GPS|Нет отправлений|Нет данных|Вид|Табло отправлений|Большая плитка|Основное время|Автоматически|Время до отправления|Время отправления|Индикатор GPS|Пунктуальность|Остановка отправления|Подробности отправления|Количество следующих рейсов (0–5)|Только в том же направлении|Время по расписанию|Карта движения транспорта|Уведомление об отсутствии GPS|Следующие отправления|Доступность для пассажиров на колясках|Рейс доступен для пассажиров на инвалидных колясках|Загрузка отправлений|Данные обновятся автоматически|Часть рейсов недоступна|Проверьте фильтры|Нет совпадений",
};

const hints = {
  en: "Reduce the space between departures.|Show the type of vehicle on wider cards.|Colour each badge by line type.|Use live estimates when available.|Keep cancelled trips without a countdown.|Show the original time beside a changed departure.|Hide trips you cannot reach on foot in time.|Reserve space for the selected number of departures.|Continue the list with tomorrow’s trips after today’s last departure.|Mark departures with a confirmed vehicle position.|Show whether a trip is early, on time or delayed.|Shows the stop name and number above the destination.|Show only trips to the selected destination.|Keep the scheduled time when the estimate changes.|Show the map when the vehicle position is confirmed.|Show a message when this trip has no confirmed position.|Show a wheelchair symbol only when access is confirmed for this trip.",
  pl: "Zmniejsza odstępy między odjazdami.|Na szerszej karcie pokazuje rodzaj pojazdu.|Kolor numeru zależy od rodzaju linii.|Uwzględnia prognozy, gdy są dostępne.|Zostawia odwołane kursy bez odliczania.|Obok zmienionej godziny pokazuje przekreśloną godzinę z rozkładu.|Ukrywa kursy, na które nie zdążysz dojść.|Zachowuje miejsce na wybraną liczbę odjazdów.|Po ostatnim kursie kontynuuj listę odjazdami na jutro.|Oznacza kursy z potwierdzoną pozycją pojazdu.|Pokazuje, czy pojazd odjedzie wcześniej, punktualnie lub z opóźnieniem.|Pokazuje nazwę i numer przystanku nad kierunkiem jazdy.|Wyświetla tylko kursy do tej samej stacji lub pętli.|Pokazuje planowaną godzinę obok prognozy, gdy się różnią.|Wyświetla mapę po potwierdzeniu pozycji pojazdu.|Wyświetla komunikat, gdy nie można potwierdzić pozycji pojazdu.|Pokaż symbol wózka tylko przy kursach z potwierdzoną dostępnością.",
  de: "Verringert den Abstand zwischen den Abfahrten.|Zeigt auf breiteren Karten das Verkehrsmittel an.|Die Farbe kennzeichnet die Linienart.|Nutzt Echtzeitprognosen, wenn sie verfügbar sind.|Zeigt ausgefallene Fahrten ohne Countdown an.|Zeigt bei Änderungen auch die ursprüngliche Abfahrtszeit an.|Blendet Fahrten aus, die du zu Fuß nicht mehr erreichst.|Hält Platz für die gewählte Anzahl an Abfahrten frei.|Nach der letzten Fahrt heute folgen die Abfahrten von morgen.|Kennzeichnet Fahrten mit bestätigter Fahrzeugposition.|Zeigt an, ob das Fahrzeug früher, pünktlich oder später abfährt.|Zeigt den Namen und die Nummer der Haltestelle über dem Fahrtziel an.|Nur Fahrten zum gewählten Ziel anzeigen.|Bei Abweichungen auch die planmäßige Zeit anzeigen.|Die Karte anzeigen, wenn die Fahrzeugposition bestätigt ist.|Darauf hinweisen, wenn keine bestätigte Position vorliegt.|Zeigt das Rollstuhlsymbol nur bei bestätigter Barrierefreiheit für diese Fahrt.",
  es: "Reduce el espacio entre salidas.|Muestra el tipo de vehículo en tarjetas anchas.|El color indica el tipo de línea.|Usa las previsiones en tiempo real cuando estén disponibles.|Mantiene los viajes cancelados sin cuenta atrás.|Si cambia la hora, muestra también la hora prevista inicialmente.|Oculta las salidas a las que no llegarás a pie.|Reserva espacio para el número de salidas elegido.|Después de la última salida de hoy, muestra las de mañana.|Identifica las salidas con posición confirmada del vehículo.|Indica si el vehículo sale antes de tiempo, puntual o con retraso.|Muestra el nombre y el número de la parada encima del destino.|Muestra solo los viajes al mismo destino.|Muestra la hora programada si difiere de la estimada.|Muestra el mapa cuando se confirma la posición del vehículo.|Avisa si no hay una posición confirmada para este viaje.|Muestra el símbolo solo si se confirma el acceso en silla de ruedas para este viaje.",
  fr: "Réduit l’espace entre les départs.|Indique le mode de transport sur les cartes larges.|La couleur indique le type de ligne.|Utilise les prévisions en temps réel si elles sont disponibles.|Affiche les départs supprimés sans compte à rebours.|Si l’heure change, affiche aussi l’heure initialement prévue.|Masque les départs que vous ne pouvez plus rejoindre à pied.|Réserve la place pour le nombre de départs choisi.|Après le dernier départ du jour, afficher ceux de demain.|Signale les trajets dont la position du véhicule est confirmée.|Indique si le véhicule part en avance, à l’heure ou en retard.|Affiche le nom et le numéro de l’arrêt au-dessus de la destination.|Afficher uniquement les trajets vers la même destination.|Afficher aussi l’horaire prévu si l’estimation change.|Afficher la carte si la position du véhicule est confirmée.|Afficher un message si la position du véhicule reste inconnue.|Affiche le pictogramme uniquement si l’accès en fauteuil roulant est confirmé pour ce trajet.",
  it: "Riduce lo spazio tra le partenze.|Mostra il tipo di mezzo nelle schede più larghe.|Il colore indica il tipo di linea.|Usa le previsioni in tempo reale quando disponibili.|Mostra le corse soppresse senza conto alla rovescia.|Se l’orario cambia, mostra anche quello inizialmente previsto.|Nasconde le corse che non fai in tempo a raggiungere a piedi.|Riserva lo spazio per il numero di partenze scelto.|Dopo l’ultima corsa di oggi, mostra le partenze di domani.|Segnala le corse con posizione confermata del veicolo.|Indica se il veicolo parte in anticipo, in orario o in ritardo.|Mostra il nome e il numero della fermata sopra la destinazione.|Mostra solo le corse con la stessa destinazione.|Mostra anche l’orario programmato se la previsione cambia.|Mostra la mappa quando la posizione del veicolo è confermata.|Mostra un avviso se la posizione del veicolo non è confermata.|Mostra il simbolo solo se l’accesso in sedia a rotelle è confermato per questa corsa.",
  ru: "Уменьшает расстояние между строками.|Показывает вид транспорта на широких карточках.|Цвет номера зависит от типа маршрута.|Использует прогнозы в реальном времени, когда они доступны.|Показывает отменённые рейсы без обратного отсчёта.|При изменении времени показывает и время по расписанию.|Скрывает рейсы, на которые вы не успеете дойти пешком.|Оставляет место для выбранного числа отправлений.|После последнего рейса за сегодня показывать завтрашние рейсы.|Отмечает рейсы с подтверждённым местоположением транспорта.|Показывает, отправится ли транспорт раньше, вовремя или с опозданием.|Показывает название и номер остановки над направлением движения.|Показывает только рейсы до той же конечной остановки.|Показывает время по расписанию, если оно отличается от прогноза.|Показывает карту, когда местоположение транспорта подтверждено.|Сообщает, если нет подтверждённых данных о местоположении транспорта.|Показывать значок только при подтверждённой доступности рейса для пассажиров на инвалидных колясках.",
  uk: "Зменшує відстань між рядками.|Показує вид транспорту на широких картках.|Колір номера залежить від типу маршруту.|Використовує прогнози в реальному часі, коли вони доступні.|Показує скасовані рейси без зворотного відліку.|Якщо час зміниться, показує також час за розкладом.|Приховує рейси, на які ви не встигнете дійти пішки.|Залишає місце для вибраної кількості відправлень.|Після останнього рейсу сьогодні показувати завтрашні рейси.|Позначає рейси з підтвердженим місцеперебуванням транспорту.|Показує, чи транспорт вирушить раніше, вчасно або із запізненням.|Показує назву й номер зупинки над напрямком руху.|Показує лише рейси до тієї самої кінцевої зупинки.|Показує час за розкладом, якщо він відрізняється від прогнозу.|Показує мапу, коли місцеперебування транспорту підтверджено.|Повідомляє, якщо немає підтверджених даних про місцеперебування транспорту.|Показувати значок лише за підтвердженої доступності рейсу для людей у кріслах колісних.",
};

const switches = ["compact", "icons", "colors", "realtime", "show_cancelled", "show_plan", "walking", "fixed_height", "show_tomorrow", "show_gps", "tile_status", "tile_stop",
  "detail_direction", "detail_plan", "detail_map", "detail_no_gps", "detail_accessibility"];

function switchHints(hass) {
  const values = (hints[hass.language?.split("-")[0]] || hints.en).split("|");
  return Object.fromEntries(switches.map((name, i) => [name, values[i]]));
}

const fields = ["title", "stops", "entities", "direction", "limit", "compact", "realtime",
  "show_cancelled", "show_plan", "icons", "colors", "walking", "all", "credits", "cancelled",
  "onTime", "offline", "select", "appearance", "predictions", "fixed_height",
  "show_tomorrow", "finished", "noMatch", "noMatchToday", "lastToday",
  "tile", "navigation_path", "planned", "expected", "vehicle", "noPin", "gps", "noTrips", "noData",
  "display", "board", "large", "tile_time", "auto", "countdown", "clock", "show_gps", "tile_status", "tile_stop",
  "trip_details", "detail_count", "detail_direction", "detail_plan", "detail_map", "detail_no_gps", "next_trips", "detail_accessibility", "accessible",
  "loading", "automatic", "partial", "checkFilters", "noResults"];

const mapLabels = {
  en: "All vehicles on line|Selected trip|GPS data temporarily unavailable|Trip matched by schedule|GPS unavailable · Warsaw’s open data portal reports maintenance",
  pl: "Wszystkie pojazdy linii|Wybrany kurs|Dane GPS chwilowo niedostępne|Kurs dopasowany według rozkładu|Brak danych GPS · Warszawa informuje o pracach serwisowych na portalu danych",
  de: "Alle Fahrzeuge der Linie|Ausgewählte Fahrt|GPS-Daten vorübergehend nicht verfügbar|Fahrt anhand des Fahrplans zugeordnet|GPS nicht verfügbar · Das Datenportal der Stadt Warschau meldet Wartungsarbeiten",
  fr: "Tous les véhicules de la ligne|Trajet sélectionné|Données GPS temporairement indisponibles|Trajet identifié d’après les horaires|GPS indisponible · Le portail de données de Varsovie signale une maintenance",
  es: "Todos los vehículos de la línea|Viaje seleccionado|Datos GPS no disponibles temporalmente|Servicio identificado por el horario|GPS no disponible · El portal de datos de Varsovia informa de trabajos de mantenimiento",
  it: "Tutti i veicoli della linea|Corsa selezionata|Dati GPS temporaneamente non disponibili|Corsa identificata in base all’orario|GPS non disponibile · Il portale dei dati di Varsavia segnala lavori di manutenzione",
  uk: "Усі транспортні засоби лінії|Вибраний рейс|Дані GPS тимчасово недоступні|Рейс визначено за розкладом|Дані GPS недоступні · На порталі даних Варшави повідомляють про технічні роботи",
  ru: "Весь транспорт линии|Выбранный рейс|Данные GPS временно недоступны|Рейс определён по расписанию|Данные GPS недоступны · На портале данных Варшавы сообщают о технических работах",
};

function translate(hass) {
  const values = (labels[hass.language?.split("-")[0]] || labels.en).split("|");
  const [fleet, single, outage, bySchedule, maintenance] = (mapLabels[hass.language?.split("-")[0]] || mapLabels.en).split("|");
  return {fleet, single, outage, bySchedule, maintenance, ...Object.fromEntries(fields.map((key, index) => [key, values[index]]))};
}

function configured(config) {
  return config.entities ?? (config.entity ? [config.entity] : []);
}

export function sources(hass) {
  const result = [];
  for (const [id, state] of Object.entries(hass.states)) {
    const a = state.attributes;
    if (!id.startsWith("sensor.") || !a?.["Line, Number"] || !a["Stop, ID"] ||
        !a["Stop, Number"] || !("Upcoming, Departure Day" in a)) continue;
    const platform = hass.entities?.[id]?.platform;
    if (platform && platform !== "ztm_warsaw") continue;
    const stop = a["Stop, Transitous ID"] || a["Stop, ID"] + "/" + a["Stop, Number"];
    const name = [a["Stop, Name"] || a["Stop, ID"], poleLabel(a)].filter(Boolean).join(" ");
    result.push({ id, stop, name, line: a["Line, Number"], operator: a["Line, Operator"] });
  }
  return result.sort((a, b) => a.name.localeCompare(b.name) || String(a.line).localeCompare(String(b.line), undefined, { numeric: true }));
}

const editorStyles = `
  :host { display:block; container-type:inline-size; }
  .settings, .filters, .group { display:grid; gap:12px; grid-template-columns:minmax(0,1fr); }
  ha-form, details { min-width:0; }
  .group { gap:8px; padding-block-end:8px; }
  .settings ha-form[hidden] { display:none; }
  .group ha-form { min-height:44px; display:grid; align-items:center; }
  .groups { border-block:1px solid var(--divider-color,#aaa5); }
  details + details { border-top:1px solid var(--divider-color,#aaa5); }
  summary { display:flex; align-items:center; justify-content:space-between;
    font-weight:500; cursor:pointer; min-height:48px; }
  summary::-webkit-details-marker { display:none; }
  summary::after { content:""; width:7px; height:7px; margin-inline-end:12px;
    border:solid currentColor; border-width:0 2px 2px 0; transform:rotate(45deg); }
  details[open] summary::after { transform:rotate(225deg); }
  .credits, .providers, .credits a { display:flex; align-items:center; flex-wrap:wrap; }
  .credits { margin-block-start:-8px; color:var(--secondary-text-color); font-size:13px; line-height:1.4;
    justify-content:space-between; column-gap:12px; }
  .providers { column-gap:16px; }
  .credits a { min-height:44px; gap:4px; color:inherit; font-weight:500;
    text-decoration:none; border-radius:4px; }
  .credits ha-icon { --mdc-icon-size:14px; }
  .credits a:is(:hover,:focus-visible) { color:var(--primary-text-color);
    text-decoration:underline; text-underline-offset:3px; }
  .credits a:focus-visible { outline:2px solid var(--primary-color); outline-offset:2px; }
  @container (max-width:359px) {
    .credits { justify-content:center; }
    .source-label { display:none; }
    .providers { justify-content:center; }
  }
  @container (min-width:400px) {
    .filters:not(.single) { grid-template-columns:minmax(0,1fr) minmax(150px,34%); }
  }
`;

// Sections may already have an explicit height from the native Layout tab.
function tileRows(config) {
  const size = config.grid_options?.rows;
  if (typeof size === "number") return size >= 2 ? 2 : 1;
  return config.tile_size === "large" ? 2 : 1;
}

function displayMode(config) {
  if (!config.tile) return "board";
  return tileRows(config) === 2 ? "large" : "small";
}

function chooseDisplay(value, mode) {
  value.tile = mode !== "board";
  delete value.display;
  if (value.tile) value.tile_size = mode;
  else delete value.tile_size;
  if (!value.grid_options) return;
  const grid = { ...value.grid_options };
  if (value.tile) grid.rows = mode === "large" ? 2 : 1;
  else delete grid.rows;
  value.grid_options = grid;
}

function hiddenField(name, data) {
  if (name === "detail_direction") return data.detail_count === 0 || data.direction !== "*";
  if (name === "detail_no_gps") return !data.detail_map;
  if (name === "tile_stop") return data.display !== "large";
  if (name === "icons") return data.display === "small";
  if (["tile_time", "tile_status", "navigation_path"].includes(name)) return !data.tile;
  return data.tile && ["limit","title","fixed_height","compact","show_plan","show_cancelled"].includes(name);
}

class ZtmEditor extends HTMLElement {
  set hass(value) {
    this._hass = value;
    this.forms?.forEach(form => { form.hass = value; });
    if (!this.config || !this.isConnected) return;
    const items = sources(value);
    const directions = this.directions();
    const key = JSON.stringify([value.language, items, directions]);
    if (this.optionsKey !== key) this.draw(items, directions);
  }

  directions() {
    const values = new Set([this.config.direction]);
    for (const id of this.config.entities) {
      const attrs = this._hass.states[id]?.attributes || {};
      for (const [key, value] of Object.entries(attrs)) {
        if (key.endsWith(", Headsign") && value && value !== "No service") values.add(value);
      }
    }
    return [...values].filter(Boolean);
  }

  setConfig(config) {
    this.config = { ...defaults, ...config, entities: configured(config) };
    this.draw();
  }

  connectedCallback() { this.draw(); }

  build() {
    this.attachShadow({ mode: "open" });
    this.forms = new Map();
    const field = name => {
      // One native form per control lets the editor own spacing without
      // reaching into HA's shadow DOM. Keep controls mounted while typing.
      const form = element("ha-form", name);
      this.forms.set(name, form);
      form.addEventListener("value-changed", event => this.change(event, name));
      return form;
    };
    const settings = element("div", "settings");
    const filters = this.filters = element("div", "filters");
    filters.append(field("direction"), field("limit"));
    const groups = element("div", "groups");
    this.headings = new Map();
    for (const [name, keys] of [
      ["appearance", ["tile_time", "navigation_path", "tile_stop", "show_gps", "tile_status", "title", "compact", "fixed_height", "show_tomorrow", "icons", "colors"]],
      ["predictions", ["realtime", "show_cancelled", "show_plan", "walking"]],
      ["trip_details", ["detail_count", "detail_direction", "detail_plan", "detail_map", "detail_no_gps", "detail_accessibility"]],
    ]) {
      const section = element("details", name);
      const heading = element("summary", "");
      this.headings.set(name, heading);
      const body = element("div", "group");
      body.append(...keys.map(field));
      section.append(heading, body);
      groups.append(section);
    }
    this.credits = attribution();
    settings.append(field("display"), field("stops"), field("entities"), filters, groups, this.credits);
    this.shadowRoot.append(element("style", "", editorStyles), settings);
  }

  draw(items, directions) {
    if (!this.isConnected || !this.config || !this._hass) return;
    if (!this.forms) this.build();
    const t = translate(this._hass);
    const helpers = switchHints(this._hass);
    this.items = items ?? sources(this._hass);
    directions ??= this.directions();
    this.optionsKey = JSON.stringify([this._hass.language, this.items, directions]);
    const ids = this.config.entities;
    this.stops = [...new Set(this.items.filter(s => ids.includes(s.id)).map(s => s.stop))];
    const stops = new Map(this.items.map(s => [s.stop, s.name]));
    const lines = this.items.filter(s => !this.stops.length || this.stops.includes(s.stop));
    const select = (name, options, multiple) => ({ name, selector: { select: { options, multiple, mode: "dropdown" } } });
    this.headings.forEach((heading, name) => { heading.textContent = t[name]; });
    this.credits.ariaLabel = t.credits;
    this.credits.children[0].textContent = t.credits;
    const schema = [
      select("display", [{value:"board", label:t.board}, {value:"small", label:t.tile}, {value:"large", label:t.large}], false),
      select("tile_time", ["auto","countdown","clock"].map(value => ({ value, label:t[value] })), false),
      { name: "navigation_path", selector: { navigation: {} } },
      { name: "title", selector: { text: {} } },
      select("stops", [...stops].map(([value, label]) => ({ value, label })), true),
      select("entities", lines.map(s => ({ value: s.id, label: [s.line, this.stops.length === 1 ? "" : s.name, s.operator].filter(Boolean).join(", ") })), true),
      select("direction", [{value: "*", label: t.all}, ...directions.map(value => ({ value, label: value }))], false),
      { name: "limit", selector: { number: { min: 1, max: 20, step: 1, mode: "box" } } },
      { name:"detail_count", selector:{ number:{ min:0, max:5, step:1, mode:"box" } } },
      ...switches.map(name => ({ name, selector: { boolean: {} } })),
    ];
    const data = { ...this.config, display:displayMode(this.config), direction: this.config.direction || "*", stops: this.stops };
    this.filters.className = data.tile ? "filters single" : "filters";
    for (const field of schema) {
      const form = this.forms.get(field.name);
      form.hidden = hiddenField(field.name, data);
      form.hass = this._hass;
      form.computeLabel = item => t[item.name];
      form.computeHelper = item => helpers[item.name] || "";
      form.schema = [field];
      form.data = { [field.name]: data[field.name] };
    }
  }

  change(event, name) {
    event.stopPropagation();
    const next = event.detail.value[name];
    if (name === "detail_count" && (!Number.isInteger(next) || next < 0 || next > 5)) return;
    if (name === "limit" && (!Number.isInteger(next) || next < 1 || next > 20)) return;
    const { stops = [], ...value } = { ...this.config, stops: this.stops, [name]: next };
    value.type = this.config.type || "custom:ztm-warsaw-card";
    if (!value.direction || value.direction === "*") value.direction = "";
    delete value.entity;
    if (name === "display") chooseDisplay(value, next || "board");
    if (stops.length !== this.stops.length || stops.some(s => !this.stops.includes(s))) {
      value.entities = this.items.filter(item => stops.includes(item.stop) &&
        (!this.stops.includes(item.stop) || this.config.entities.includes(item.id))).map(item => item.id);
    }
    value.entities ??= [];
    if (value.entities.join() !== this.config.entities.join()) value.direction = "";
    this.setConfig(value);
    this.dispatchEvent(new CustomEvent("config-changed", {
      bubbles: true, composed: true, detail: { config: value },
    }));
  }
}

const warsaw = new Intl.DateTimeFormat("sv-SE", {
  timeZone: "Europe/Warsaw", year: "numeric", month: "2-digit", day: "2-digit",
  hour: "2-digit", minute: "2-digit", hourCycle: "h23",
});

// Compare calendar dates, not elapsed hours. A Warsaw day may last 23 or 25 hours.
function localDate(stamp) {
  return warsaw.format(stamp).slice(0, 10);
}

function tomorrowInWarsaw(now) {
  const date = new Date(localDate(now) + "T00:00Z");
  date.setUTCDate(date.getUTCDate() + 1);
  return date.toISOString().slice(0, 10);
}

function validPrediction(dep) {
  const planned = Date.parse(dep?.scheduled);
  if (!Number.isFinite(planned)) return false;
  // Keep cancellations even if the provider also supplied a bogus prediction.
  if (dep.cancelled || dep.estimated == null) return true;
  return Math.abs(Date.parse(dep.estimated) - planned) < 86400000;
}

// The legacy sensor supplies a timestamp for the first departure and Warsaw
// wall times for the next three. Anchor day labels to the first departure,
// even when HA hasn't refreshed the sensor yet at midnight.
function nextInstant(first, attributes, label, previous) {
  const instant = attributes[label + ", Departure Timestamp"];
  if (instant) return Date.parse(instant);
  const day = attributes[label + ", Departure Day"];
  const firstDay = attributes["Upcoming, Departure Day"];
  const time = attributes[label + ", Departure Time"];
  if (!/^([01]\d|2[0-3]):[0-5]\d$/.test(time)) return Number.NaN;
  if (!["today", "tomorrow"].includes(day) || !["today", "tomorrow"].includes(firstDay)) return Number.NaN;
  const delta = Number(day === "tomorrow") - Number(firstDay === "tomorrow");
  const date = localDate(first);
  const local = Date.parse(date + "T" + time + ":00Z") + delta * 86400000;
  // Match Warsaw's summer or winter offset. A skipped spring hour has no
  // match. Legacy rows must stay in chronological order across a fold.
  for (const offset of [2, 1]) {
    const candidate = local - offset * 3600000;
    if (candidate >= previous && warsaw.format(candidate) === new Date(local).toISOString().slice(0, 16).replace("T", " ")) {
      return candidate;
    }
  }
  return Number.NaN;
}

function predictionRow(entity, attrs, raw) {
  // Older board responses tagged a replacement estimate or cancellation inline.
  const dep = raw.prediction_source === "zbiorkom.live" ?
    {...raw, estimated:null, cancelled:false, zbiorkom:raw} : raw;
  const planned = Date.parse(dep.scheduled);
  const live = !dep.cancelled && dep.estimated != null;
  const at = live ? Date.parse(dep.estimated) : planned;
  return { entity, at, planned, live, trip:dep.trip ?? dep.gps?.trip ?? raw, gps:dep.gps, outage:dep.gps_unavailable === true,
    supplement:dep.zbiorkom,
    maintenance:dep.city_maintenance === true, accessible:dep.wheelchair === true,
    cancelled: dep.cancelled, headsign: dep.headsign,
    line: String(attrs["Line, Number"]) };
}

const pageLifetime = 120000;
const refreshInterval = 60000;

// A delay can increase between two board readings. Keep the last reported
// time only until a reading taken after it arrives, at most one poll.
function waitingForReading(row, page, now) {
  return row.live && row.at > row.planned && row.at > page.expires - pageLifetime &&
    now < row.at + refreshInterval;
}

function predictedRows(entity, attrs, page, options, now) {
  const rows = [];
  const walk = options.walking === false ? 0 : Number(attrs["Walking time, Minutes"] || 0);
  for (const raw of page.rows) {
    const row = effectiveDeparture(predictionRow(entity, attrs, raw));
    if (raw.heldUntil) row.held = true;
    if (!Number.isFinite(row.at) || !Number.isFinite(row.planned)) continue;
    if (row.at < now) {
      if (walk || !waitingForReading(row, page, now)) continue;
      row.pendingUntil = row.at + refreshInterval;
    } else if (row.cancelled ? options.show_cancelled === false : row.at < now + walk * 60000) continue;
    rows.push(row);
  }
  return rows;
}

function sensorRows(entity, sensor, now) {
  if (sensor.state === "unknown") return sensor.attributes?.["Upcoming, Headsign"] === "No service" ? [] : null;
  const first = Date.parse(sensor.state);
  const attrs = sensor.attributes;
  const line = String(attrs["Line, Number"] || "");
  if (!line || !Number.isFinite(first)) return null;
  const rows = [];
  let previous = first;
  for (const label of ["Upcoming", "Next 1", "Next 2", "Next 3"]) {
    const at = label === "Upcoming" ? first : nextInstant(first, attrs, label, previous);
    if (!Number.isFinite(at) || at < previous) continue;
    previous = at;
    if (at >= now) {
      rows.push({ entity, line, at, headsign: attrs[label + ", Headsign"] || "", ...(attrs[label + ", Wheelchair Accessible"] === true ? {accessible:true} : {}) });
    }
  }
  return rows;
}

// A remap keeps the entity ID. A routine change of departure time keeps the stop.
function sourceChanged(before, after) {
  if (before === after) return false;
  if (!before || !after || before.state === "unavailable" || after.state === "unavailable") return true;
  return ["Line, Number", "Stop, ID", "Stop, Number", "Stop, Name", "Stop, Latitude", "Stop, Longitude"]
    .some(key => before.attributes?.[key] !== after.attributes?.[key]);
}

// Evaluate service on the merged board. Only trust it when each scheduled
// sensor reaches tomorrow or explicitly runs out of rows before its cap.
function coversToday({state, attributes}, now, tomorrow) {
  if (state === "unknown") return attributes?.["Upcoming, Headsign"] === "No service";
  const first = Date.parse(state);
  if (localDate(first) === tomorrow) return true;
  if (first < now || localDate(first) !== localDate(now)) return false;
  let previous = first;
  const keys = Object.keys(attributes);
  for (const label of ["Next 1", "Next 2", "Next 3"]) {
    if (!keys.some(key => key.startsWith(label + ","))) {
      return attributes["Upcoming, Departure Day"] === "today" && ("Upcoming, Route ID" in attributes || attributes["Timetable, Provider"] === "Transitous");
    }
    const at = nextInstant(first, attributes, label, previous);
    if (!Number.isFinite(at) || at < previous) return false;
    if (localDate(at) === tomorrow) return true;
    previous = at;
  }
  return false;
}

function mergedRows(entity, sensor, scheduled, page, options, now) {
  if (options.realtime === false || !Number.isFinite(page?.expires) || page.expires <= now || !page.rows.length) return scheduled;
  // Match before filtering so an early or cancelled trip cannot reappear as scheduled.
  const rows = page.rows.flatMap(raw => {
    if (!raw.heldUntil || now < raw.heldUntil) return [raw];
    return raw.fallback ? [raw.fallback] : [];
  });
  const live = predictedRows(entity, sensor.attributes, {...page, rows}, options, now);
  const remaining = [...scheduled];
  for (const dep of rows) {
    const planned = Date.parse(dep.scheduled);
    const index = remaining.findIndex(row => row.at === planned && row.headsign === dep.headsign);
    if (index >= 0) remaining.splice(index, 1);
  }
  return live.concat(remaining);
}

export function board(states, entities, limit, now, options = {}, pages = new Map()) {
  const rows = [];
  let unavailable = false;
  for (const entity of new Set(entities)) {
    const sensor = states[entity];
    if (!sensor || sensor.state === "unavailable") {
      unavailable = true;
      continue;
    }
    if (sensor.attributes?.["Timetable, Stale"]) unavailable = true;
    const scheduled = sensorRows(entity, sensor, now);
    if (!scheduled) unavailable = true;
    rows.push(...mergedRows(entity, sensor, scheduled ?? [], pages.get(entity), options, now));
  }
  // A live page can span several days when a line pauses for a holiday.
  // Limit the merged, effective times before applying the user's row count.
  const lastDay = tomorrowInWarsaw(now);
  const visible = rows.filter(r => localDate(r.at) <= lastDay &&
    (!options.direction || r.headsign === options.direction));
  visible.sort((a, b) => a.at - b.at);
  return { rows: visible.slice(0, limit), unavailable };
}

function element(tag, className, value) {
  const node = document.createElement(tag);
  node.className = className;
  if (value !== undefined) node.textContent = value;
  return node;
}

function sourceLabel(language) {
  return language?.startsWith("pl") ? "Dane: zbiorkom.live" : "Data: zbiorkom.live";
}

function externalLink(label, url, className = "") {
  const link = element("a", className, label);
  link.href = url;
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  const icon = element("ha-icon", "");
  icon.icon = "mdi:open-in-new";
  icon.ariaHidden = "true";
  link.append(icon);
  return link;
}

function attribution() {
  const credits = element("nav", "credits");
  const links = element("span", "providers");
  credits.append(element("span", "source-label"), links);
  for (const [name, url] of [["Transitous", "https://transitous.org/sources/"], ["© OpenStreetMap", "https://www.openstreetmap.org/copyright"]]) {
    links.append(externalLink(name, url));
  }
  return credits;
}

const modeCodes = new Map([
  ["TRAM", "T"], ["SUBWAY", "M"], ["SUBURBAN", "S"],
  ["REGIONAL_RAIL", "R"], ["REGIONAL_FAST_RAIL", "R"], ["LONG_DISTANCE", "R"],
  ["HIGHSPEED_RAIL", "R"], ["RAIL", "R"], ["NIGHT_RAIL", "R"],
]);

function legacyLineCode(line) {
  if (line === "WKD") return line;
  if (/^R/i.test(line) && !/^RE?\d{1,3}$/i.test(line)) return "default";
  if (/^\d{1,2}$/.test(line)) return "T";
  if (/^\d{3}$/.test(line) && !"45789".includes(line[0])) return "default";
  return line[0].toUpperCase();
}

function lineCode(line, mode) {
  const code = modeCodes.get(mode);
  if (code) return line === "WKD" && ["S", "R"].includes(code) ? "WKD" : code;
  if (mode === "BUS" && (/^\d{1,2}$/.test(line) || /^[MSTR]/i.test(line) || line === "WKD")) return "default";
  return legacyLineCode(line);
}

let formatters = {};

function durationText(minutes, language) {
  const format = (value, unit) => {
    if (formatters.language !== language) formatters = { language };
    formatters[unit] ??= new Intl.NumberFormat(language, { style: "unit", unit });
    return formatters[unit].format(value);
  };
  if (minutes < 60) return format(minutes, "minute");
  const hours = format(Math.floor(minutes / 60), "hour");
  return minutes % 60 ? hours + " " + format(minutes % 60, "minute") : hours;
}

// Keep seconds for sorting and expiry, but use one minute of precision in
// every clock, including an early observation in the preceding minute.
function displayTime(row) {
  return row.live && Math.abs(row.at - row.planned) < 60000 ? row.planned : row.at;
}

function punctuality(row, t) {
  const start = scheduledStart(row);
  return row.zbiorkom && Number.isFinite(start) && start > Date.now() ? t.expected + " · " + t.onTime : t.onTime;
}

function deviation(row, language, t) {
  // Compare the same minutes as the two clocks, even across midnight.
  const minutes = Math.floor(displayTime(row) / 60000) - Math.floor(row.planned / 60000);
  if (minutes === 0) {
    const dot = element("span", "on-time");
    dot.role = "img";
    dot.title = dot.ariaLabel = punctuality(row, t);
    if (dot.title !== t.onTime) {
      dot.style.background = "transparent";
      dot.style.border = "1px solid currentColor";
    }
    return dot;
  }
  const label = durationText(Math.abs(minutes), language);
  const late = minutes > 0;
  return element("small", late ? "late" : "early", (late ? "+" : "-") + label);
}

function tomorrowLabel(language) {
  if (formatters.language !== language) formatters = { language };
  if (!formatters.tomorrow) {
    const day = new Intl.RelativeTimeFormat(language, { numeric: "auto" }).format(1, "day");
    formatters.tomorrow = day[0].toLocaleUpperCase(language) + day.slice(1);
  }
  return formatters.tomorrow;
}

function minutesUntil(at, now) {
  return Math.max(0, Math.ceil((at - now) / 60000));
}

function departureTime(row, now, language, showPlan, t, config = {}) {
  const { planned, live, cancelled } = row;
  const at = displayTime(row);
  const minutes = minutesUntil(at, now);
  const tomorrow = localDate(at) > localDate(now);
  const label = tomorrow ? tomorrowLabel(language) : "";
  const showDay = tomorrow && minutes >= 60;
  const primary = showDay ? label : durationText(minutes, language);
  const trip = element("span", "trip");
  const times = element("small", "detail");
  const clock = stamp => warsaw.format(stamp).slice(-5);
  if (live) times.append(deviation(row, language, t));
  if (showPlan && live && clock(at) !== clock(planned)) {
    times.append(element("s", tomorrow ? "planned-next-day" : "", clock(planned)));
  }
  if (tomorrow && (!showDay || cancelled)) times.append(element("span", "day", label));
  times.append(element(cancelled ? "s" : "span", "clock", clock(at)), ...accessIcon(row, config, t));
  const heading = cancelled ? element("span", "cancelled", t.cancelled) : element("span", "ztm-time", primary);
  trip.append(heading, times);
  return trip;
}

const styles = `
    :host { display:block; container-type:inline-size; }
    .ztm-line { position:relative; }
    .ztm-line .gps {
      position:absolute; inset-inline-end:-5px; bottom:-5px; display:inline-flex; align-items:center;
      justify-content:center; width:15px; height:15px; --mdc-icon-size:12px;
      border-radius:50%; color:var(--primary-text-color); background:var(--ha-card-background,var(--card-background-color,#fff));
      box-shadow:0 0 0 1px var(--ha-card-background,var(--card-background-color,#fff));
    }
    .details { box-sizing:border-box; min-width:min(420px,68vw); max-width:100%; padding-bottom:12px; display:grid; gap:16px;
      grid-template-columns:minmax(0,1fr); font-variant-numeric:tabular-nums; overflow-wrap:anywhere; }
    .stop, .no-pin, .punctual, .next-item, .vehicle-field, .change { display:flex; align-items:center; gap:8px; }
    .stop { font-size:18px; font-weight:550; line-height:1.35; }
    .row-access { flex:none; color:var(--secondary-text-color); --mdc-icon-size:16px; }
    .stop .wheelchair { margin-inline-start:auto; color:var(--primary-color); }
    .stop ha-icon, .no-pin ha-icon { color:var(--secondary-text-color); --mdc-icon-size:22px; flex:none; }
    .detail-timing, .next-times, .vehicle-info { display:flex; align-items:center; flex-wrap:wrap; gap:10px 14px; }
    .detail-timing { padding:14px 16px; border-radius:14px; background:var(--secondary-background-color); }
    .main-clock { display:grid; gap:3px; font-size:14px; color:var(--secondary-text-color); }
    .main-clock strong { font-size:28px; font-weight:600; color:var(--primary-text-color); line-height:1.15; }
    .remaining { margin-inline-start:auto; font-size:21px; font-weight:550; }
    .punctual { padding:5px 10px; border-radius:20px; font-size:14px; font-weight:500; gap:5px;
      background:color-mix(in srgb,var(--success-color,#168052) 13%,transparent); }
    .punctual ha-icon { color:var(--success-color,#168052); --mdc-icon-size:17px; }
    .change { flex-wrap:wrap; color:var(--secondary-text-color); font-size:14px; }
    .details .late, .details .early { font-size:14px; line-height:22px; }
    .details .cancelled { white-space:normal; }
    .next-label { font-size:15px; font-weight:500; margin-bottom:9px; }
    .next-times { gap:8px; }
    .next-item { font-size:16px; line-height:1.4; flex-wrap:wrap; }
    .next-item strong { font-weight:550; }
    .next-times .next-item { border-radius:10px; padding:7px 12px; background:var(--secondary-background-color); }
    .next-routes .next-item { padding-block:6px; border-top:1px solid var(--divider-color,#8883); }
    .next-name { flex:1 1 8em; min-width:0; }
    .vehicle-info, .no-pin { padding-top:14px; border-top:1px solid var(--divider-color,#8883);
      font-size:15px; color:var(--secondary-text-color); }
    .fleet-toggle { box-sizing:border-box; display:block; min-height:44px; width:100%; min-width:0;
      padding:8px 12px; border:0; border-radius:12px; background:var(--secondary-background-color,#8881);
      color:var(--primary-color); cursor:pointer; font:inherit; font-size:13px; font-weight:500;
      line-height:1.35; overflow-wrap:anywhere; }
    .map-panel { display:grid; grid-template-columns:minmax(0,1fr); gap:12px; width:100%; min-width:0; }
    .vehicle-info { justify-content:space-between; }
    .vehicle-field { flex-wrap:wrap; }
    .map-meta { display:flex; flex-wrap:wrap; align-items:center; gap:4px 10px; min-width:0;
      font-size:12px; font-weight:400; line-height:1.35; color:var(--secondary-text-color); overflow-wrap:anywhere; }
    .vehicle-info .map-meta { flex:0 0 100%; }
    .provider-link { display:inline-flex; align-items:center; gap:4px; min-height:28px; min-width:0;
      color:inherit; font-weight:500; text-decoration:none; border-radius:4px; }
    .provider-link ha-icon { flex:none; --mdc-icon-size:14px; }
    .provider-link:is(:hover,:focus-visible,:active) { color:var(--primary-color); }
    .provider-link:focus-visible { outline:2px solid currentColor; outline-offset:2px; }
    .vehicle-field strong { color:var(--primary-text-color); font-size:16px; font-weight:550; }
    .no-pin { border:0; border-radius:12px; line-height:1.4; gap:10px; padding:12px 14px;
      background:var(--secondary-background-color,#8881); }
    @media (max-width:500px) {
      .detail-timing { display:grid; grid-template-columns:minmax(0,auto) minmax(0,1fr);
        justify-items:end; gap:4px 10px; padding:12px; }
      .main-clock { grid-row:1/3; justify-self:start; }
      .remaining { grid-area:1/2; font-size:19px; }
      .change, .punctual { grid-column:2; justify-content:flex-end; }
      .change { gap:3px 6px; }
      .punctual { padding:4px 8px; }
    }
    .map-slot { box-sizing:border-box; position:relative; display:block; width:100%; min-width:0; max-width:100%;
      aspect-ratio:16/9; border-radius:14px; overflow:hidden; isolation:isolate;
      background:var(--secondary-background-color); --ha-card-border-width:0px; --ha-card-border-radius:0px; }
    .map-slot > * { position:absolute; inset:0; display:block; width:100%; height:100%; min-width:0;
      max-width:100%; transition:opacity 140ms ease-out; }
    .map-slot[data-loading] > * { opacity:0; pointer-events:none; }
    .map-slot[data-loading]::before { content:""; position:absolute; inset:0; margin:auto; width:22px; height:22px;
      border-radius:50%; border:2px solid var(--divider-color); border-top-color:var(--primary-color);
      animation:loading 1s linear infinite; }
    @keyframes loading { to { transform:rotate(360deg); } }
    @media (prefers-reduced-motion:reduce) {
      .map-slot[data-loading]::before { animation:none; }
      .map-slot > * { transition:none; }
    }
    ha-card .card-content.tile { padding:0; }
    .board-source { font-size:12px; margin-inline-start:10px; }
    .fixed:has(+ .board-source) { height:max(48px, calc(var(--ztm-row) * var(--ztm-slots) - 16px)); }
    ha-card .card-content.single-credit { padding-block:0; }
    .card-content .board-source { display:flex; width:fit-content; font-size:11px; min-height:16px; line-height:16px; }
    .tile-button {
      --tile-row:var(--row-height,var(--ha-section-grid-row-height,56px));
      box-sizing:border-box; width:100%; height:calc(var(--tile-row) - 2px);
      display:grid; align-content:center; align-items:center;
      grid-template-columns:auto minmax(0,1fr) auto; gap:1px 9px;
      padding:0 12px; background:transparent; color:inherit; border:0;
      font:inherit; font-variant-numeric:tabular-nums; text-align:start; cursor:pointer;
    }
    .tile-button:disabled { cursor:default; }
    .tile-button:focus-visible { outline:2px solid var(--primary-color); outline-offset:-3px; border-radius:12px; }
    .tile-button .ztm-line { grid-area:1/1/3/2; display:inline-flex; align-items:center; justify-content:center;
      font-size:13px; padding:4px 5px; min-width:1.9em; border-radius:8px; gap:4px; }
    .tile-heading { display:flex; grid-area:1/2; gap:5px; align-items:center; min-width:0; }
    .tile-button .ztm-direction { font-size:14px; font-weight:550; flex:0 1 auto; }
    .tile-time { grid-area:1/3/3/4; justify-self:end; font-size:17px; font-weight:600; letter-spacing:-.3px; }
    .tile-meta { grid-area:2/2; display:flex; align-items:center; min-width:0; gap:5px; font-size:12px;
      line-height:17px; color:var(--secondary-text-color); }
    .tile-meta, .tile-time, .tile-meta > span { white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
    .tile-meta .early, .tile-meta .late { font-size:11px; padding-inline:4px; flex:none; }
    .tile-button.empty:not(.large) .tile-heading, .tile-button.empty:not(.large) .tile-meta { grid-column-end:4; }
    .tile-button.large {
      height:calc(2 * var(--tile-row) + var(--row-gap,var(--ha-section-grid-row-gap,8px)) - 2px);
      grid-template-columns:auto minmax(0,1fr); grid-template-rows:25px minmax(0,1fr) 30px;
      padding:10px 14px; gap:2px 11px;
    }
    .large .ztm-line { grid-area:1/1; font-size:14px; padding:3px 7px; line-height:19px; border-radius:7px; }
    .large .ztm-line .gps { bottom:-3px; inset-inline-end:-7px; }
    .large .ztm-line .tile-icon { display:inline-flex; --mdc-icon-size:16px; width:16px; height:16px; }
    .tile-origin { grid-area:1/2; display:flex; gap:5px; align-items:center; justify-content:flex-end;
      color:var(--secondary-text-color); font-size:12px; min-width:0; }
    .origin-name { white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
    .origin-code { flex:none; padding:1px 5px; line-height:16px; border-radius:5px; font-size:11px;
      background:var(--divider-color,#8883); font-weight:550; }
    .large .tile-heading { grid-area:2/1/3/3; }
    .tile-button.large .ztm-direction { display:-webkit-box; -webkit-box-orient:vertical; -webkit-line-clamp:2;
      white-space:normal; overflow-wrap:anywhere; max-height:2.3em; font-size:16px; line-height:1.15;
      font-weight:600; letter-spacing:-.15px; text-wrap:pretty; }
    .large .tile-bottom { grid-area:3/1/4/3; display:flex; justify-content:space-between; gap:5px; align-items:center; }
    .large .tile-time { font-size:26px; letter-spacing:-.6px; line-height:1.12; flex:none; }
    .large .tile-unit { font-size:15px; letter-spacing:0; font-weight:500; }
    .large .tile-time.long { font-size:20px; }
    .large .tile-meta { font-size:14px; gap:6px; justify-content:flex-end; flex-wrap:wrap; row-gap:1px; line-height:15px; }
    .large .tile-meta .early, .large .tile-meta .late { font-size:12px; }
    .tile-button.large.empty .tile-meta { grid-area:3/1/4/3; justify-content:flex-start; }
    @container (max-width:235px) {
      .tile-button { padding-inline:8px; column-gap:6px; }
      .tile-button.large { padding-inline:12px; }
      .large .tile-time { font-size:24px; }
      .large .tile-time.long { font-size:17px; }
      .large .tile-meta { font-size:13px; }
      .tile-button:not(.large) .tile-time.long { font-size:13px; }
    }
    @container (max-width:209px) {
      .tile-button.large .ztm-direction { font-size:15px; }
      .large .tile-origin { font-size:11px; }
      .large .tile-unit { font-size:13px; }
      .tile-button.large { padding-inline:10px; column-gap:9px; }
      .tile-button:not(.large) .tile-heading { grid-column-end:4; }
      .tile-button:not(.large) .tile-time { grid-area:2/3; font-size:13px; }
      .tile-button:not(.large) .tile-meta { gap:3px; }
      .large .tile-meta { gap:3px; }
      .large .ztm-line .tile-icon { display:none; }
    }
    @container (max-width:185px) {
      .tile-button:not(.large) .tile-meta .early, .tile-button:not(.large) .tile-meta .late {
        font-size:10px; padding-inline:2px;
      }
      .tile-button:not(.large) .tile-time.long { font-size:12px; }
      .large .tile-time.long { font-size:14px; }
      .large .tile-meta { font-size:12px; }
      .large .tile-meta .early, .large .tile-meta .late { font-size:11px; }
    }
    ha-card .card-content { padding:4px 16px; }
    .ztm-entry {
      display:flex; gap:12px; align-items:center; width:100%;
      padding:11px 0; min-height:48px; border:0; background:transparent;
      color:inherit; font:inherit; text-align:start; cursor:pointer;
      font-variant-numeric:tabular-nums;
    }
    .fixed {
      position:relative;
      --ztm-row:68px;
      display:flex; flex-direction:column; height:calc(var(--ztm-row) * var(--ztm-slots));
      overflow:auto;
    }
    .compact .fixed { --ztm-row:56px; }
    .fixed .ztm-entry { flex:0 1 var(--ztm-row); box-sizing:border-box; padding-block:0; align-content:center; }
    .state, .day-end, .skeleton { flex:1; min-height:0; }
    .state, .day-end:not(.short) {
      display:flex; flex-direction:column; align-items:center; justify-content:center;
      gap:6px; min-height:112px; text-align:center; font-size:16px; font-weight:550; line-height:1.35;
    }
    .state-icon, .day-end ha-icon { flex:none; color:var(--secondary-text-color); }
    .state .state-icon, .day-end:not(.short) ha-icon, .empty > .state-icon {
      display:grid; place-items:center; width:44px; height:44px; --mdc-icon-size:24px;
      border-radius:50%; margin-bottom:5px; background:var(--secondary-background-color,#8882);
    }
    .day-end:not(.short) ha-icon { color:var(--primary-color); }
    .state-title, .state-hint { overflow-wrap:anywhere; }
    .state-hint { color:var(--secondary-text-color); font-weight:400; font-size:14px; }
    .fixed .state, .fixed .day-end { min-height:0; }
    .state.compact-state, .warning {
      display:flex; flex-direction:row; align-items:center; justify-content:center; gap:7px;
      font-size:14px; line-height:1.3; min-height:0;
    }
    .compact-state .state-hint { display:none; }
    .compact-state .state-icon { margin:0; width:30px; height:30px; --mdc-icon-size:18px; }
    .warning { color:var(--secondary-text-color); font-size:13px; padding-block:4px;
      flex:none; text-align:center; overflow-wrap:anywhere; }
    .warning .state-icon, .tile-meta .state-icon { width:16px; height:16px; --mdc-icon-size:16px; }
    .warning + .ztm-entry { border-top:1px solid var(--divider-color,#aaa5); }
    .warning.inline { position:absolute; inset-inline-start:0; top:0; height:var(--ztm-row); padding:0; }
    .warning.inline span { position:absolute; width:1px; height:1px; overflow:hidden; clip-path:inset(50%); }
    .warning.inline + .ztm-entry { border-top:0; padding-inline-start:22px; }
    .skeleton { display:flex; flex-direction:column; }
    .skeleton-row { display:flex; align-items:center; gap:12px; min-height:48px; flex:1; }
    .skeleton-row + .skeleton-row { border-top:1px solid var(--divider-color,#aaa5); }
    .skeleton-row span { background:var(--secondary-text-color,#888); opacity:.15; border-radius:6px; }
    .ghost-line { width:44px; height:28px; }
    .ghost-route { width:34%; height:12px; }
    .skeleton-row:nth-child(even) .ghost-route { width:46%; }
    .ghost-time { width:16%; max-width:76px; height:16px; margin-inline-start:auto; }
    .tile-button.empty .skeleton { grid-area:1/1/-1/-1; }
    .tile-button.empty:not(.large) .skeleton { grid-area:1/1/3/4; }
    .tile-button.empty .skeleton-row { gap:8px; }
    .tile-button.empty.large .skeleton-row { flex-direction:column; align-items:start; gap:12px; }
    .tile-button.empty.large .ghost-route { width:70%; }
    .tile-button.empty.large .ghost-time { margin:0; width:42%; height:20px; }
    .tile-button.empty > .state-icon { grid-area:1/1/3/2; width:32px; height:32px; margin:0; --mdc-icon-size:19px; }
    .tile-button.empty.large > .state-icon { grid-area:1/1; width:26px; height:26px; --mdc-icon-size:17px; }
    .tile-button.empty .tile-meta { flex-wrap:nowrap; }
    .tile-button.empty .state-detail { display:block; min-width:0; }
    .tile-button.empty.large .tile-meta { font-size:13px; }
    .tile-button.empty.large .state-detail { display:-webkit-box; -webkit-box-orient:vertical;
      -webkit-line-clamp:2; white-space:normal; overflow-wrap:anywhere; }
    .tile-button.empty .tile-heading .state-icon { width:14px; height:14px; --mdc-icon-size:14px; }
    .tile-button.empty .ztm-direction { white-space:normal; overflow-wrap:anywhere;
      display:-webkit-box; -webkit-box-orient:vertical; -webkit-line-clamp:2; }
    .tile-button.empty:not(.large) .ztm-direction { font-size:13px; line-height:16px; }
    .tile-button.empty:not(.large) .tile-meta:empty { display:none; }
    .tile-button.empty:not(.large) .tile-meta { gap:4px; }
    .tile-button.empty:not(.large) .tile-meta .state-icon { width:14px; height:14px; --mdc-icon-size:14px; }
    .ztm-entry + .day-end { border-top:1px solid var(--divider-color,#aaa5); }
    .next-trip { display:flex; align-items:center; gap:7px; max-width:100%;
      color:var(--secondary-text-color); font-size:14px; font-weight:400;
      white-space:nowrap; font-variant-numeric:tabular-nums; }
    .next-trip .ztm-line { font-size:12px; min-width:1.9em; border-radius:5px; padding:2px 5px; }
    .next-trip .destination, .last-today { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
    .last-route { flex:1; min-width:0; }
    .last-route .ztm-direction { display:block; }
    .last-today { display:block; font-size:12px; color:var(--secondary-text-color); font-weight:400; }
    .day-end.short .next-trip { font-size:12px; gap:5px; }
    .next-clock { border-inline-start:1px solid var(--divider-color,#aaa5); padding-inline-start:7px; }
    .day-end.short { min-height:48px; display:grid; grid-template-columns:auto minmax(0,auto);
      align-content:center; gap:0 10px; text-align:start; font-size:14px; }
    .day-end.short > span { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
    .day-end.short ha-icon { grid-row:1 / 3; --mdc-icon-size:21px; }
    .fixed .ztm-entry:focus-visible { outline-offset:-2px; }
    .ztm-entry:focus-visible { outline:2px solid var(--primary-color); outline-offset:2px; }
    .ztm-entry + .ztm-entry { border-top:1px solid var(--divider-color,#aaa5); }
    .ztm-icon { flex:none; width:21px; height:21px; color:var(--secondary-text-color); --mdc-icon-size:21px; }
    .ztm-line {
      flex:none; min-width:2.2em; text-align:center; font-size:15px;
      font-weight:700; line-height:1.4; padding:4px 6px; border-radius:7px;
      color:white; background:#555;
    }
    .trip { display:grid; gap:2px; justify-items:end; flex:none; text-align:end; }
    .ztm-direction, .ztm-time, .cancelled {
      overflow:hidden; text-overflow:ellipsis; white-space:nowrap; line-height:1.3;
    }
    .ztm-direction { flex:1; min-width:0; font-size:16px; font-weight:500; }
    .ztm-time { font-size:19px; font-weight:600; }
    .detail { display:flex; align-items:center; gap:7px; white-space:nowrap;
      color:var(--secondary-text-color,#777); font-size:13px; line-height:19px; }
    .detail s { text-decoration-thickness:1px; }
    .clock { font-weight:500; }
    .on-time { width:7px; height:7px; flex:none; border-radius:50%;
      background:var(--success-color,#168052); }
    .early, .late { border-radius:5px; padding-inline:5px; font-weight:500; font-size:12px;
      background:color-mix(in srgb,currentColor 11%,transparent); }
    .late, .cancelled { color:color-mix(in srgb,var(--error-color,#b52727) 62%,var(--primary-text-color)); }
    .early { color:color-mix(in srgb,var(--warning-color,#b86900) 62%,var(--primary-text-color)); }
    .cancelled { font-size:14px; font-weight:500; }
    .compact .ztm-entry { gap:8px; }
    .compact .departures:not(.fixed) .ztm-entry { padding-block:5px; }
    .compact .trip { gap:0; }
    .compact .ztm-direction { font-size:15px; }
    h2 { font-size:var(--ha-card-header-font-size,1.4rem); margin:10px 0 2px; font-weight:400;
      white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
    @container (max-width:359px) {
      ha-card .card-content { padding-inline:10px; }
      .ztm-entry { gap:8px; }
      .ztm-time { font-size:17px; }
      .detail { gap:4px; }
    }
    @container (max-width:299px) {
      .detail s:not(:last-child) { display:none; }
      .ztm-line { padding-inline:3px; font-size:13px; }
      .ztm-direction { font-size:14px; }
    }
    @container (max-width:419px) {
      .ztm-icon { display:none; }
      .detail .planned-next-day { display:none; }
      .ztm-entry { display:grid; grid-template-columns:auto minmax(0,1fr) auto; row-gap:0; }
      .trip { display:contents; }
      .ztm-line { grid-row:1 / 3; }
      .ztm-time, .cancelled { grid-area:1 / 3; justify-self:end; }
      .ztm-direction { grid-area:1 / 2; }
      .last-route { display:contents; }
      .last > .ztm-line { grid-row:1; padding-block:1px; }
      .last-today { grid-area:2 / 1 / 3 / 3; }
      .last .detail { grid-column:3; }
      .detail { grid-area:2 / 2 / 3 / 4; justify-self:end; }
    }
    @container (max-width:279px) {
      .ztm-time, .cancelled { font-size:14px; }
      .detail, .early, .late { font-size:11px; }
      .detail { gap:3px; }
    }
  `;

// HA recreates a card on each preview edit. Share only fresh results for the
// same authenticated connection, user and unchanged sensor state in this tab.
const snapshots = new WeakMap();

function snapshot(hass, entity) {
  const state = hass.states[entity];
  if (!state || !hass.connection || !hass.user?.id || state.state === "unavailable") return {};
  const current = snapshots.get(state);
  if (current?.connection === hass.connection && current.user === hass.user.id && current.entity === entity) {
    return current;
  }
  const slot = { connection: hass.connection, user: hass.user.id, entity };
  snapshots.set(state, slot);
  return slot;
}

function warningKey(row) {
  return JSON.stringify([row.trip, row.headsign, Date.parse(row.scheduled)]);
}

function needsProtection(row) {
  const update = row.estimated == null && !row.cancelled ? row.zbiorkom : row;
  return update?.cancelled === true || Date.parse(update?.estimated) > Date.parse(row.scheduled);
}

// A timetable alone cannot retract a cancellation or shorten a confirmed delay.
// Keep the original deadline even when multiple partial responses arrive.
function protectWarnings(previous, current, now) {
  if (!previous || previous.expires <= now) return current;
  const prior = new Map();
  for (const row of previous.rows) {
    const heldUntil = row.heldUntil ?? previous.expires;
    if (row.trip && heldUntil > now && needsProtection(row)) {
      prior.set(warningKey(row), {...row, heldUntil, gps:undefined});
    }
  }
  if (!prior.size) return current;
  const rows = (current?.rows ?? []).map(row => {
    const key = warningKey(row);
    const old = prior.get(key);
    prior.delete(key);
    if (!old || row.cancelled || row.estimated != null || row.zbiorkom?.cancelled || row.zbiorkom?.estimated) return row;
    return {...old, fallback:row, gps:row.gps};
  });
  rows.push(...prior.values());
  if (!rows.some(row => row.heldUntil)) return current;
  return {rows, expires:current?.expires ?? previous.expires, partial:true};
}

async function requestPage(hass, entity, slot) {
  const page = await hass.callWS({ type: "ztm_warsaw/board", entity_id: entity });
  if (!Array.isArray(page?.rows) || !Number.isFinite(page.age) || page.age < 0) {
    throw new TypeError("Invalid departure page");
  }
  const rows = page.rows.filter(validPrediction);
  const result = {
    rows, expires: Date.now() + pageLifetime - page.age * 1000,
    partial: page.forecast_unavailable === true || rows.length !== page.rows.length,
  };
  const guarded = protectWarnings(slot.page, result, Date.now());
  if (!result.partial || guarded !== result) slot.page = guarded;
  return guarded;
}

function freshPage(slot) {
  return slot.page?.expires > Date.now() + refreshInterval ? slot.page : undefined;
}

async function loadPage(hass, entity) {
  const slot = snapshot(hass, entity);
  const cached = freshPage(slot);
  if (cached) return cached;
  if (slot.page?.expires <= Date.now()) slot.page = undefined;
  slot.pending ??= requestPage(hass, entity, slot).finally(() => { slot.pending = undefined; });
  return slot.pending;
}

// Avoid detaching unchanged buttons, including the one with keyboard focus.
function reconcile(parent, nodes) {
  for (const child of Array.from(parent.children)) {
    if (!nodes.includes(child)) child.remove();
  }
  for (const [index, node] of nodes.entries()) {
    if (parent.children[index] !== node) parent.insertBefore(node, parent.children[index] ?? null);
  }
}

function setText(node, value) {
  if (node.textContent !== value) node.textContent = value;
}

// Transitous uses the service day and an extended Warsaw clock, e.g. 24:45.
// A stop departure or an estimate alone says nothing about the trip origin.
function scheduledStart(row) {
  const match = /^(\d{4})(\d{2})(\d{2})_([0-4]\d):([0-5]\d)_pl-Warszawa_./.exec(row.trip);
  if (!match) return Infinity;
  const [, year, month, day, hour, minute] = match;
  const date = year + "-" + month + "-" + day;
  const midnight = Date.parse(date + "T00:00Z");
  if (!Number.isFinite(midnight) || new Date(midnight).toISOString().slice(0, 10) !== date) return Infinity;
  const local = midnight + (Number(hour) * 60 + Number(minute)) * 60000;
  const wall = new Date(local).toISOString().slice(0, 16).replace("T", " ");
  const matches = [local - 3600000, local - 7200000].filter(at => warsaw.format(at) === wall);
  return matches.length === 1 && matches[0] <= row.planned ? matches[0] : Infinity;
}

function fleetKey(pins) {
  return pins.map(p => p.id).sort((a, b) => a.localeCompare(b)).join(",");
}

function zbiorkomPosition(attrs) {
  return attrs["Trip match"] === "schedule" || String(attrs.attribution).includes("zbiorkom.live");
}

// A single HA update can reach many cards. Index readable vehicle IDs once
// for that state object, but check observation age on every render.
const fleetIndexes = new WeakMap();

function fleetIndex(hass) {
  let index = fleetIndexes.get(hass.states);
  if (!index) {
    index = new Map();
    for (const id of Object.keys(hass.states)) {
      if (!id.startsWith("geo_location.")) continue;
      const attrs = hass.states[id]?.attributes;
      if (attrs?.source !== "ztm_warsaw" || !attrs["Vehicle number"]) continue;
      if (!index.has(attrs.Line)) index.set(attrs.Line, []);
      index.get(attrs.Line).push(id);
    }
    fleetIndexes.set(hass.states, index);
  }
  return index;
}

function positionTime(attrs, now) {
  const seen = Date.parse(attrs["Position time"]);
  const age = now - seen;
  if (age >= 0 && age < 90000) return {seen, wake:seen + 90000};
  if (age >= 90000 && age < 150000 && attrs["Position lifetime, seconds"] === 150 && attrs["Trip match"] === "schedule") {
    return {seen, wake:seen + 150000, last:true};
  }
  return null;
}

function linePins(hass, line, now) {
  const index = fleetIndex(hass);
  const pins = [];
  for (const id of index.get(line) ?? []) {
    const {state, attributes:a} = hass.states[id];
    if (state === "unavailable") continue;
    const time = positionTime(a, now);
    if (time) pins.push({id, ...time, zbiorkom:zbiorkomPosition(a)});
  }
  return pins;
}

function assigned(attrs, trip) {
  const upcoming = attrs?.["Upcoming trip IDs"];
  return attrs?.["Trip ID"] === trip || (Array.isArray(upcoming) && upcoming.includes(trip));
}

function candidates(hass, row, now) {
  const matches = new Map();
  if (!hass) return matches;
  for (const {id} of linePins(hass, row.line, now)) {
    const attrs = hass.states[id].attributes;
    if (assigned(attrs, row.trip)) {
      matches.set(id, JSON.stringify([attrs["Vehicle number"], attrs["Trip ID"] === row.trip]));
    }
  }
  return matches;
}

function assignmentChanged(old, hass, row, now) {
  const current = candidates(hass, row, now);
  if (!current.size) return false;
  const before = candidates(old, row, now);
  return before.size !== current.size || [...current].some(([id, value]) => before.get(id) !== value);
}

function mapPin(hass, row, now) {
  const link = row.gps;
  if (row.cancelled || !link?.trip || link.trip !== row.trip || !link.entity?.startsWith("geo_location.")) return null;
  const pin = hass.states[link.entity];
  const attrs = pin?.attributes;
  if (!attrs || pin.state === "unavailable" || attrs.Line !== row.line) return null;
  if (!assigned(attrs, link.trip)) return null;
  const time = positionTime(attrs, now);
  return time ? { id:link.entity, ...time, number:attrs["Vehicle number"], zbiorkom:zbiorkomPosition(attrs), bySchedule:attrs["Trip match"] === "schedule" } : null;
}

function clockAt(at, now, language) {
  const prefix = localDate(at) <= localDate(now) ? "" : tomorrowLabel(language) + " · ";
  return prefix + warsaw.format(at).slice(-5);
}

function navigateFromTile(path) {
  if (typeof path !== "string" || !/^\/[\w-]/.test(path)) return false;
  window.history.pushState(null, "", path);
  window.dispatchEvent(new CustomEvent("location-changed", { detail:{ replace:false } }));
  return true;
}

function gpsIcon(t) {
  const icon = element("ha-icon", "gps");
  icon.icon = "mdi:map-marker";
  icon.title = t.gps;
  icon.ariaLabel = t.gps;
  icon.role = "img";
  return icon;
}

function markVehicle(view, pin, t) {
  if (!pin) {
    view.gps?.remove();
    view.gps = undefined;
    return;
  }
  if (!view.gps) {
    view.gps = gpsIcon(t);
    view.badge.insertBefore(view.gps, null);
  }
  view.gps.icon = pin.last ? "mdi:map-marker-clock" : "mdi:map-marker";
  view.gps.title = view.gps.ariaLabel = pin.last ? t.gps + " · " + warsaw.format(pin.seen).slice(-5) : t.gps;
}

function poleLabel(attrs) {
  const pole = attrs["Stop, Number"];
  return pole === "00" ? "" : pole;
}

function detailTiming(row, now, language, t, config) {
  const panel = element("div", "detail-timing");
  const changed = row.live && displayTime(row) !== row.planned;
  const time = element("div", "main-clock");
  time.append(element("span", "", changed ? t.expected : t.planned),
    element("strong", "", clockAt(displayTime(row), now, language)));
  panel.append(time);
  if (row.cancelled) {
    panel.append(element("strong", "cancelled", t.cancelled));
    return panel;
  }
  if (row.live && !changed) {
    const status = element("span", "punctual");
    const icon = element("ha-icon", "");
    icon.icon = "mdi:check-circle";
    icon.ariaHidden = "true";
    status.append(icon, element("span", "", punctuality(row, t)));
    panel.append(status);
  }
  if (changed) {
    const status = element("div", "change");
    if (config.detail_plan) status.append(element("span", "", t.planned + " " + clockAt(row.planned, now, language)));
    status.append(deviation(row, language, t));
    panel.append(status);
  }
  if ((row.at >= now || row.pendingUntil) && localDate(row.at) <= localDate(now)) {
    const minutes = minutesUntil(displayTime(row), now);
    panel.append(element("strong", "remaining", durationText(minutes, language)));
  }
  return panel;
}

// Keep Transitous authoritative even when an older response supplies two estimates.
function effectiveDeparture(row) {
  const update = row.supplement;
  if (!update || row.live || row.cancelled) return row;
  if (update.cancelled === true) return {...row, cancelled:true, zbiorkom:true};
  const at = Date.parse(update.estimated);
  if (!Number.isFinite(at) || Math.abs(at - row.planned) >= 86400000) return row;
  return {...row, at, live:true, zbiorkom:true};
}

function sameSlot(candidate, original) {
  return candidate?.entity === original.entity && candidate.headsign === original.headsign &&
    (candidate.planned ?? candidate.at) === (original.planned ?? original.at);
}

function followingDepartures(row, rows, config, now) {
  const count = config.detail_count;
  if (!Number.isInteger(count) || count < 1 || count > 5) return [];
  return rows.filter(next => next.entity === row.entity &&
      (!config.detail_direction || next.headsign === row.headsign))
    .filter(next => !next.cancelled && next.at > row.at && next.at >= now &&
      (config.show_tomorrow || localDate(next.at) === localDate(now)))
    .sort((a, b) => a.at - b.at).slice(0, count);
}

function laterTrips(rows, config, now, language, t) {
  if (!rows.length) return [];
  const group = element("div", "later");
  const list = element("div", config.detail_direction ? "next-times" : "next-routes");
  for (const next of rows) {
    const item = element("div", "next-item");
    const clock = element("strong", "", clockAt(displayTime(next), now, language));
    item.append(clock);
    if (next.live) item.append(deviation(next, language, t));
    if (!config.detail_direction) item.append(element("span", "next-name", next.headsign));
    list.append(item);
  }
  group.append(element("div", "next-label", t.next_trips), list);
  return [group];
}

function vehicleDetails(pin, t, language) {
  const facts = element("div", "vehicle-info");
  const clock = warsaw.format(pin.seen).slice(-5);
  const age = pin.last ? new Intl.RelativeTimeFormat(language, {style:"short"}).format(-Math.round((Date.now() - pin.seen) / 60000), "minute") : "";
  for (const [label, value] of [[t.vehicle, pin.number], [t.gps, age ? clock + " · " + age : clock]]) {
    const field = element("div", "vehicle-field");
    field.append(element("span", "", label), element("strong", "", value));
    facts.append(field);
  }
  return facts;
}

function accessIcon(row, config, t) {
  if (!config.detail_accessibility || !row.accessible || row.cancelled) return [];
  const access = element("ha-icon", "row-access");
  access.icon = "mdi:wheelchair-accessibility";
  access.role = "img";
  access.title = access.ariaLabel = t.accessible;
  return [access];
}

function positionNotice(row, now, t) {
  const start = scheduledStart(row);
  // Before the vehicle is due to leave its first stop, a missing fix is expected.
  if (Number.isFinite(start) && start > now) return [];
  const icon = element("ha-icon", "");
  icon.icon = "mdi:map-marker-off-outline";
  icon.ariaHidden = "true";
  let message = t.noPin;
  if (row.outage) message = row.maintenance ? t.maintenance : t.outage;
  const notice = element("div", "no-pin");
  notice.append(icon, element("span", "", message));
  return [notice];
}

function streetService(row, attrs) {
  const mode = attrs["Line, Transport Mode"];
  if (modeCodes.has(mode) && mode !== "TRAM") return false;
  const rail = /(?:^|_)pl-(?:Polish-Trains|Warszawska-Kolej-Dojazdowa)_/;
  return !rail.test(row.trip) && !rail.test(attrs["Stop, Transitous ID"]);
}

function appendStopHeading(box, row, attrs, config, t) {
  const stop = [attrs["Stop, Name"], poleLabel(attrs)].filter(Boolean).join(" ");
  if (stop) {
    const heading = element("div", "stop");
    const icon = element("ha-icon", "");
    icon.icon = poleLabel(attrs) ? "mdi:bus-stop" : "mdi:train";
    icon.ariaHidden = "true";
    heading.append(icon, element("span", "", stop));
    if (config.detail_accessibility && row.accessible && !row.cancelled) {
      const access = element("ha-icon", "wheelchair");
      access.icon = "mdi:wheelchair-accessibility";
      access.role = "img";
      access.title = access.ariaLabel = t.accessible;
      heading.append(access);
    }
    box.append(heading);
  }
}

function tripSummary(row, attrs, pin, now, language, t, {config, following, showSource}) {
  const box = element("div", "details");
  appendStopHeading(box, row, attrs, config, t);
  if (row.held) box.append(element("small", "", t.offline));
  if (attrs["Timetable, Stale"]) box.append(element("small", "", t.partial));
  box.append(detailTiming(row, now, language, t, config), ...laterTrips(following, config, now, language, t));
  const facts = pin ? vehicleDetails(pin, t, language) : null;
  if (facts) {
    box.append(facts);
  } else if (!row.cancelled && config.detail_map && config.detail_no_gps && streetService(row, attrs)) {
    box.append(...positionNotice(row, now, t));
  }
  if (pin?.bySchedule || showSource) {
    const meta = element("div", "map-meta");
    if (pin?.bySchedule) meta.append(element("span", "map-match", t.bySchedule));
    if (showSource) meta.append(externalLink(sourceLabel(language), "https://zbiorkom.live/", "provider-link"));
    (facts ?? box).append(meta);
  }
  return box;
}

async function prepareMap(id) {
  // Start loading HA's map module on intent. No connected map or tile request before the tap.
  try {
    const helpers = await window.loadCardHelpers();
    return helpers.createCardElement({type:"map", entities:id.split(","), auto_fit:true,
      default_zoom:15, hours_to_show:0, aspect_ratio:"16:9"});
  } catch {
    return null;
  }
}

function mapDrawn(map) {
  const layer = map.querySelector("#map");
  if (layer?.classList.contains("leaflet-container")) return layer.querySelector(".leaflet-tile-loaded");
  return layer?.classList.contains("drawn");
}

// HA renders the reset button outside ha-map, before the first frame. Observe only
// the open card, without touching HA's own DOM. Older frontends may lack these hooks.
function watchMap(target) {
  const { slot, card } = target;
  let observer;
  const finish = () => {
    observer?.disconnect();
    clearTimeout(timeout);
    delete slot.dataset.loading;
    slot.inert = false;
    target.stopWatching = undefined;
  };
  const timeout = setTimeout(finish, 4000);
  target.stopWatching = finish;
  const inspect = () => {
    const root = card.shadowRoot;
    if (!root || !target.stopWatching) return;
    if (root.querySelector("ha-alert")) {
      finish();
      return;
    }
    const map = root.querySelector("ha-map")?.shadowRoot;
    if (!map) {
      observer.observe(root, {childList:true, subtree:true});
      return;
    }
    if (mapDrawn(map)) {
      finish();
      return;
    }
    observer.observe(map, {childList:true, subtree:true, attributes:true, attributeFilter:["class"]});
  };
  if (globalThis.MutationObserver && customElements.whenDefined) {
    observer = new MutationObserver(inspect);
    customElements.whenDefined("hui-map-card").then(inspect).catch(finish);
  } else finish();
}

function tileTimes(row, now, language, mode) {
  const minutes = minutesUntil(displayTime(row), now);
  const clock = warsaw.format(displayTime(row)).slice(-5);
  const countdown = durationText(minutes, language);
  const tomorrow = localDate(displayTime(row)) > localDate(now);
  if (tomorrow) return [clock, tomorrowLabel(language)];
  const clockFirst = mode === "clock" || (mode !== "countdown" && minutes >= 60);
  return clockFirst ? [clock, countdown] : [countdown, clock];
}

function tileTiming(row, now, hass, config, t, large) {
  const [main, secondary] = tileTimes(row, now, hass.language, config.tile_time);
  const parts = large && /^(\d+)\s+([^\s\d]+)$/u.exec(main);
  const time = element("span", main.length > 7 ? "tile-time long" : "tile-time", parts ? parts[1] : main);
  if (parts) time.append(element("span", "tile-unit", " " + parts[2]));
  const meta = element("span", "tile-meta");
  const status = config.tile_status && row.live &&
    deviation(row, hass.language, t);
  if (large && status) meta.append(status);
  meta.append(element("span", "tile-secondary", secondary));
  if (!large && status) meta.append(status);
  if (!large) return [time, meta];
  const bottom = element("span", "tile-bottom");
  bottom.append(time, meta);
  return [bottom];
}

function tileOrigin(attrs) {
  const name = attrs?.["Stop, Name"];
  if (!name) return [];
  const number = poleLabel(attrs);
  const origin = element("span", "tile-origin");
  origin.append(element("span", "origin-name", name));
  if (number) origin.append(element("span", "origin-code", number));
  origin.title = [name, number].filter(Boolean).join(" ");
  return [origin];
}

function tileBadge(view, line, config, large, transportMode) {
  const { badge, icon } = view;
  const code = lineCode(line, transportMode);
  const signature = [line, config.colors, config.icons, large, code].join();
  if (signature === view.badgeKey) return;
  view.badgeKey = signature;
  view.gps = undefined;
  setText(badge, "");
  badge.style.background = config.colors ? codeToColor[code] ?? codeToColor.default : "";
  icon.icon = codeToIcon[code] ?? codeToIcon.default;
  icon.className = "tile-icon";
  icon.ariaHidden = "true";
  const label = element("span", "", line);
  badge.replaceChildren(...(large && config.icons ? [icon, label] : [label]));
}

// A slow HA startup must not look like the end of service. Never wait indefinitely
// for a missing sensor, even if the client misses the final startup event.
function starting(hass) {
  return ["NOT_RUNNING", "STARTING"].includes(hass.config?.state);
}

function statusIcon(name) {
  const icon = element("ha-icon", "state-icon");
  icon.icon = "mdi:" + name;
  icon.ariaHidden = "true";
  return icon;
}

function skeleton(count, label) {
  const box = element("div", "skeleton");
  box.role = "status";
  box.ariaLabel = label;
  for (let i = 0; i < count; i++) {
    const row = element("div", "skeleton-row");
    row.ariaHidden = "true";
    row.append(element("span", "ghost-line"), element("span", "ghost-route"), element("span", "ghost-time"));
    box.append(row);
  }
  return box;
}

function panel(state, compact) {
  const box = element("div", compact ? "state compact-state" : "state");
  box.role = "status";
  box.append(statusIcon(state.icon), element("span", "state-title", state.title));
  if (state.hint) box.append(element("span", "state-hint", state.hint));
  return box;
}

function emptyTile(state, view, attrs, config, large) {
  const { button, badge } = view;
  const line = attrs?.["Line, Number"];
  const heading = element("span", "tile-heading");
  const title = element("span", "ztm-direction", large && state.finished ? state.title : state.short);
  title.title = state.title;
  const icon = statusIcon(state.icon);
  const known = Boolean(line);
  const origin = large && config.tile_stop ? tileOrigin(attrs) : [];
  const stop = config.tile_stop && attrs?.["Stop, Name"];
  const hint = state.time || state.filter || (!origin.length && stop) || (large && state.hint);
  heading.append(title);
  const details = element("span", "tile-meta");
  if (known) (hint || large ? details : heading).append(icon);
  if (hint) details.append(element("span", "state-detail", hint));
  const lead = known ? badge : icon;
  reconcile(button, [lead, ...origin, heading, details]);
}

class ZtmWarsawCard extends HTMLElement {
  static getConfigElement() { return document.createElement("ztm-warsaw-editor"); }

  static getStubConfig(hass) {
    const items = sources(hass);
    return { entities: items.filter(item => item.stop === items[0].stop).map(item => item.id), limit: 5 };
  }

  pages = new Map();
  request = 0;

  async refresh() {
    if (this.busy) return;
    this.busy = true;
    this.checkPins = false;
    const started = this._hass;
    const request = ++this.request;
    const pages = new Map();
    let failed = false;
    for (const entity of new Set(this.config.entities)) {
      if (request !== this.request) return;
      const sensor = this._hass.states[entity];
      if (!sensor || sensor.state === "unavailable") continue;
      const current = await loadPage(this._hass, entity).catch(error => {
        if (error?.code === "unauthorized") this.pages.delete(entity);
        return undefined;
      });
      const page = protectWarnings(this.pages.get(entity), current, Date.now());
      if (!page || page.partial) failed = true;
      if (page) pages.set(entity, page);
    }
    if (request !== this.request) return;
    this.busy = false;
    this.failed = failed;
    this.pages = pages;
    this.render();
    this.schedule();
    if (this.checkPins && this.newAssignments(started)) void this.refresh();
  }

  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.views = new Map();
    const card = document.createElement("ha-card");
    this.frame = element("div", "card-content");
    this.content = element("div", "departures");
    this.heading = element("h2", "");
    this.warning = element("div", "warning");
    this.warning.role = "status";
    this.warningText = element("span", "");
    this.warning.append(statusIcon("alert-circle-outline"), this.warningText);
    card.append(this.frame);
    this.shadowRoot.append(element("style", "", styles), card);
    this.visibilityChanged = () => this.sync();
    if (globalThis.IntersectionObserver) {
      this.observer = new IntersectionObserver(entries => {
        this.inView = entries.at(-1).isIntersecting;
        this.sync();
      });
    }
  }

  set hass(value) {
    const old = this._hass;
    this._hass = value;
    const changed = !old || old.user?.id !== value.user?.id || old.connection !== value.connection;
    if (changed || starting(value) !== starting(old)) this.waitUntil = undefined;
    if (changed || this.config?.entities.some(id => sourceChanged(old.states[id], value.states[id]))) {
      this.clearTrip();
      this.failed = false;
      this.pages.clear();
      if (changed || (this.inView && !document.hidden)) this.sync();
      else this.stop();
      return;
    }
    if (!this.inView || document.hidden) return;
    if (old.states !== value.states && this.config?.realtime) {
      if (this.busy) this.checkPins = true;
      else if (this.newAssignments(old)) void this.refresh();
    }
    if (this.lineChanged(old, value) ||
        starting(old) !== starting(value) || old.language !== value.language ||
        this.config?.entities.some(id => old.states[id] !== value.states[id]) ||
        Array.from(this.views.values()).some(v => {
          const id = v.row?.gps?.entity;
          return id && old.states[id] !== value.states[id];
        })) this.render();
  }

  newAssignments(old) {
    // A readable marker can trigger a lookup. Only the server can authorize
    // the link and exclude conflicting vehicles hidden from this account.
    const now = Date.now();
    const entities = new Set();
    for (const {row} of this.views.values()) {
      if (!row || row.cancelled || typeof row.trip !== "string" || mapPin(this._hass, row, now)) continue;
      if (assignmentChanged(old, this._hass, row, now)) entities.add(row.entity);
    }
    for (const entity of entities) snapshot(this._hass, entity).page = undefined;
    return entities.size > 0;
  }

  lineChanged(old, value) {
    if (!this.selected || !this.config.detail_map || old.states === value.states) return false;
    const line = this.selected.row.line;
    return [old, value].some(hass => linePins(hass, line, Date.now()).some(p => old.states[p.id] !== value.states[p.id]));
  }

  setConfig(config) {
    const entities = configured(config);
    const limit = config.limit ?? 5;
    if (!Array.isArray(entities) || entities.some(id => typeof id !== "string") ||
        !Number.isInteger(limit) || limit < 1) throw new TypeError("ztm-warsaw-card: entities, limit");
    const restart = this.config?.entities.join() !== entities.join() ||
      this.config.realtime !== (config.realtime ?? defaults.realtime);
    this.clearTrip();
    this.config = { ...defaults, ...config, entities, limit };
    if (!restart) {
      this.render();
      return;
    }
    this.pages.clear();
    this.waitUntil = undefined;
    this.failed = false;
    this.sync();
  }

  connectedCallback() {
    this.inView = !this.observer;
    this.observer?.observe(this);
    document.addEventListener("visibilitychange", this.visibilityChanged);
    this.sync();
  }

  disconnectedCallback() {
    this.clearTrip();
    this.observer?.disconnect();
    document.removeEventListener("visibilitychange", this.visibilityChanged);
    this.inView = false;
    this.stop();
  }

  stop() {
    this.request++;
    this.busy = false;
    clearTimeout(this.timer);
    clearTimeout(this.poll);
  }

  sync() {
    this.stop();
    if (!this.isConnected || !this._hass || !this.config) return;
    if (this.config.realtime) {
      for (const entity of this.config.entities) {
        const cached = freshPage(snapshot(this._hass, entity));
        if (cached) this.pages.set(entity, cached);
      }
    }
    this.render();
    if (this.inView && !document.hidden && this.config.realtime && this.config.entities.length) {
      this.newAssignments();
      void this.refresh();
    }
  }

  schedule() {
    clearTimeout(this.poll);
    if (!this.inView || document.hidden || !this.config.realtime) return;
    const remaining = Array.from(this.pages.values(), page => page.expires - Date.now() - refreshInterval);
    this.poll = setTimeout(() => this.refresh(), Math.max(15000, Math.min(90000, ...remaining)));
  }

  getCardSize() {
    return this.config?.tile ? tileRows(this.config) : this.config?.limit ?? 5;
  }

  getGridOptions() {
    if (this.config?.tile) return { columns:6, rows:tileRows(this.config), min_columns:5, min_rows:1 };
    return { columns: 12, min_columns: 6, max_columns: 12 };
  }

  // Lovelace assigns the public layout property before it connects the card.
  #applyLayout(credit) {
    const { compact, fixed_height: fixed, entities, limit, title } = this.config;
    if (this.config.tile) {
      this.frame.className = "card-content tile";
      this.content.className = "departures";
      reconcile(this.frame, [this.content]);
      return;
    }
    const single = compact && fixed && limit === 1 && credit;
    const frame = "card-content" + (compact ? " compact" : "") + (single ? " single-credit" : "");
    if (this.frame.className !== frame) this.frame.className = frame;
    const list = fixed && entities.length ? "departures fixed" : "departures";
    if (this.content.className !== list) this.content.className = list;
    // Keep the title outside the reserved rows. Legacy YAML may exceed the editor's range.
    const slots = String(Math.min(20, limit));
    if (this.content.style.getPropertyValue("--ztm-slots") !== slots) {
      this.content.style.setProperty("--ztm-slots", slots);
    }
    if (title) setText(this.heading, title);
    reconcile(this.frame, [title && this.heading, this.content, credit].filter(Boolean));
  }

  render() {
    clearTimeout(this.timer);
    if (!this.isConnected || !this.config || !this._hass) return;
    const now = Date.now();
    const { entities, limit } = this.config;
    const { rows: upcoming, unavailable } = board(this._hass.states, entities, Infinity, now, this.config, this.pages);
    const today = localDate(now);
    const todayRows = upcoming.filter(row => localDate(row.at) <= today);
    const visible = this.config.show_tomorrow ? upcoming : todayRows;
    const rows = visible.slice(0, limit);
    const next = upcoming.find(row => !row.cancelled && localDate(row.at) > today);
    const t = translate(this._hass);
    const focused = this.shadowRoot.activeElement;
    const deadline = this.loadingDeadline(unavailable, now);
    const loading = Number.isFinite(deadline);
    this.previewSource = false;
    const nodes = this.config.tile ?
      this.tileNodes(visible.find(r => !r.cancelled), next, unavailable, now, t, loading) :
      this.boardNodes(rows, next, unavailable, now, t, todayRows, loading);
    const credit = !this.config.tile && (this.previewSource || Array.from(this.views.values()).some(view => view.row?.zbiorkom));
    const label = sourceLabel(this._hass.language);
    if (credit && this.sourceText !== label) {
      this.sourceText = label;
      this.sourceLink = externalLink(label, "https://zbiorkom.live/", "provider-link board-source");
    }
    this.#applyLayout(credit && this.sourceLink);
    reconcile(this.content, nodes);
    if (focused && focused !== this.shadowRoot.activeElement && nodes.includes(focused)) {
      focused.focus({ preventScroll: true });
    }
    this.refreshTrip(now, t);
    const expiry = Array.from(this.views.values(), view =>
      view.row && mapPin(this._hass, view.row, now)?.wake).filter(Number.isFinite);
    const wake = Math.min(this.selected?.wake ?? Infinity, deadline, ...visible.map(row => row.pendingUntil ?? row.at),
      this.nextTick(now, rows.length || this.selected, upcoming.length), ...expiry,
      ...Array.from(this.pages.values()).flatMap(page =>
        [page.expires, ...page.rows.map(row => row.heldUntil)]).filter(at => at > now));
    if (this.inView && !document.hidden && Number.isFinite(wake)) this.timer = setTimeout(() => this.render(), wake - now + 1);
  }

  // Reuse the normal wake-up timer. A missing entity after a successful load
  // is a real outage, not another initial loading period.
  loadingDeadline(unavailable, now) {
    if (!unavailable) {
      this.waitUntil = 0;
      return Infinity;
    }
    const boot = starting(this._hass);
    const missing = this.config.entities.some(id => !this._hass.states[id]);
    if (!boot && !missing) this.waitUntil = 0;
    this.waitUntil ??= now + (boot ? 45000 : 5000);
    return this.waitUntil > now ? this.waitUntil : Infinity;
  }

  emptyState(next, unavailable, now, t) {
    const { entities, direction, show_tomorrow: continuous } = this.config;
    const language = this._hass.language?.split("-")[0];
    const strings = messages[language] ?? messages.en;
    if (!entities.length) return {icon:"bus-stop", title:t.select, short:t.select};
    if (unavailable || this.failed) {
      return {icon:"cloud-off-outline", title:unavailable ? strings[1] : t.offline,
        short:t.noData, hint:t.automatic};
    }
    if (direction || this.hasWalk()) {
      return {icon:"filter-outline", title:continuous ? t.noMatch : t.noMatchToday,
        short:t.noResults, filter:direction, hint:direction || t.checkFilters};
    }
    if (this.dayFinished(now)) {
      const time = next && tomorrowLabel(language) + " · " + warsaw.format(displayTime(next)).slice(-5);
      return {icon:"weather-night", title:t.finished, short:t.noTrips, time, finished:true};
    }
    return {icon:"calendar-blank-outline", title:continuous ? strings[0] : t.noMatchToday, short:t.noTrips};
  }

  emptyBoard(next, unavailable, now, t, loading) {
    this.views.clear();
    const { limit, fixed_height:fixed, compact } = this.config;
    if (loading) return [skeleton(fixed ? Math.min(limit, 20) : 1, t.loading)];
    const state = this.emptyState(next, unavailable, now, t);
    if (state.finished) return [this.endOfDay(next, state.title, 0)];
    return [panel(state, fixed && limit <= (compact ? 2 : 1))];
  }

  boardNodes(rows, next, unavailable, now, t, todayRows, loading) {
    if (!rows.length) return this.emptyBoard(next, unavailable, now, t, loading);
    const {limit} = this.config;
    const nodes = [];
    const partial = unavailable || this.failed;
    if (partial) {
      const text = unavailable ? t.partial : t.offline;
      this.warning.className = this.config.fixed_height && limit <= 2 ? "warning inline" : "warning";
      this.warning.title = text;
      setText(this.warningText, text);
      nodes.push(this.warning);
    }
    // Check the full board before the display limit. A limit of one is not evidence.
    const last = partial ? null : this.lastToday(todayRows, now);
    const separate = rows.length === 1 && rows[0] === last && (!this.config.fixed_height || limit > 1);
    nodes.push(...this.departures(rows, now, t, separate ? null : last));
    if (separate) nodes.push(this.endOfDay(next, t.lastToday, 1));
    return nodes;
  }

  nextTick(now, visible, upcoming) {
    if (visible) return now + 60001 - now % 60000;
    if (!upcoming) return Infinity;
    // A hidden next-day row only needs to wake at Warsaw midnight. The UTC
    // offset there is the same at 00:00 UTC, before either DST transition.
    const midnight = Date.parse(tomorrowInWarsaw(now) + "T00:00Z");
    const hour = Number(warsaw.format(midnight).slice(-5, -3));
    return midnight - hour * 3600000;
  }

  hasWalk() {
    // Scheduled sensors already exclude departures inside the walk to the stop.
    return this.config.entities.some(id => Number(this._hass.states[id].attributes?.["Walking time, Minutes"]) > 0);
  }

  lastToday(rows, now) {
    const running = rows.filter(row => !row.cancelled);
    if (running.length !== 1 || this.config.direction || this.hasWalk()) return null;
    return this.dayFinished(now) ? running[0] : null;
  }

  dayFinished(now) {
    const tomorrow = tomorrowInWarsaw(now);
    return this.config.entities.every(id => coversToday(this._hass.states[id], now, tomorrow));
  }

  endOfDay(next, message, occupied) {
    this.previewSource = Boolean(next?.zbiorkom);
    if (!this.finished) {
      this.finished = element("div", "day-end");
      this.moon = element("ha-icon", "");
      this.moon.icon = "mdi:weather-night";
      this.moon.ariaHidden = "true";
      this.goodnight = element("span", "");
      this.nextDay = element("small", "next-trip");
      this.nextBadge = element("span", "ztm-line");
      this.nextDestination = element("span", "destination");
      this.nextClock = element("span", "next-clock");
      this.nextDay.append(this.nextBadge, this.nextDestination, this.nextClock);
    }
    const layout = this.config.fixed_height && this.config.limit - occupied === 1 ? "day-end short" : "day-end";
    if (this.finished.className !== layout) this.finished.className = layout;
    setText(this.goodnight, message);
    const nodes = [this.moon, this.goodnight];
    if (next) {
      const color = this.config.colors && codeToColor[lineCode(next.line)];
      if (this.nextColor !== color) {
        this.nextColor = color;
        this.nextBadge.style.background = color || "#555";
      }
      setText(this.nextBadge, next.line);
      if (this.nextDestination.textContent !== next.headsign) {
        setText(this.nextDestination, next.headsign || "");
        this.nextDestination.title = next.headsign || "";
      }
      setText(this.nextClock, tomorrowLabel(this._hass.language) + " · " + warsaw.format(displayTime(next)).slice(-5));
      nodes.push(this.nextDay);
    }
    reconcile(this.finished, nodes);
    return this.finished;
  }

  departures(rows, now, t, inline) {
    const next = new Map();
    const counts = new Map();
    for (const row of rows) {
      const key = JSON.stringify([row.entity, row.line, row.planned ?? row.at, row.headsign]);
      const count = counts.get(key) ?? 0;
      counts.set(key, count + 1);
      const id = key + count;
      const view = this.views.get(id) ?? this.createRow(row);
      this.updateRow(view, row, now, t, row === inline);
      next.set(id, view);
    }
    this.views = next;
    return Array.from(next.values(), view => view.button);
  }

  openTrip(view) {
    if (this.config.tile && navigateFromTile(this.config.navigation_path)) return;
    if (!view.row) return;
    if (!this.dialog) {
      this.dialog = element("ha-dialog", "");
      this.dialog.addEventListener("closed", () => this.clearTrip());
      this.shadowRoot.append(this.dialog);
    }
    // A tile and same-time board rows reuse their DOM across different trips.
    this.selected = {view, row:view.row};
    this.render();
    this.dialog.open = true;
  }

  clearTrip() {
    this.selected = undefined;
    this.toggle = undefined;
    this.mapPanel = undefined;
    this.prepared = undefined;
    this.map?.stopWatching?.();
    this.map = undefined;
    if (this.dialog) {
      this.dialog.open = false;
      this.dialog.replaceChildren();
    }
  }

  detailDepartures(now) {
    // Reuse the same cached page for this stop only, including trips that
    // have left the timetable but still have a current delay in the dialog.
    const {entity} = this.selected.row;
    const sensor = this._hass.states[entity];
    if (!sensor || sensor.state === "unavailable") return [];
    const scheduled = sensorRows(entity, sensor, now);
    return mergedRows(entity, sensor, scheduled ?? [], this.pages.get(entity), this.config, now)
      .filter(r => !this.config.direction || r.headsign === this.config.direction);
  }

  selectedDeparture(details) {
    const {view, row} = this.selected;
    if (sameSlot(view.row, row) && Array.from(this.views.values()).includes(view)) {
      // A replacement in the same slot must never inherit an open map.
      return view.row.trip === row.trip ? effectiveDeparture(view.row) : undefined;
    }
    // A faster service can overtake a delayed one on a single-row tile.
    // Once the overview advances, only fresh evidence for this exact
    // boarding event can keep its details open.
    return details.find(candidate => candidate.trip === row.trip && sameSlot(candidate, row) &&
      candidate.live && candidate.at > candidate.planned);
  }

  refreshTrip(now, t) {
    if (!this.selected) return;
    const details = this.detailDepartures(now);
    const row = this.selectedDeparture(details);
    if (!row) {
      this.clearTrip();
      return;
    }
    this.selected.row = row;
    const following = followingDepartures(row, details, this.config, now);
    const pin = this.config.detail_map ? mapPin(this._hass, row, now) : null;
    const attrs = this._hass.states[row.entity].attributes;
    this.dialog.headerTitle = row.line + " → " + row.headsign;
    const pins = this.config.detail_map && !row.cancelled && streetService(row, attrs) ? linePins(this._hass, row.line, now) : [];
    const showSource = row.zbiorkom || following.some(d => d.zbiorkom) || pin?.zbiorkom || pins.some(p => p.zbiorkom);
    const summary = tripSummary(row, attrs, pin, now, this._hass.language, t, {config:this.config, following, showSource});
    this.updateToggle(pins, row, t);
    const id = this.selected.fleet ? fleetKey(pins) : pin?.id;
    this.showMap(id, summary);
  }

  showMap(id, summary) {
    if (this.map?.id !== id) {
      this.map?.stopWatching?.();
      this.map = undefined;
      if (id && window.loadCardHelpers) {
        const slot = element("div", "map-slot");
        slot.dataset.loading = "true";
        slot.inert = true;
        this.map = { id, slot };
        void this.loadMap(this.map);
      }
    }
    if (this.map?.card) this.map.card.hass = this._hass;
    // Keep the gap within one dialog slot, independent of HA's slotted margins.
    const controls = [this.toggle, this.map?.slot].filter(Boolean);
    const panel = this.mapPanel ??= element("div", "map-panel");
    reconcile(panel, controls);
    reconcile(this.dialog, controls.length ? [summary, panel] : [summary]);
  }

  updateToggle(pins, row, t) {
    const now = Date.now();
    const start = scheduledStart(row);
    const due = row.pendingUntil ?? row.at;
    const wake = Math.min(due >= now ? due : Infinity, start > now ? start : Infinity,
      ...pins.map(p => p.wake));
    this.selected.wake = wake;
    if (!pins.length) {
      this.selected.fleet = false;
      this.toggle = undefined;
      return;
    }
    if (!this.toggle) {
      this.toggle = element("button", "fleet-toggle");
      this.toggle.addEventListener("click", () => {
        this.selected.fleet = !this.selected.fleet;
        this.refreshTrip(Date.now(), translate(this._hass));
      });
    }
    setText(this.toggle, this.selected.fleet ? t.single : t.fleet + " " + row.line + " (" + pins.length + ")");
  }

  warmMap(view) {
    if (!this.config.detail_map || !view.row || !window.loadCardHelpers || (this.config.tile && this.config.navigation_path)) return;
    const pin = mapPin(this._hass, view.row, Date.now());
    if (pin && this.prepared?.id !== pin.id) this.prepared = {id:pin.id, pending:prepareMap(pin.id)};
  }

  async loadMap(target) {
    const pending = this.prepared?.id === target.id ? this.prepared.pending : prepareMap(target.id);
    this.prepared = undefined;
    const timeout = setTimeout(() => {
      if (target !== this.map) return;
      target.slot.remove();
      this.map = undefined;
    }, 4000);
    target.stopWatching = () => clearTimeout(timeout);
    const card = await pending;
    clearTimeout(timeout);
    if (target !== this.map) return;
    const row = this.selected.row;
    const current = this.selected.fleet ? fleetKey(linePins(this._hass, row.line, Date.now())) :
      mapPin(this._hass, row, Date.now())?.id;
    if (!card || current !== target.id) {
      target.slot.remove();
      this.map = undefined;
      return;
    }
    card.hass = this._hass;
    target.card = card;
    target.slot.append(card);
    watchMap(target);
  }

  tileNodes(row, next, unavailable, now, t, loading) {
    const id = row?.entity ?? next?.entity ?? this.config.entities[0];
    const attrs = this._hass.states[id]?.attributes;
    const line = row?.line || attrs?.["Line, Number"] || "–";
    const view = this.tileView ??= this.createRow({line});
    view.row = row;
    this.views = new Map([["tile", view]]);
    const {button, badge, direction} = view;
    const large = tileRows(this.config) === 2;
    const mode = large ? "tile-button large" : "tile-button";
    button.className = row ? mode : mode + " empty";
    button.disabled = !row && !this.config.navigation_path;
    tileBadge(view, line, this.config, large, attrs?.["Line, Transport Mode"]);
    if (!row) {
      markVehicle(view, false, t);
      if (loading) reconcile(button, [skeleton(1, t.loading)]);
      else {
        const state = this.emptyState(next, unavailable, now, t);
        emptyTile(state, view, attrs, this.config, large);
      }
      return [button];
    }
    setText(direction, row.headsign);
    direction.title = direction.textContent;
    const heading = view.heading ??= element("span", "tile-heading");
    const positionPin = this.config.show_gps && mapPin(this._hass, row, now);
    markVehicle(view, positionPin, t);
    const accessible = Boolean(this.config.detail_accessibility && row.accessible && !row.cancelled);
    if (accessible !== view.hasAccess || t.accessible !== view.accessLabel) {
      view.hasAccess = accessible;
      view.accessLabel = t.accessible;
      view.access = accessIcon(row, this.config, t);
    }
    const alerts = [];
    if (this.failed || unavailable) {
      const alert = statusIcon("alert-circle-outline");
      alert.ariaHidden = "false";
      alert.title = alert.ariaLabel = unavailable ? t.partial : t.offline;
      alerts.push(alert);
    }
    reconcile(heading, [direction, ...alerts, ...view.access]);
    const origin = large && this.config.tile_stop ? tileOrigin(attrs) : [];
    const timing = tileTiming(row, now, this._hass, this.config, t, large);
    reconcile(button, [badge, ...origin, heading, ...timing]);
    return [button];
  }

  createRow({ line, headsign = "" }) {
    const code = lineCode(line);
    const button = element("button", "ztm-entry");
    button.type = "button";
    const icon = element("ha-icon", "ztm-icon");
    icon.icon = codeToIcon[code] ?? codeToIcon.default;
    const badge = element("span", "ztm-line", line);
    const direction = element("span", "ztm-direction", headsign);
    direction.title = headsign;
    const view = { button, icon, badge, direction, color: codeToColor[code] ?? codeToColor.default };
    const warm = () => this.warmMap(view);
    for (const event of ["pointerenter", "pointerdown", "focus"]) button.addEventListener(event, warm);
    button.addEventListener("click", () => this.openTrip(view));
    return view;
  }

  updateRow(view, row, now, t, last) {
    view.row = row;
    const positionPin = this.config.show_gps && mapPin(this._hass, row, now);
    const { button, badge, direction, icon } = view;
    if (last && !view.route) {
      view.caption = element("small", "last-today");
      view.route = element("span", "last-route");
      view.route.append(element("span", "ztm-direction", row.headsign), view.caption);
      view.route.title = row.headsign;
    }
    if (last) setText(view.caption, t.lastToday);
    const route = last ? view.route : direction;
    const className = last ? "ztm-entry last" : "ztm-entry";
    if (button.className !== className) button.className = className;
    const { colors, icons, show_plan: plan } = this.config;
    const code = lineCode(row.line, this._hass.states[row.entity]?.attributes?.["Line, Transport Mode"]);
    if (view.code !== code) {
      view.code = code;
      view.color = codeToColor[code] ?? codeToColor.default;
      icon.icon = codeToIcon[code] ?? codeToIcon.default;
      view.colors = undefined;
    }
    const minutes = minutesUntil(displayTime(row), now);
    const signature = JSON.stringify([row.at, row.live, Boolean(row.zbiorkom), row.cancelled, scheduledStart(row) > now, minutes, localDate(now), this._hass.language, plan, row.accessible, this.config.detail_accessibility]);
    if (signature !== view.signature) {
      view.signature = signature;
      view.time = departureTime(row, now, this._hass.language, plan, t, this.config);
    }
    markVehicle(view, positionPin, t);
    if (view.colors !== colors) {
      badge.style.background = colors ? view.color : "";
      view.colors = colors;
    }
    reconcile(button, icons ? [icon, badge, route, view.time] : [badge, route, view.time]);
  }
}

if (!customElements.get("ztm-warsaw-card")) {
  customElements.define("ztm-warsaw-editor", ZtmEditor);
  customElements.define("ztm-warsaw-card", ZtmWarsawCard);
  window.customCards ??= [];
  if (!window.customCards.some(card => card.type === "ztm-warsaw-card")) {
    window.customCards.push({ type: "ztm-warsaw-card", name: "ZTM Warsaw", preview: true });
  }
}
