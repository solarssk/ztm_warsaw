// Keep the existing ztm-warsaw-card tag, badge palette and entity configuration.
// transport icon per leading code
const codeToIcon = {
  'T': 'mdi:tram',
  'M': 'mdi:subway-variant',
  'S': 'mdi:train',
  'default': 'mdi:bus'
};

// background colour for line badge
const codeToColor = {
  'T': '#1565c0',       // tram (dark blue)
  'M': '#00766a',       // metro (teal)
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
  en: ["No upcoming departures", "Departure data unavailable"],
  pl: ["Brak kolejnych odjazdów", "Dane o odjazdach są niedostępne"],
  de: ["Keine weiteren Abfahrten", "Abfahrtsdaten nicht verfügbar"],
  es: ["No hay próximas salidas", "Datos de salidas no disponibles"],
  fr: ["Aucun départ à venir", "Données de départ indisponibles"],
  it: ["Nessuna corsa in partenza", "Dati sulle partenze non disponibili"],
  ru: ["Ближайших отправлений нет", "Данные об отправлениях недоступны"],
  uk: ["Найближчих відправлень немає", "Дані про відправлення недоступні"],
};

const defaults = {
  title: "", limit: 5, compact: false, realtime: true, show_cancelled: true,
  show_plan: true, icons: true, colors: true, walking: true, direction: "",
};

const labels = {
  en: "Title|Stops|Lines|Destination|Departures|Compact layout|Enable Transitous lookup|Show cancelled trips|Show scheduled times|Transport icons|Line colours|Allow for walking time|All destinations|Check departures|Cancelled|On time|Scheduled|Live data unavailable|Select a departure sensor|Loading…|Refresh to see predictions",
  pl: "Tytuł|Przystanki|Linie|Kierunek|Liczba odjazdów|Widok kompaktowy|Włącz sprawdzanie prognoz w Transitous|Pokaż odwołane kursy|Pokaż godziny rozkładowe|Ikony środków transportu|Kolory linii|Uwzględnij czas dojścia|Wszystkie kierunki|Sprawdź prognozy|Odwołany|Punktualnie|Rozkład|Prognozy niedostępne|Wybierz czujnik odjazdów|Pobieranie…|Odśwież prognozy",
  de: "Titel|Haltestellen|Linien|Richtung|Anzahl der Abfahrten|Kompaktansicht|Abfrage bei Transitous aktivieren|Ausfälle anzeigen|Planzeiten anzeigen|Verkehrsmittelsymbole|Linienfarben|Fußweg einplanen|Alle Richtungen|Prognosen abrufen|Entfällt|Pünktlich|Fahrplan|Keine Echtzeitdaten verfügbar|Abfahrtssensor auswählen|Wird geladen…|Prognosen aktualisieren",
  fr: "Titre|Arrêts|Lignes|Direction|Nombre de départs|Affichage compact|Autoriser les prévisions de Transitous|Afficher les départs supprimés|Afficher les horaires prévus|Icônes de transport|Couleurs des lignes|Tenir compte du trajet à pied|Toutes les directions|Consulter les prévisions|Supprimé|À l’heure|Horaire prévu|Prévisions indisponibles|Sélectionnez un capteur de départs|Chargement…|Actualiser les prévisions",
  es: "Título|Paradas|Líneas|Dirección|Número de salidas|Vista compacta|Activar consultas a Transitous|Mostrar salidas canceladas|Mostrar horarios previstos|Iconos de transporte|Colores de las líneas|Incluir el tiempo a pie|Todas las direcciones|Consultar previsiones|Cancelada|En hora|Horario|Previsiones no disponibles|Elige un sensor de salidas|Cargando…|Actualizar previsiones",
  it: "Titolo|Fermate|Linee|Direzione|Numero di partenze|Vista compatta|Attiva le previsioni di Transitous|Mostra le corse soppresse|Mostra gli orari programmati|Icone dei mezzi|Colori delle linee|Considera il tempo a piedi|Tutte le direzioni|Controlla le previsioni|Soppressa|In orario|Orario previsto|Previsioni non disponibili|Scegli un sensore delle partenze|Caricamento…|Aggiorna le previsioni",
  uk: "Заголовок|Зупинки|Маршрути|Напрямок|Кількість відправлень|Компактний вигляд|Увімкнути прогнози Transitous|Показувати скасовані рейси|Показувати час за розкладом|Значки транспорту|Кольори маршрутів|Урахувати час до зупинки|Усі напрямки|Перевірити прогнози|Скасовано|Вчасно|За розкладом|Прогнози недоступні|Виберіть сенсор відправлень|Завантаження…|Оновити прогнози",
  ru: "Заголовок|Остановки|Маршруты|Направление|Число отправлений|Компактный вид|Включить прогнозы Transitous|Показывать отменённые рейсы|Показывать время по расписанию|Значки транспорта|Цвета маршрутов|Учитывать время до остановки|Все направления|Проверить прогнозы|Отменён|Вовремя|По расписанию|Прогнозы недоступны|Выберите датчик отправлений|Загрузка…|Обновить прогнозы",
};

