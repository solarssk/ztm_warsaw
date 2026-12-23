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
  en: "Title|Stops|Lines|Destination|Departures|Compact layout|Show live predictions|Show cancelled trips|Show scheduled times|Transport icons|Line colours|Allow for walking time|All destinations|Data sources|Cancelled|On time|Live data unavailable|Select a departure sensor",
  pl: "Tytuł|Przystanki|Linie|Kierunek|Liczba odjazdów|Widok kompaktowy|Pokazuj prognozowane odjazdy|Pokaż odwołane kursy|Pokaż godziny rozkładowe|Ikony środków transportu|Kolory linii|Uwzględnij czas dojścia|Wszystkie kierunki|Źródła danych|Odwołany|Punktualnie|Prognozy niedostępne|Wybierz czujnik odjazdów",
  de: "Titel|Haltestellen|Linien|Richtung|Anzahl der Abfahrten|Kompaktansicht|Echtzeitprognosen anzeigen|Ausfälle anzeigen|Planzeiten anzeigen|Verkehrsmittelsymbole|Linienfarben|Fußweg einplanen|Alle Richtungen|Datenquellen|Entfällt|Pünktlich|Keine Echtzeitdaten verfügbar|Abfahrtssensor auswählen",
  fr: "Titre|Arrêts|Lignes|Direction|Nombre de départs|Affichage compact|Afficher les prévisions en temps réel|Afficher les départs supprimés|Afficher les horaires prévus|Icônes de transport|Couleurs des lignes|Tenir compte du trajet à pied|Toutes les directions|Sources des données|Supprimé|À l’heure|Prévisions indisponibles|Sélectionnez un capteur de départs",
  es: "Título|Paradas|Líneas|Dirección|Número de salidas|Vista compacta|Mostrar previsiones en tiempo real|Mostrar salidas canceladas|Mostrar horarios previstos|Iconos de transporte|Colores de las líneas|Incluir el tiempo a pie|Todas las direcciones|Fuentes de datos|Cancelada|En hora|Previsiones no disponibles|Elige un sensor de salidas",
  it: "Titolo|Fermate|Linee|Direzione|Numero di partenze|Vista compatta|Mostra le previsioni in tempo reale|Mostra le corse soppresse|Mostra gli orari programmati|Icone dei mezzi|Colori delle linee|Considera il tempo a piedi|Tutte le direzioni|Fonti dei dati|Soppressa|In orario|Previsioni non disponibili|Scegli un sensore delle partenze",
  uk: "Заголовок|Зупинки|Маршрути|Напрямок|Кількість відправлень|Компактний вигляд|Показувати прогнози в реальному часі|Показувати скасовані рейси|Показувати час за розкладом|Значки транспорту|Кольори маршрутів|Урахувати час до зупинки|Усі напрямки|Джерела даних|Скасовано|Вчасно|Прогнози недоступні|Виберіть сенсор відправлень",
  ru: "Заголовок|Остановки|Маршруты|Направление|Число отправлений|Компактный вид|Показывать прогнозы в реальном времени|Показывать отменённые рейсы|Показывать время по расписанию|Значки транспорта|Цвета маршрутов|Учитывать время до остановки|Все направления|Источники данных|Отменён|Вовремя|Прогнозы недоступны|Выберите датчик отправлений",
};

