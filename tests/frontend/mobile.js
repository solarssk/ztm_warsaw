// A real Sections host and the bundled card, with synthetic local data only.
await import("/panel.js");
await globalThis.loadPanel();
await import("/card.js");

const start = Date.parse("2026-12-30T22:40Z");
const sensor = "sensor.local_test";
const pin = "geo_location.local_test";
const trip = "test-trip";
let now = start;
let calls = 0;
Date.now = () => now;
const stamp = minutes => new Date(start + minutes * 60000).toISOString();
const frame = () => new Promise(resolve => requestAnimationFrame(resolve));
const check = (ok, message) => { if (!ok) throw new Error(message); };

// No tile server. Test the real map handoff, lifetime and removal of the requested marker.
window.loadCardHelpers = async () => ({
  createCardElement(config) {
    const map = document.createElement("div");
    map.dataset.marker = config.entities.join(",");
    return map;
  },
});

function fixture(mode) {
  const at = stamp(mode === "tomorrow" ? 29 : 10);
  const state = {offline:"unavailable", empty:"unknown"}[mode] ?? at;
  const attributes = {
    "Line, Number":"101", "Stop, Name":"Test", "Stop, ID":"TEST", "Stop, Number":"01",
    "Upcoming, Headsign":mode === "empty" ? "No service" : "Centrum",
  };
  const states = {[sensor]:{state, attributes}};
  const row = {trip, headsign:"Centrum", scheduled:at, gps:{entity:pin, trip}};
  if (mode === "live") row.zbiorkom = {estimated:at, cancelled:false};
  return {
    language:"en", locale:{language:"en"}, localize:key=>key, config:{state:"RUNNING"}, entities:{},
    user:{id:"local"}, connection:{}, states,
    async callWS(message) {
      check(message.type === "ztm_warsaw/board" && message.entity_id === sensor, "Unexpected request");
      calls++;
      return {age:0, rows:mode === "empty" ? [] : [row]};
    },
  };
}

function position() {
  return {state:"1", attributes:{
    "Trip ID":trip, "Position time":new Date(now).toISOString(), "Vehicle number":"TEST",
    Line:"101", source:"ztm_warsaw",
  }};
}

let host, card, hass, height;

async function settle() {
  await host.updateComplete;
  for (let i = 0; i < 3; i++) await frame();
}

async function mount({width, size}) {
  now = start;
  document.body.style.margin = "0";
  document.body.style.width = width + "px";
  host = document.createElement("hui-card");
  host.layout = "sections";
  hass = fixture("offline");
  host.hass = hass;
  host.config = {type:"custom:ztm-warsaw-card", entities:[sensor], limit:3,
    ...(size === "board" ? {} : {tile:true, tile_size:size})};
  document.body.append(host);
  await settle();
  card = host.querySelector("ztm-warsaw-card");
  check(card?.shadowRoot && card.inView, "Card not mounted in Sections");
  const shell = card.shadowRoot.querySelector("ha-card");
  height = shell.offsetHeight;
  check(height > 0 && shell.offsetWidth <= width + 1, "Invalid Sections dimensions");
}

async function change(mode) {
  hass = fixture(mode);
  host.hass = hass;
  await settle();
}

function layout(size, label) {
  const root = card.shadowRoot;
  const box = root.querySelector(size === "board" ? ".departures" : ".tile-button");
  const actual = root.querySelector("ha-card").offsetHeight;
  check(actual === height, label + " changed height " + height + " -> " + actual);
  check(box?.clientWidth && box.clientHeight && box.scrollWidth <= box.clientWidth + 1 &&
    box.scrollHeight <= box.clientHeight + 1, label + " overflow");
  return box;
}

