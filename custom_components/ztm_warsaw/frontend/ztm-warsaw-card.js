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

export function board(states, entities, limit, now) {
  const rows = [];
  let unavailable = false;
  for (const entity of new Set(entities)) {
    const sensor = states[entity];
    if (!sensor || sensor.state === "unavailable") {
      unavailable = true;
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
  return { rows: rows.slice(0, limit), unavailable };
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
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
  }

  set hass(value) {
    const old = this._hass;
    this._hass = value;
    if (!old || old.language !== value.language ||
        this.config?.entities.some(id => old.states[id] !== value.states[id])) this.render();
  }

  setConfig(config) {
    const entities = config.entities ?? (config.entity ? [config.entity] : []);
    const limit = config.limit ?? 5;
    if (!Array.isArray(entities) || !entities.length || entities.some(id => typeof id !== "string") ||
        !Number.isInteger(limit) || limit < 1) throw new TypeError("ztm-warsaw-card: entities, limit");
    this.config = { ...config, entities, limit };
    this.render();
  }

  connectedCallback() {
    this.render();
  }

  disconnectedCallback() {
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
    const { rows, unavailable } = board(this._hass.states, entities, limit, now);
    const language = this._hass.language?.split("-")[0];
    const strings = messages[language] ?? messages.en;
    const card = document.createElement("ha-card");
    if (title) card.header = title;
    const content = element("div", "card-content");
    for (const row of rows) content.append(this.row(row, now));
    if (!rows.length || unavailable) content.append(element("p", "status", strings[Number(unavailable)]));
    card.append(content);
    const focused = this.shadowRoot.activeElement?.dataset.key;
    this.shadowRoot.replaceChildren(element("style", "", styles), card);
    if (focused) Array.from(content.children).find(child => child.dataset.key === focused)?.focus({ preventScroll: true });
    if (rows.length) this.timer = setTimeout(() => this.render(), 60001 - now % 60000);
  }

  row({ line, at, headsign, entity }, now) {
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
    badge.style.background = codeToColor[code] ?? codeToColor.default;
    const direction = element("span", "ztm-direction", "→ " + headsign);
    direction.title = headsign;
    left.append(icon, badge, direction);
    const right = element("span", "ztm-right");
    const minutes = Math.ceil((at - now) / 60000);
    const duration = new Intl.NumberFormat(this._hass.language, { style: "unit", unit: "minute" });
    right.append(element("span", "ztm-time", duration.format(minutes)),
      element("small", "", warsaw.format(at).slice(-5)));
    button.append(left, right);
    return button;
  }
}

if (!customElements.get("ztm-warsaw-card")) {
  customElements.define("ztm-warsaw-card", ZtmWarsawCard);
  window.customCards ??= [];
  if (!window.customCards.some(card => card.type === "ztm-warsaw-card")) {
    window.customCards.push({ type: "ztm-warsaw-card", name: "ZTM Warsaw", preview: true });
  }
}