const fields = ["title", "stops", "entities", "direction", "limit", "compact", "realtime",
  "show_cancelled", "show_plan", "icons", "colors", "walking", "all", "check", "cancelled",
  "onTime", "scheduled", "offline", "select", "loading", "refresh"];

function translate(hass) {
  const values = (labels[hass.language?.split("-")[0]] || labels.en).split("|");
  return Object.fromEntries(fields.map((key, index) => [key, values[index]]));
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
    const stop = a["Stop, ID"] + "/" + a["Stop, Number"];
    const name = (a["Stop, Name"] || a["Stop, ID"]) + " " + a["Stop, Number"];
    result.push({ id, stop, name, line: a["Line, Number"] });
  }
  return result.sort((a, b) => a.name.localeCompare(b.name) || String(a.line).localeCompare(String(b.line), undefined, { numeric: true }));
}

class ZtmEditor extends HTMLElement {
  set hass(value) {
    this._hass = value;
    if (this.form) this.form.hass = value;
    if (!this.form || this.language !== value.language) this.draw();
  }

  setConfig(config) {
    this.config = { ...defaults, ...config, entities: configured(config) };
    this.draw();
  }

  connectedCallback() { this.draw(); }

  draw() {
    if (!this.isConnected || !this.config || !this._hass) return;
    if (!this.form) {
      this.form = document.createElement("ha-form");
      this.form.addEventListener("value-changed", event => this.change(event));
      this.append(this.form);
    }
    const t = translate(this._hass);
    this.language = this._hass.language;
    this.items = sources(this._hass);
    const ids = this.config.entities;
    this.stops = [...new Set(this.items.filter(s => ids.includes(s.id)).map(s => s.stop))];
    const stops = new Map(this.items.map(s => [s.stop, s.name]));
    const lines = this.items.filter(s => !this.stops.length || this.stops.includes(s.stop));
    const directions = new Set([this.config.direction]);
    for (const id of ids) {
      const attrs = this._hass.states[id]?.attributes || {};
      for (const [key, value] of Object.entries(attrs)) {
        if (key.endsWith(", Headsign") && value && value !== "No service") directions.add(value);
      }
    }
    const select = (name, options, multiple) => ({ name, selector: { select: { options, multiple, mode: "dropdown" } } });
    this.form.hass = this._hass;
    this.form.computeLabel = field => t[field.name];
    this.form.schema = [
      { name: "title", selector: { text: {} } },
      select("stops", [...stops].map(([value, label]) => ({ value, label })), true),
      select("entities", lines.map(s => ({ value: s.id, label: s.line + " · " + s.name })), true),
      select("direction", [{value: "*", label: t.all}, ...[...directions].filter(Boolean).map(value => ({ value, label: value }))], false),
      { name: "limit", selector: { number: { min: 1, max: 20, step: 1, mode: "slider" } } },
      ...fields.slice(5, 12).map(name => ({ name, selector: { boolean: {} } })),
    ];
    this.form.data = { ...this.config, direction: this.config.direction || "*", stops: this.stops };
  }