const fields = ["title", "stops", "entities", "direction", "limit", "compact", "realtime",
  "show_cancelled", "show_plan", "icons", "colors", "walking", "all", "credits", "cancelled",
  "onTime", "offline", "select"];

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

  draw(items, directions) {
    if (!this.isConnected || !this.config || !this._hass) return;
    if (!this.form) {
      this.form = document.createElement("ha-form");
      this.form.addEventListener("value-changed", event => this.change(event));
      this.append(this.form, attribution());
    }
    const t = translate(this._hass);
    this.items = items ?? sources(this._hass);
    directions ??= this.directions();
    this.optionsKey = JSON.stringify([this._hass.language, this.items, directions]);
    const ids = this.config.entities;
    this.stops = [...new Set(this.items.filter(s => ids.includes(s.id)).map(s => s.stop))];
    const stops = new Map(this.items.map(s => [s.stop, s.name]));
    const lines = this.items.filter(s => !this.stops.length || this.stops.includes(s.stop));
    const select = (name, options, multiple) => ({ name, selector: { select: { options, multiple, mode: "dropdown" } } });
    this.form.hass = this._hass;
    this.form.computeLabel = field => t[field.name];
    this.form.schema = [
      { name: "title", selector: { text: {} } },
      select("stops", [...stops].map(([value, label]) => ({ value, label })), true),
      select("entities", lines.map(s => ({ value: s.id, label: s.line + " · " + s.name })), true),
      select("direction", [{value: "*", label: t.all}, ...directions.map(value => ({ value, label: value }))], false),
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
function nextInstant(first, attributes, label, previous) {
  const instant = attributes[label + ", Departure Timestamp"];
  if (instant) return Date.parse(instant);
  const day = attributes[label + ", Departure Day"];
  const firstDay = attributes["Upcoming, Departure Day"];
  const time = attributes[label + ", Departure Time"];
  if (!/^([01]\d|2[0-3]):[0-5]\d$/.test(time)) return Number.NaN;
  if (!["today", "tomorrow"].includes(day) || !["today", "tomorrow"].includes(firstDay)) return Number.NaN;
  const delta = Number(day === "tomorrow") - Number(firstDay === "tomorrow");
  const date = warsaw.format(first).slice(0, 10);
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

function predictedRows(entity, attrs, departures, options, now) {
  const rows = [];
  const walk = options.walking === false ? 0 : Number(attrs["Walking time, Minutes"] || 0);
  for (const dep of departures) {
    const planned = Date.parse(dep.scheduled);
    const live = !dep.cancelled && dep.estimated != null;
    const at = live ? Date.parse(dep.estimated) : planned;
    if (!Number.isFinite(at) || !Number.isFinite(planned) || at < now) continue;
    if (dep.cancelled ? options.show_cancelled === false : at < now + walk * 60000) continue;
    rows.push({ entity, at, planned, live, cancelled: dep.cancelled, headsign: dep.headsign,
      line: String(attrs["Line, Number"]) });
  }
  return rows;
}

function sensorRows(entity, sensor, now) {
  if (sensor.state === "unknown") return [];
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
      rows.push({ entity, line, at, headsign: attrs[label + ", Headsign"] || "" });
    }
  }
  return rows;
}

function mergedRows(entity, sensor, scheduled, page, options, now) {
  if (options.realtime === false || !Number.isFinite(page?.expires) || page.expires <= now || !page.rows.length) return scheduled;
  // Match before filtering so an early or cancelled trip cannot reappear as scheduled.
  const live = predictedRows(entity, sensor.attributes, page.rows, options, now);
  const remaining = [...scheduled];
  for (const dep of page.rows) {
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
    const scheduled = sensorRows(entity, sensor, now);
    if (!scheduled) unavailable = true;
    rows.push(...mergedRows(entity, sensor, scheduled ?? [], pages.get(entity), options, now));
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

function attribution() {
  const links = element("small", "credits");
  for (const [name, url] of [["Transitous", "https://transitous.org/sources/"], ["© OpenStreetMap", "https://www.openstreetmap.org/copyright"]]) {
    const a = element("a", "", name);
    a.href = url;
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    a.style.color = "var(--primary-text-color, inherit)";
    if (links.children.length) links.append(" · ");
    links.append(a);
  }
  return links;
}

function lineCode(line) {
  if (/^\d{1,2}$/.test(line)) return "T";
  if (/^\d{3}$/.test(line) && !"45789".includes(line[0])) return "default";
  return line[0].toUpperCase();
}

function deviation(delta, duration, t) {
  if (delta === 0) return element("small", "on-time", t.onTime);
  const prefix = delta > 0 ? "+" : "";
  return element("small", delta > 0 ? "late" : "early", prefix + duration.format(delta));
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
    .summary { display:flex; align-items:baseline; gap:6px; }
    details { text-align:end; }
    .card-content > details { margin: -4px -6px -12px 0; }
    .card-content > details summary { --mdc-icon-size: 18px; }
    .card-content > details[open] { margin-bottom:0; }
    .heading { display:flex; align-items:center; justify-content:space-between; gap:8px; }
    .heading h2 { font-size:var(--ha-card-header-font-size, 1.4rem); margin:0; font-weight:400;
      white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
    summary { cursor:pointer; display:inline-flex; padding:6px; color:var(--secondary-text-color, #727272); }
    summary::-webkit-details-marker { display:none; }
    .credits:not([hidden]) { display:block; line-height:1.8; text-align:end; }
    .ztm-time {
      font-weight: 600;
      font-size: 1.05em;
    }
    .ztm-right .detail {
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
    const pages = new Map();
    let failed = false;
    for (const entity of new Set(this.config.entities)) {
      if (request !== this.request) return;
      try {
        const page = await this._hass.callWS({ type: "ztm_warsaw/board", entity_id: entity });
        pages.set(entity, { rows: page.rows, expires: Date.now() + (120 - page.age) * 1000 });

      } catch {
        failed = true;
      }
    }
    if (request !== this.request) return;
    this.busy = false;
    this.failed = failed;
    this.pages = pages;
    this.render();
    this.schedule();
  }

  constructor() {
    super();
    this.attachShadow({ mode: "open" });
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
    const changed = !old || old.user?.id !== value.user?.id;
    if (changed) {
      this.request++;
      this.busy = this.failed = false;
      this.pages.clear();
    }
    if (changed) this.sync();
    else if (old.language !== value.language ||
        this.config?.entities.some(id => old.states[id] !== value.states[id])) this.render();
  }

  setConfig(config) {
    const entities = configured(config);
    const limit = config.limit ?? 5;
    if (!Array.isArray(entities) || entities.some(id => typeof id !== "string") ||
        !Number.isInteger(limit) || limit < 1) throw new TypeError("ztm-warsaw-card: entities, limit");
    const restart = this.config?.entities.join() !== entities.join() ||
      this.config.realtime !== (config.realtime ?? defaults.realtime);
    this.config = { ...defaults, ...config, entities, limit };
    if (!restart) {
      this.render();
      return;
    }
    this.pages.clear();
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
    this.render();
    if (!this.isConnected || !this._hass || !this.config?.realtime || !this.config.entities.length) return;
    if (this.inView && !document.hidden) void this.refresh();
  }

  schedule() {
    clearTimeout(this.poll);
    if (!this.inView || document.hidden || !this.config.realtime) return;
    const remaining = Array.from(this.pages.values(), page => page.expires - Date.now() - 15000);
    this.poll = setTimeout(() => this.refresh(), Math.max(15000, Math.min(90000, ...remaining)));
  }

  getCardSize() {
    return this.config?.limit ?? 5;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6, max_columns: 12 };
  }

  heading(content, title, t) {
    const header = element("div", "heading");
    if (title) header.append(element("h2", "", title));
    if (this.config.realtime && this.config.entities.length) {
      const details = element("details", "");
      details.open = this.creditsOpen ?? false;
      const summary = element("summary", "");
      summary.title = t.credits;
      summary.ariaLabel = t.credits;
      summary.dataset.key = "credits";
      const icon = element("ha-icon", "");
      icon.icon = "mdi:information-outline";
      summary.append(icon);
      details.append(summary);
      details.addEventListener("toggle", () => {
        this.creditsOpen = details.open;
        links.hidden = !details.open;
      });
      const links = attribution();
      links.hidden = !details.open;
      if (title) header.append(details);
      else content.append(details);
      content.append(links);
    }
    if (title) content.prepend(header);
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
    const content = element("div", "card-content");
    if (this.config.compact) content.classList.add("compact");
    if (title) this.heading(content, title, t);
    for (const row of rows) content.append(this.row(row, now, t));
    if (!entities.length) content.append(element("p", "status", t.select));
    else if (!rows.length || unavailable) content.append(element("p", "status", strings[Number(unavailable)]));
    if (this.failed) content.append(element("p", "status", t.offline));
    if (!title) this.heading(content, title, t);
    card.append(content);
    const focused = this.shadowRoot.activeElement?.dataset.key;
    this.shadowRoot.replaceChildren(element("style", "", styles), card);
    if (focused) Array.from(content.querySelectorAll("button,summary")).find(child => child.dataset.key === focused)?.focus({ preventScroll: true });
    const wake = Math.min(rows.length ? now + 60001 - now % 60000 : Infinity,
      ...Array.from(this.pages.values(), page => page.expires).filter(at => at > now));
    if (this.inView && !document.hidden && Number.isFinite(wake)) this.timer = setTimeout(() => this.render(), wake - now + 1);
  }

  row({ line, at, headsign, entity, planned, live, cancelled }, now, t) {
    const code = lineCode(line);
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
    const summary = element("span", "summary");
    if (live) summary.append(deviation(delta, duration, t));
    const countdown = cancelled ? t.cancelled : duration.format(minutes);
    summary.append(element("span", cancelled ? "cancelled" : "ztm-time", countdown));
    right.append(summary);
    const times = element("small", "detail");
    if (cancelled || (this.config.show_plan && planned && at !== planned)) {
      times.append(element("s", "", time(planned)), " ");
    }
    if (!cancelled) times.append(time(at));
    right.append(times);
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