async function exercise({width, size, dark, largeText}) {
  const style = document.documentElement.style;
  style.colorScheme = dark ? "dark" : "light";
  style.fontFamily = "Arial, sans-serif";
  style.setProperty("--secondary-text-color", dark ? "#bdbdbd" : "#555");
  style.setProperty("--primary-color", dark ? "#80caff" : "#0063ad");
  style.setProperty("--primary-text-color", dark ? "#fff" : "#101010");
  style.setProperty("--ha-card-background", dark ? "#101010" : "#fff");
  await mount({width, size});
  const tile = size !== "board";
  check(layout(size, "offline").textContent.includes(tile ? "No data" : "Departure data unavailable"), "Offline");
  await change("empty");
  const empty = layout(size, "no service");
  check(empty.textContent.includes(size === "small" ? "No departures" : "That’s all for today"), "No service: " + empty.textContent);
  await change("tomorrow");
  const next = layout(size, "tomorrow");
  check(next.textContent.includes("00:09"), "Missing next-day time: " + next.textContent);
  if (!tile) check(next.textContent.includes("Tomorrow"), "Missing next-day label");
  await change("today");
  const box = layout(size, "recovery");
  check(!box.querySelector(".gps"), "GPS before the observation");
  hass = {...hass, states:{...hass.states, [pin]:position()}};
  host.hass = hass;
  await settle();
  const button = tile ? box : box.querySelector("button.ztm-entry");
  const clock = button.querySelector(tile ? ".tile-time" : ".clock");
  const direction = button.querySelector(".ztm-direction");
  if (largeText) {
    // The card uses px. Increase actual rendered fields instead of just the root em.
    for (const field of [direction, clock]) {
      const px = parseFloat(getComputedStyle(field).fontSize);
      field.style.fontSize = px * 1.25 + "px";
      check(parseFloat(getComputedStyle(field).fontSize) > px, "Text was not enlarged");
    }
  }
  check(layout(size, "late GPS").querySelector(".gps")?.offsetWidth, "No GPS after observation");
  check(button.offsetHeight >= 44 && direction.offsetWidth && clock.offsetWidth, "Missing tap target or content");
  check(clock.scrollWidth <= clock.clientWidth + 1, "Time clipped");
  check(!card.shadowRoot.querySelector(".provider-link,.on-time"), "Missing live data looked confirmed");
  check(box.textContent.includes("23:50"), "Scheduled time missing");
  return height;
}

async function live({size}) {
  await change("live");
  hass = {...hass, states:{...hass.states, [pin]:position()}};
  host.hass = hass;
  await settle();
  const box = layout(size, "live");
  const before = card.pages.get(sensor);
  const primary = {...before.rows[0], estimated:stamp(10 + 4/60)};
  const brief = {...before, rows:[primary]};
  card.pages.set(sensor, brief);
  card.render();
  await settle();
  check(!card.frame.querySelector(".provider-link,footer,.late,.early") && box.querySelector(".on-time")?.offsetWidth,
    "Unexpected attribution or seconds in the default view");
  card.pages.set(sensor, {...before, rows:[{...primary,scheduled:stamp(-1),estimated:stamp(35/60)}]});
  card.render();
  await settle();
  const delay = layout(size, "primary delay").querySelector(".late");
  check(delay?.offsetWidth && delay.textContent === "+1 min" && !card.frame.querySelector(".provider-link"),
    "Delay does not match the clocks or has extra text");
  card.pages.set(sensor, {...before, rows:[{...before.rows[0], zbiorkom:{estimated:stamp(14)}}]});
  card.render();
  await settle();
  const credited = layout(size, "supplemental delay");
  check(credited.textContent.includes("23:54"), "Supplemental delay missing");
  const source = card.frame.querySelector(".board-source");
  if (size === "board") {
    check(source?.offsetWidth, "Missing board source");
    const original = card.config;
    card.config = {...original, compact:true, limit:1};
    card.render();
    await settle();
    const list = card.frame.querySelector(".fixed");
    const credit = card.frame.querySelector(".board-source");
    check(list.clientHeight >= 48 && list.scrollHeight <= list.clientHeight &&
      credit?.offsetWidth && credit.getBoundingClientRect().top >= list.getBoundingClientRect().bottom,
      "Compact single row overlaps its source");
    const compactHeight = card.frame.offsetHeight;
    card.pages.set(sensor, brief);
    card.render();
    await settle();
    check(card.frame.offsetHeight === compactHeight, "Credit resized compact board");
    card.config = original;
  } else {
    check(!source && !card.frame.textContent.includes("zbiorkom.live") &&
      credited.offsetHeight === card.frame.offsetHeight, "Extra tile footer or reduced button height");
  }
  card.pages.set(sensor, before);
  card.render();
  await settle();
  check(!card.frame.querySelector(".early,.late") && Boolean(card.frame.querySelector("a")) === (size === "board") &&
    box.querySelector(".on-time")?.offsetWidth && box.textContent.includes("23:50"),
    "Incorrect punctuality indicator or unexpected credit");
}