  change(event) {
    event.stopPropagation();
    const { stops = [], ...value } = event.detail.value;
    value.type = this.config.type || "custom:ztm-warsaw-card";
    if (value.direction === "*") value.direction = "";
    delete value.entity;
    if (stops.length !== this.stops.length || stops.some(s => !this.stops.includes(s))) {
      value.entities = this.items.filter(item => stops.includes(item.stop) &&
        (!this.stops.includes(item.stop) || this.config.entities.includes(item.id))).map(item => item.id);
    }
    if (!value.entities || value.entities.join() !== this.config.entities.join()) value.direction = "";
    value.entities ??= [];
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

// The legacy sensor supplies a timestamp for the first departure and Warsaw
// wall times for the next three. Anchor day labels to the first departure,
// even when HA hasn't refreshed the sensor yet at midnight.
function nextInstant(first, attributes, label) {
  const day = attributes[label + ", Departure Day"];
  const firstDay = attributes["Upcoming, Departure Day"];
  const time = attributes[label + ", Departure Time"];
  if (!/^([01]\d|2[0-3]):[0-5]\d$/.test(time)) return NaN;
  if (!["today", "tomorrow"].includes(day) || !["today", "tomorrow"].includes(firstDay)) return NaN;
  const delta = Number(day === "tomorrow") - Number(firstDay === "tomorrow");
  const date = warsaw.format(first).slice(0, 10);
  const local = Date.parse(date + "T" + time + ":00Z") + delta * 86400000;
  // Match Warsaw's summer or winter offset. A skipped spring hour has no
  // match. The existing timetable chooses the first occurrence in autumn.
  for (const offset of [2, 1]) {
    const candidate = local - offset * 3600000;
    if (warsaw.format(candidate) === new Date(local).toISOString().slice(0, 16).replace("T", " ")) {
      return candidate;
    }
  }
  return NaN;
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
    const page = pages.get(entity);
    if (options.realtime !== false && page && page.expires > now && page.rows.length) {
      for (const dep of page.rows) {
        const planned = Date.parse(dep.scheduled);
        const live = !dep.cancelled && dep.estimated != null;
        const at = live ? Date.parse(dep.estimated) : planned;
        const walk = options.walking === false ? 0 : Number(sensor.attributes["Walking time, Minutes"] || 0);
        if (!Number.isFinite(at) || at < now || (!dep.cancelled && at < now + walk * 60000)) continue;
        if (dep.cancelled && options.show_cancelled === false) continue;
        rows.push({ entity, at, planned, live, cancelled: dep.cancelled, headsign: dep.headsign,
          line: String(sensor.attributes["Line, Number"]) });
      }
      continue;
    }
    if (sensor.state === "unknown") continue;
    const first = Date.parse(sensor.state);
    const attrs = sensor.attributes;
    const line = String(attrs["Line, Number"] || "");
    if (!line || !Number.isFinite(first)) {
      unavailable = true;
      continue;
    }
    for (const label of ["Upcoming", "Next 1", "Next 2", "Next 3"]) {
      const at = label === "Upcoming" ? first : nextInstant(first, attrs, label);
      if (at >= now && at >= first) {
        rows.push({ entity, line, at, headsign: attrs[label + ", Headsign"] || "" });
      }
    }
  }
  rows.sort((a, b) => a.at - b.at);
  return { rows: rows.filter(r => !options.direction || r.headsign === options.direction).slice(0, limit), unavailable };
}

function element(tag, className, value) {
  const node = document.createElement(tag);
  node.className = className;
  if (value !== undefined) node.textContent = value;
  return node;
}

const styles = `
    :host {
      display:block;
    }
    .ztm-entry {
      display: flex;
      width: 100%; border: 0; background: transparent; color: inherit;
      cursor: pointer; font: inherit; text-align: left;
      align-items: center;
      justify-content: space-between;
      padding: 9px 0;
      font-size: 1rem;
    }
    .ztm-entry + .ztm-entry {
      border-top: 1px solid var(--divider-color, #e0e0e0);
    }
    .status {
      margin: 0;
      line-height: 1.5;
    }
    .status:only-child {
      padding-top: 16px;
    }
    .ztm-left {
      display: flex;
      align-items: center;
      flex: 1 1 auto;
      min-width: 0;
    }
    .ztm-right {
      display: flex;
      flex: none;
      white-space: nowrap;
      font-variant-numeric: tabular-nums;
      flex-direction: column;
      align-items: flex-end;
      margin-left: 8px;
    }
    .ztm-icon {
      flex: 0 0 24px;
      margin-right: 10px;
    }
    .ztm-line {
      flex: none;
      min-width: 2em;
      text-align: center;
      font-weight: bold;
      margin-right: 8px;
      padding: 2px 6px;
      border-radius: 4px;
      color: white;
      background: #555; /* slightly darker neutral */
    }
    .ztm-direction {
      flex-grow: 1;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
      min-width: 0;
    }

    .compact .ztm-entry { padding-block: 4px; }
    .ztm-right .detail { line-height: 1.35; }
    .ztm-right small:not(.detail) { opacity: 1; font-weight: 500; }
    .ztm-right s { margin-inline-end: 4px; }
    .ztm-right s:only-child { margin-inline-end: 0; }
    .late, .cancelled { color: var(--error-color, #b52727); }
    .early { color: var(--warning-color, #b86900); }
    .on-time { color: var(--success-color, #167342); }
    .actions { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-top: 12px; }
    .actions button { padding: 8px 12px; border: 1px solid var(--divider-color, #999);
      background: transparent; color: inherit; border-radius: 20px; font: inherit; cursor: pointer; }
    .actions a { color: inherit; font-size: .8rem; }
    .actions button:disabled { opacity: .65; }
    .ztm-time {
      font-weight: 600;
      font-size: 1.05em;
    }
    .ztm-right small {
      opacity: 0.75;
      line-height: 1.1;
    }
  `;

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
    const request = ++this.request;
    this.render();
    const pages = new Map();
    let failed = false;
    for (const entity of new Set(this.config.entities)) {
      if (request !== this.request) return;
      try {
        const page = await this._hass.callWS({ type: "ztm_warsaw/board", entity_id: entity });
        pages.set(entity, { rows: page.rows, expires: Date.now() + (120 - page.age) * 1000 });
        if (!page.rows.length) failed = true;
      } catch {
        failed = true;
      }
    }
    if (request !== this.request) return;
    this.busy = false;
    this.failed = failed;
    this.pages = pages;
    this.render();
  }

  constructor() {
    super();
    this.attachShadow({ mode: "open" });
  }

  set hass(value) {
    const old = this._hass;
    this._hass = value;
    if (old && old.user?.id !== value.user?.id) {
      this.request++;
      this.busy = this.failed = false;
      this.pages.clear();
    }
    if (!old || old.user?.id !== value.user?.id || old.language !== value.language ||
        this.config?.entities.some(id => old.states[id] !== value.states[id])) this.render();
  }

  setConfig(config) {
    const entities = configured(config);
    const limit = config.limit ?? 5;
    if (!Array.isArray(entities) || entities.some(id => typeof id !== "string") ||
        !Number.isInteger(limit) || limit < 1) throw new TypeError("ztm-warsaw-card: entities, limit");
    this.request++;
    this.pages.clear();
    this.busy = this.failed = false;
    this.config = { ...defaults, ...config, entities, limit };
    this.render();
  }

  connectedCallback() {
    this.render();
  }

  disconnectedCallback() {
    this.request++;
    this.busy = false;
    clearTimeout(this.timer);
  }

  getCardSize() {
    return this.config?.limit ?? 5;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6, max_columns: 12 };
  }

  render() {
    clearTimeout(this.timer);
    if (!this.isConnected || !this.config || !this._hass) return;
    const now = Date.now();
    const { entities, limit, title } = this.config;
    const { rows, unavailable } = board(this._hass.states, entities, limit, now, this.config, this.pages);
    const t = translate(this._hass);
    const language = this._hass.language?.split("-")[0];
    const strings = messages[language] ?? messages.en;
    const card = document.createElement("ha-card");
    if (title) card.header = title;
    const content = element("div", "card-content");
    if (this.config.compact) content.classList.add("compact");
    for (const row of rows) content.append(this.row(row, now, t));
    if (!entities.length) content.append(element("p", "status", t.select));
    else if (!rows.length || unavailable) content.append(element("p", "status", strings[Number(unavailable)]));
    if (this.config.realtime && entities.length) {
      if (this.failed) content.append(element("p", "status", t.offline));
      const actions = element("div", "actions");
      const check = element("button", "", this.busy ? t.loading : this.pages.size ? t.refresh : t.check);
      check.type = "button";
      check.disabled = Boolean(this.busy);
      check.dataset.key = "refresh";
      check.addEventListener("click", () => this.refresh());
      actions.append(check);
      for (const [name, url] of [["Transitous", "https://transitous.org/sources/"], ["© OpenStreetMap", "https://www.openstreetmap.org/copyright"]]) {
        const a = element("a", "", name);
        a.href = url;
        a.target = "_blank";
        a.rel = "noopener noreferrer";
        actions.append(a);
      }
      content.append(actions);
    }
    card.append(content);
    const focused = this.shadowRoot.activeElement?.dataset.key;
    this.shadowRoot.replaceChildren(element("style", "", styles), card);
    if (focused) Array.from(content.querySelectorAll("button")).find(child => child.dataset.key === focused)?.focus({ preventScroll: true });
    const wake = Math.min(rows.length ? now + 60001 - now % 60000 : Infinity,
      ...Array.from(this.pages.values(), page => page.expires).filter(at => at > now));
    if (Number.isFinite(wake)) this.timer = setTimeout(() => this.render(), wake - now + 1);
  }

  row({ line, at, headsign, entity, planned, live, cancelled }, now, t) {
    const code = /^\d{1,2}$/.test(line) ? "T" : /^\d{3}$/.test(line)
      ? ("45789".includes(line[0]) ? line[0] : "default") : line[0].toUpperCase();
    const button = element("button", "ztm-entry");
    button.type = "button";
    button.dataset.key = entity + "/" + at;
    button.addEventListener("click", () => this.dispatchEvent(new CustomEvent("hass-more-info", {
      bubbles: true, composed: true, detail: { entityId: entity },
    })));
    const left = element("span", "ztm-left");
    const icon = element("ha-icon", "ztm-icon");
    icon.icon = codeToIcon[code] ?? codeToIcon.default;
    const badge = element("span", "ztm-line", line);
    if (this.config.colors) badge.style.background = codeToColor[code] ?? codeToColor.default;
    const direction = element("span", "ztm-direction", "→ " + headsign);
    direction.title = headsign;
    if (this.config.icons) left.append(icon);
    left.append(badge, direction);
    const right = element("span", "ztm-right");
    const minutes = Math.ceil((at - now) / 60000);
    const duration = new Intl.NumberFormat(this._hass.language, { style: "unit", unit: "minute" });
    const time = stamp => warsaw.format(stamp).slice(-5);
    const delta = live ? Math.round((at - planned) / 60000) : 0;
    right.append(element("span", cancelled ? "cancelled" : "ztm-time", cancelled ? t.cancelled : duration.format(minutes)));
    const times = element("small", "detail");
    if (cancelled || (this.config.show_plan && planned && at !== planned)) {
      times.append(element("s", "", time(planned)), " ");
    }
    if (!cancelled) times.append(time(at));
    right.append(times);
    if (live) {
      const status = delta === 0 ? t.onTime : (delta > 0 ? "+" : "") + duration.format(delta);
      right.append(element("small", delta === 0 ? "on-time" : delta > 0 ? "late" : "early", status));
    } else if (!cancelled && this.config.realtime) right.append(element("small", "", t.scheduled));
    button.append(left, right);
    return button;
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