async function expire() {
  // Switch GPS providers without changing the forecast attribution.
  const backup = position();
  backup.attributes["Trip match"] = "schedule";
  hass = {...hass, states:{...hass.states, [pin]:backup}};
  host.hass = hass;
  await settle();
  check(card.frame.querySelector(".gps")?.offsetWidth && card.frame.querySelectorAll("a").length === Number(!card.config.tile),
    "Switching GPS feeds hid the pin or added a dashboard link");
  const marker = card.shadowRoot.querySelector("[data-marker]");
  check(marker?.dataset.marker === pin, "Wrong map selection");
  const source = card.dialog.querySelector(".provider-link");
  check(source?.href === "https://zbiorkom.live/" && card.dialog.textContent.includes("On time"),
    "Missing credited prediction in trip details");
  const indicator = source.querySelector("ha-icon");
  check(getComputedStyle(source).textDecorationLine === "none" && source.offsetHeight >= 24 &&
    indicator?.icon === "mdi:open-in-new" && indicator.offsetWidth > 0, "Missing external link styling");
  const map = marker.parentElement;
  const toggle = card.dialog.querySelector(".fleet-toggle");
  const meta = card.dialog.querySelector(".vehicle-info .map-meta");
  const match = meta?.querySelector(".map-match");
  check(toggle && match && meta.querySelector("a.provider-link")?.href === "https://zbiorkom.live/", "Missing compact map metadata or fleet control");
  // A dialog can still be scaling into view when its slotted map connects.
  // Wait for the final size before comparing the actual on-screen bounds.
  for (let i = 0; i < 60 && toggle.getBoundingClientRect().height < toggle.offsetHeight; i++) await frame();
  const mapBox = map.getBoundingClientRect();
  const markerBox = marker.getBoundingClientRect();
  const toggleBox = toggle.getBoundingClientRect();
  check(mapBox.width > 0 && Math.abs(mapBox.height / mapBox.width - 9 / 16) < 0.02, "Wrong map aspect ratio");
  check(Math.abs(markerBox.width - mapBox.width) <= 1 && Math.abs(markerBox.height - mapBox.height) <= 1, "Map does not fill its slot");
  check(Math.abs(toggleBox.width - mapBox.width) <= 1 && mapBox.width <= innerWidth, "Map or fleet button overflow");
  check(mapBox.top - toggleBox.bottom >= 10, "Fleet control gap " + (mapBox.top - toggleBox.bottom));
  check(toggleBox.height >= 44, "Fleet control height " + toggleBox.height);
  check(parseFloat(getComputedStyle(match).fontSize) <= 13 &&
    parseFloat(getComputedStyle(match).fontSize) < parseFloat(getComputedStyle(meta.parentElement).fontSize), "Match note is styled as a heading");
  check(meta.scrollWidth <= meta.clientWidth + 1, "Map metadata overflow");
  now += 90000;
  card.render();
  await settle();
  check(!marker.isConnected && !card.map && !card.shadowRoot.querySelector(".gps,[data-marker]"), "Stale marker");
  check(card.dialog?.textContent.includes("No confirmed GPS"), "Missing GPS expiry notice");
}

async function remove() {
  host.remove();
  await frame();
  check(!card.isConnected && !document.querySelector("hui-card"), "Retained host");
  host = card = hass = undefined;
}

// Capture each assignment before a later render can overwrite the handle.
function trackTimers() {
  const prototype = customElements.get("ztm-warsaw-card").prototype;
  const fields = ["timer", "poll"];
  const active = new Set();
  for (const field of fields) {
    check(!(field in prototype), "Unexpected timer descriptor");
    const values = new WeakMap();
    Object.defineProperty(prototype, field, {
      configurable:true,
      get() { return values.get(this); },
      set(id) {
        values.set(this, id);
        if (id != null) active.add(id);
      },
    });
  }
  const schedule = window.setTimeout;
  const cancel = window.clearTimeout;
  window.setTimeout = (fn, delay, ...args) => {
    const id = schedule(() => {
      active.delete(id);
      fn(...args);
    }, delay);
    return id;
  };
  window.clearTimeout = id => {
    active.delete(id);
    cancel(id);
  };
  return {
    count: () => active.size,
    restore() {
      for (const field of fields) Reflect.deleteProperty(prototype, field);
      window.setTimeout = schedule;
      window.clearTimeout = cancel;
    },
  };
}

function checkSupersededHandle(timers) {
  const probe = document.createElement("ztm-warsaw-card");
  const wake = () => probe.render();
  const first = setTimeout(wake, 60000);
  probe.timer = first;
  probe.timer = setTimeout(wake, 60000);
  probe.poll = setTimeout(wake, 60000);
  try {
    check(timers.count() === 3, "Missed a superseded timer");
    probe.stop();
    check(timers.count() === 1, "Lost the leaked timer on stop");
  } finally {
    clearTimeout(first);
    clearTimeout(probe.timer);
    clearTimeout(probe.poll);
  }
  check(timers.count() === 0, "Probe cleanup failed");
}

async function visibility(shown) {
  host.style.display = shown ? "" : "none";
  for (let i = 0; i < 60 && card.inView !== shown; i++) await frame();
  check(card.inView === shown, "Intersection did not change");
  await settle();
}

async function lifecycle() {
  const timers = trackTimers();
  calls = 0;
  let renders = 0;
  let detachedSyncs = 0;
  try {
    checkSupersededHandle(timers);
    for (let cycle = 0; cycle < 5; cycle++) {
      await mount({width:320, size:"board"});
      await change("today");
      const button = card.shadowRoot.querySelector("button.ztm-entry");
      check(button && timers.count() === 2, "Expected render and poll timers");
      const before = calls;
      const render = card.render.bind(card);
      card.render = () => { renders++; render(); };
      const count = renders;
      for (let i = 0; i < 10; i++) {
        host.hass = {...hass, states:{...hass.states}};
        await host.updateComplete;
      }
      await settle();
      check(calls === before && renders === count && button.isConnected, "Unchanged data caused work");
      await visibility(false);
      check(timers.count() === 0, "Hidden card still ticking");
      await visibility(true);
      check(calls === before && timers.count() === 2, "Fresh page not reused");
      await change("today");  // new connection, same departure
      check(calls === before + 1 && timers.count() === 2, "Reconnect duplicated or missed an update");
      const sync = card.sync.bind(card);
      card.sync = () => { detachedSyncs++; sync(); };
      await remove();
      document.dispatchEvent(new Event("visibilitychange"));
      check(!button.isConnected && timers.count() === 0 && !detachedSyncs, "Retained UI or listener");
    }
    check(calls === 10, "Unexpected board request count " + calls);
    return {cycles:5, calls, unchangedUpdates:50, unchangedRenders:0, detachedSyncs,
      timersAfterRemoval:timers.count(), mountedHosts:document.querySelectorAll("hui-card").length};
  } finally {
    timers.restore();
  }
}

window.lab = {exercise, live, expire, remove, lifecycle};
