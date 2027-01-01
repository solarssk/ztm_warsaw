// Run with node --test tests/frontend/card.test.mjs. No browser or HA connection needed.
import assert from "node:assert/strict";
import test from "node:test";

// Minimal DOM surface for testing the card's public events and rendered text
// without bringing a browser or a package manager into the offline suite.
class Element extends EventTarget {
  children = [];
  dataset = {};
  style = {
    getPropertyValue(key) { return this[key] ?? ""; },
    setProperty(key, value) { this[key] = value; },
  };
  attachShadow() { this.shadowRoot = new Element(); }
  querySelectorAll(tag) { return this.all().filter(n => n.tag === tag); }
  focus(options) { this.focusOptions = options; }
  remove() {
    const siblings = this.parent.children;
    assert.ok(siblings.includes(this));
    siblings.splice(siblings.indexOf(this), 1);
    this.parent = undefined;
  }
  insertBefore(node, next) {
    if (node.parent) node.remove();
    node.parent = this;
    this.children.splice(next ? this.children.indexOf(next) : this.children.length, 0, node);
  }
  append(...items) { this.children.push(...items); }
  replaceChildren(...items) { this.children = items; }
  all() { return [this, ...this.children.flatMap(n => typeof n === "string" ? [] : n.all())]; }
  text() { return this.all().map(n => n.textContent).filter(Boolean).join(" "); }
}
globalThis.HTMLElement = Element;
globalThis.window = {customCards:[{type:"unrelated-test-card"}]};
const tags = new Map();
globalThis.customElements = { get: key => tags.get(key), define: (key, cls) => tags.set(key, cls) };
globalThis.document = Object.assign(new EventTarget(), {
  createElement(tag) {
    const Type = tags.get(tag) || Element;
    const element = new Type();
    element.tag = tag;
    return element;
  },
});
const { board, sources } = await import("../../custom_components/ztm_warsaw/frontend/ztm-warsaw-card.js");

function sensor(line, state, time, day = "today") {
  return { state, attributes: {
    friendly_name: "Przystanek", "Line, Number": line, "Upcoming, Headsign": "Test A",
    "Upcoming, Departure Day": "today", "Next 1, Departure Day": day,
    "Next 1, Departure Time": time, "Next 1, Headsign": "Test B",
  }};
}

test("element queries skip text nodes between departure controls", () => {
  const parent = document.createElement("div");
  const button = document.createElement("button");
  parent.append("Next departures", button);
  assert.deepEqual(parent.querySelectorAll("button"), [button]);
});

test("single and multiple entity configs work without mutating Lovelace", () => {
  const Card = tags.get("ztm-warsaw-card");
  const card = new Card();
  card.setConfig(Object.freeze({entity: "sensor.a"}));
  assert.deepEqual(card.config.entities, ["sensor.a"]);
  card.setConfig({entities: ["sensor.a", "sensor.b"], limit: 4});
  assert.equal(card.config.limit, 4);
  assert.throws(() => card.setConfig({entities: "sensor.a"}));
});

test("sort before limiting, use line attributes and keep distinct destinations", () => {
  const states = {
    a: sensor("N00", "2026-12-23T23:59:00+01:00", "00:03", "tomorrow"),
    b: sensor("000", "2026-12-23T23:57:00+01:00", "00:15", "tomorrow"),
  };
  const page = board(states, ["a", "a", "b"], 3, Date.parse("2026-12-23T22:56Z"));
  assert.deepEqual(page.rows.map(r => [r.line, r.headsign]), [
    ["000", "Test A"], ["N00", "Test A"], ["N00", "Test B"],
  ]);
  assert.equal(page.rows[2].at, Date.parse("2026-12-23T23:03Z"));
});

test("do not move stale departures to tomorrow or show old unavailable attributes", () => {
  const states = { a: sensor("000", "2026-12-23T12:00Z", "13:10"), b: sensor("001", "unavailable", "15:00") };
  const now = Date.parse("2026-12-23T12:20Z");
  assert.deepEqual(board(states, ["a", "b"], 4, now), { rows: [], unavailable: true });
  assert.equal(board({a: {state: "unknown"}}, ["a"], 4, now).unavailable, true);
});

test("Warsaw spring gap and autumn fold match the legacy sensor", () => {
  const spring = sensor("N00", "2026-03-29T00:55Z", "02:20");
  const autumn = sensor("N00", "2026-10-24T23:55Z", "02:20");
  assert.equal(board({spring}, ["spring"], 4, Date.parse(spring.state)).rows.length, 1);
  assert.equal(board({autumn}, ["autumn"], 4, Date.parse(autumn.state)).rows[1].at, Date.parse("2026-10-25T00:20Z"));
});

const now = Date.parse("2026-01-03T07:15:00Z");
const at = minutes => new Date(now + minutes * 60000).toISOString();
const states = { demo: sensor("000", at(10), "09:30") };
const sample = new Map([["demo", {expires: now + 60000, rows: [
  {scheduled: at(-3), estimated: at(8), headsign: "A"},
  {scheduled: at(6), estimated: at(4), headsign: "B"},
  {scheduled: at(2), estimated: null, headsign: "C", cancelled: true},
  {scheduled: at(9), estimated: null, headsign: "D"},
  {scheduled: at(10), estimated: at(10), headsign: "E"},
]}]]);

test("predictions reorder the board, including delayed trips past their scheduled time", () => {
  const page = board(states, ["demo"], 5, now, {}, sample);
  assert.deepEqual(page.rows.map(r => r.headsign), ["C","B","A","D","E"]);
  assert.equal(page.rows[0].cancelled, true);
  assert.equal(page.rows[3].live, false);
  assert.equal(page.rows[4].live, true);
  assert.equal(board(states, ["demo"], 1, now, {show_cancelled:false}, sample).rows[0].headsign,"B");
  assert.equal(board(states, ["demo"], 1, now, {direction:"A"}, sample).rows[0].at, now+480000);
});

test("walk filtering uses live departure and expired estimates revert to sensor data", () => {
  const data = structuredClone(states);
  data.demo.attributes["Walking time, Minutes"] = 5;
  assert.equal(board(data, ["demo"], 1, now, {show_cancelled:false}, sample).rows[0].headsign,"A");
  assert.equal(board(data, ["demo"], 1, now+60001, {}, sample).rows[0].headsign,"Test A");
});

test("picker chooses the first configured pole and ignores unrelated sensors", () => {
  const Card = tags.get("ztm-warsaw-card");
  const data = structuredClone(states.demo);
  Object.assign(data.attributes, {"Stop, ID":"TEST","Stop, Number":"01"});
  const hass = {states:{"sensor.a":data,"sensor.b":data,"sensor.other":states.demo}};
  assert.deepEqual(Card.getStubConfig(hass).entities, ["sensor.a","sensor.b"]);
  assert.deepEqual(Card.getStubConfig({states:{}}).entities, []);
  assert.ok(tags.has("ztm-warsaw-editor"));
  assert.deepEqual(window.customCards.map(card=>card.type), ["unrelated-test-card","ztm-warsaw-card"]);
});

test("editor changes the chosen pole without persisting form-only fields", () => {
  const Card = tags.get("ztm-warsaw-card");
  const editor = Card.getConfigElement();
  const data = structuredClone(states.demo);
  Object.assign(data.attributes, {"Stop, ID":"TEST","Stop, Number":"01"});
  const other = structuredClone(data);
  other.attributes["Stop, Number"] = "02";
  editor.hass = {language:"pl", states:{"sensor.a":data,"sensor.b":other}};
  editor.setConfig({entity:"sensor.a",direction:"Test A"});
  editor.isConnected = true;
  editor.connectedCallback();
  const form = editor.forms.get("stops");
  assert.equal(form.computeLabel(form.schema[0]), "Przystanki");
  assert.deepEqual(form.data.stops, ["TEST/01"]);
  let change;
  editor.addEventListener("config-changed", event => { change = event.detail.config; });
  form.dispatchEvent(new CustomEvent("value-changed", {
    detail: {value:{...form.data, stops:["TEST/02"]}},
  }));
  assert.deepEqual(change.entities, ["sensor.b"]);
  assert.equal(change.direction, "");
  assert.equal("entity" in change || "stops" in change, false);
  assert.equal(change.type, "custom:ztm-warsaw-card");
});

test("source links stay visible outside collapsed settings and follow the editor language", () => {
  const editor = document.createElement("ztm-warsaw-editor");
  editor.isConnected = true;
  editor.setConfig({entity:"demo"});
  editor.hass = {language:"pl", states};
  const [credits] = editor.shadowRoot.querySelectorAll("nav");
  assert.equal(credits.ariaLabel, "Źródła danych");
  assert.equal(credits.children[0].textContent, "Źródła danych");
  assert.ok(editor.shadowRoot.querySelectorAll("details").every(group => !group.all().includes(credits)));
  const links = credits.querySelectorAll("a");
  assert.deepEqual(links.map(a => [a.textContent, a.href]), [
    ["Transitous", "https://transitous.org/sources/"],
    ["© OpenStreetMap", "https://www.openstreetmap.org/copyright"],
  ]);
  for (const link of links) {
    assert.equal(link.target, "_blank");
    assert.equal(link.rel, "noopener noreferrer");
    assert.equal(link.children[0].icon, "mdi:open-in-new");
    assert.equal(link.children[0].ariaHidden, "true");
  }
  editor.hass = {language:"en", states};
  assert.equal(credits.ariaLabel, "Data sources");
  assert.equal(credits.children[0].textContent, "Data sources");
  assert.deepEqual(editor.shadowRoot.querySelectorAll("a"), links);
});

test("the same line at two poles stays distinguishable without repeating single-pole labels", () => {
  const editor = document.createElement("ztm-warsaw-editor");
  editor.isConnected = true;
  const pole = number => ({...states.demo, attributes:{
    ...states.demo.attributes, "Stop, ID":"TEST", "Stop, Number":number, "Stop, Name":"Test",
  }});
  editor.hass = {language:"pl", states:{"sensor.a":pole("01"),"sensor.b":pole("02")}};
  editor.setConfig({entity:"sensor.a"});
  const lines = editor.forms.get("entities");
  const options = () => lines.schema[0].selector.select.options;
  assert.deepEqual(options(), [{label:"000",value:"sensor.a"}]);
  editor.forms.get("stops").dispatchEvent(new CustomEvent("value-changed", {
    detail:{value:{stops:["TEST/01","TEST/02"]}},
  }));
  assert.deepEqual(options(), [
    {label:"000, Test 01",value:"sensor.a"}, {label:"000, Test 02",value:"sensor.b"},
  ]);
  assert.deepEqual(lines.data.entities, ["sensor.a","sensor.b"]);
  lines.dispatchEvent(new CustomEvent("value-changed", {detail:{value:{entities:["sensor.b"]}}}));
  assert.deepEqual(options(), [{label:"000",value:"sensor.b"}]);
  assert.deepEqual(editor.forms.get("stops").data.stops, ["TEST/02"]);
});

test("automatic redraw restores keyboard focus only on the same departure without scrolling", t => {
  t.mock.method(Date, "now", () => now);
  const card = document.createElement("ztm-warsaw-card");
  t.after(() => card.disconnectedCallback());
  card.hass = {states};
  card.setConfig({entity:"demo", realtime:false});
  card.isConnected = true;
  card.connectedCallback();
  const buttons = () => card.shadowRoot.querySelectorAll("button");
  const second = buttons()[1];
  card.shadowRoot.activeElement = second;
  card.render();
  assert.equal(buttons()[1], second);
  assert.equal(card.shadowRoot.activeElement, second);
  assert.equal(second.focusOptions, undefined);
  assert.equal(buttons()[0].focusOptions, undefined);
  card.setConfig({entity:"demo", realtime:false, limit:1});
  assert.equal(buttons().length, 1);
  assert.equal(buttons()[0].focusOptions, undefined);
});

test("visible card automatically shows distinct statuses, opens trip details and falls back on failure", async t => {
  t.mock.method(Date, "now", () => now);
  const card = document.createElement("ztm-warsaw-card");
  t.after(() => card.disconnectedCallback());
  card.hass = {language:"pl", states, callWS:async message => {
    assert.deepEqual(message, {type:"ztm_warsaw/board",entity_id:"demo"});
    return {age:0, rows:sample.get("demo").rows};
  }};
  card.setConfig({entity:"demo", title:"Test", compact:true});
  card.isConnected = true;
  card.connectedCallback();
  const rows = () => card.shadowRoot.all().filter(n => n.className === "ztm-entry");
  assert.equal(rows().length, 2);
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(rows().length, 5);
  for (const [index, label] of ["Odwołany","-2 min","+11 min","9 min","10 min"].entries()) {
    assert.ok(rows()[index].text().includes(label), rows()[index].text());
  }
  const dot = rows()[4].all().find(n => n.className === "on-time");
  assert.equal(dot.ariaLabel, "Punktualnie");
  assert.equal(rows()[3].all().some(n => n.className === "on-time"), false);
  assert.equal(rows()[2].all().find(n => n.tag === "s").textContent, "08:12");
  assert.equal(rows()[2].all().find(n => n.className === "clock").textContent, "08:23");
  for (const row of rows()) {
    assert.equal(row.all().find(n => n.className === "trip").children.length, 2);
    assert.ok(!row.text().includes("Punktualnie"));
    assert.ok(!row.text().includes("Rozkład"));
  }
  assert.equal(card.shadowRoot.all().filter(n => n.tag === "button").length, 5);
  assert.equal(card.shadowRoot.all().filter(n => n.tag === "a").length, 0);
  const opened = t.mock.fn();
  card.addEventListener("hass-more-info", opened);
  rows()[2].dispatchEvent(new Event("click"));
  assert.equal(opened.mock.callCount(), 0);
  assert.equal(card.dialog.open, true);
  assert.match(card.dialog.text(), /Prognoza 08:23 Plan 08:12 \+11 min 8 min Brak potwierdzonej pozycji GPS/);
  card.dialog.dispatchEvent(new Event("closed"));
  assert.equal(card.dialog.open, false);
  rows()[0].dispatchEvent(new Event("click"));
  assert.match(card.dialog.text(), /Odwołany/);
  card.hass = {language:"pl", states, callWS:async () => { throw new Error("offline"); }};
  await card.refresh();
  assert.equal(rows().length, 2);
  assert.ok(card.shadowRoot.text().includes("Prognozy niedostępne"));
});

test("changing configuration discards an outstanding response", async () => {
  const card = document.createElement("ztm-warsaw-card");
  const pending = Promise.withResolvers();
  card.hass = {states, callWS:() => pending.promise};
  card.setConfig({entity:"demo"});
  const request = card.refresh();
  card.setConfig({entities:[]});
  pending.resolve({age:0, rows:sample.get("demo").rows});
  await request;
  assert.equal(card.pages.size, 0);
  assert.equal(card.busy, false);
});

test("automatic checks pause while hidden, resume and stop on detach", async t => {
  t.mock.timers.enable({apis:["setTimeout"]});
  const card = document.createElement("ztm-warsaw-card");
  let calls = 0;
  card.hass = {states, callWS:async () => {
    calls++;
    return {age:0, rows:[]};
  }};
  card.setConfig({entity:"demo"});
  card.isConnected = true;
  card.connectedCallback();
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(calls, 1);
  assert.equal(card.failed, false);
  t.mock.timers.tick(90000);
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(calls, 2);
  document.hidden = true;
  document.dispatchEvent(new Event("visibilitychange"));
  t.mock.timers.tick(180000);
  assert.equal(calls, 2);
  document.hidden = false;
  document.dispatchEvent(new Event("visibilitychange"));
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(calls, 3);
  card.setConfig({entity:"demo", compact:true});
  assert.equal(calls, 3);
  card.setConfig({entity:"demo", realtime:false});
  t.mock.timers.tick(180000);
  assert.equal(calls, 3);
  card.setConfig({entity:"demo"});
  await new Promise(resolve => setImmediate(resolve));
  card.disconnectedCallback();
  t.mock.timers.tick(180000);
  assert.equal(calls, 4);
});

test("a partial page preserves later services but never revives a cancelled or early trip", () => {
  const data = structuredClone(states);
  data.demo.attributes["Walking time, Minutes"] = 10;
  const row = {scheduled:at(10), headsign:"Test A"};
  for (const change of [{estimated:at(5)}, {cancelled:true}]) {
    const page = new Map([["demo", {expires:now + 60000, rows:[{...row, ...change}]}]]);
    const result = board(data, ["demo"], 4, now, {show_cancelled:false}, page);
    assert.deepEqual(result.rows.map(r => r.headsign), ["Test B"]);
  }
  const page = new Map([["demo", {expires:now + 60000, rows:[{...row, estimated:at(80)}]}]]);
  const result = board(data, ["demo"], 4, now, {}, page);
  assert.deepEqual(result.rows.map(r => r.headsign), ["Test B", "Test A"]);
  assert.equal(result.rows[1].at, Date.parse(at(80)));
  assert.equal(board(data, ["demo"], 1, now, {direction:"Test B"}, page).rows[0].headsign, "Test B");
});

test("absolute timestamps distinguish both autumn hours and legacy rows stay ordered", () => {
  const a = sensor("N00", "2026-10-25T01:15Z", "02:20");
  const times = () => board({a}, ["a"], 4, Date.parse("2026-10-25T01:10Z"), {realtime:false}).rows.map(r => r.at);
  const second = Date.parse("2026-10-25T01:20Z");
  assert.deepEqual(times(), [Date.parse(a.state), second]);
  a.state = "2026-10-25T00:15Z";
  a.attributes["Next 1, Departure Timestamp"] = "2026-10-25T01:20Z";
  assert.deepEqual(times(), [second]);
});

test("open HA form updates stops and destinations without resetting other fields", () => {
  const editor = document.createElement("ztm-warsaw-editor");
  const a = structuredClone(states.demo);
  Object.assign(a.attributes, {"Stop, ID":"TEST","Stop, Number":"01"});
  editor.isConnected = true;
  editor.setConfig({entity:"sensor.a", title:"Test"});
  editor.hass = {language:"pl", states:{"sensor.a":a}};
  const form = editor.forms.get("stops");
  const {schema} = form;
  editor.hass = {language:"pl", states:{"sensor.a":a, "sensor.other":states.demo}};
  assert.equal(form.schema, schema);
  const b = structuredClone(a);
  b.attributes["Stop, Number"] = "02";
  editor.hass = {language:"pl", states:{"sensor.a":a, "sensor.b":b}};
  const values = name => editor.forms.get(name).schema[0].selector.select.options.map(o => o.value);
  assert.deepEqual(values("stops"), ["TEST/01","TEST/02"]);
  const updated = structuredClone(a);
  updated.attributes["Upcoming, Headsign"] = "New";
  editor.hass = {language:"pl", states:{"sensor.a":updated, "sensor.b":b}};
  assert.deepEqual(values("direction"), ["*", "New", "Test B"]);
  assert.equal(editor.forms.get("stops"), form);
  assert.equal(editor.forms.get("title").data.title, "Test");
  assert.equal(editor.shadowRoot.all().filter(n => n.tag === "a").length, 2);
  assert.equal(editor.forms.get("entities").schema[0].selector.select.options[0].label, "000");
  updated.attributes["Line, Operator"] = "Test operator";
  editor.hass = {language:"pl", states:{"sensor.a":updated, "sensor.b":b}};
  assert.equal(editor.forms.get("entities").schema[0].selector.select.options[0].label, "000, Test operator");
});

test("native editor changes one field at a time without closing groups or dropping options", () => {
  const editor = document.createElement("ztm-warsaw-editor");
  editor.isConnected = true;
  editor.setConfig({entity:"demo", title:"Test", direction:"Test A", limit:4, icons:false});
  editor.hass = {language:"pl", states};
  const groups = editor.shadowRoot.all().filter(n => n.tag === "details");
  assert.deepEqual(groups.map(n => n.children[0].textContent), ["Wygląd","Prognozy","Szczegóły odjazdu"]);
  groups[0].open = true;
  const change = (name, value) => editor.forms.get(name).dispatchEvent(
    new CustomEvent("value-changed", {detail:{value:{[name]:value}}}));
  for (const invalid of [undefined,0,1.2,21]) change("limit",invalid);
  assert.equal(editor.config.limit, 4);
  const fixed = editor.forms.get("fixed_height");
  assert.equal(fixed.computeLabel(fixed.schema[0]), "Stała wysokość");
  assert.equal(fixed.data.fixed_height, true);
  change("fixed_height", false);
  change("limit", 6);
  change("compact", true);
  assert.equal(editor.config.direction, "Test A");
  change("direction", "*");
  assert.equal(editor.config.direction, "");
  change("title", "Test B");
  assert.equal(editor.config.limit, 6);
  assert.equal(editor.config.fixed_height, false);
  assert.equal(editor.config.icons, false);
  assert.equal(editor.config.compact, true);
  assert.deepEqual(editor.config.entities, ["demo"]);
  editor.hass = {language:"en", states};
  assert.equal(groups[0].children[0].textContent, "Appearance");
  assert.equal(groups[0].open, true);
  assert.equal(editor.forms.get("title").data.title, "Test B");
});

test("HA grid and offscreen polling survive a redraw without a dashboard footer", async t => {
  t.mock.method(Date, "now", () => now);
  let visibility;
  globalThis.IntersectionObserver = class {
    constructor(callback) { visibility = callback; }
    observe() {}
    disconnect() {}
  };
  t.after(() => { delete globalThis.IntersectionObserver; });
  const card = document.createElement("ztm-warsaw-card");
  t.after(() => card.disconnectedCallback());
  let calls = 0;
  card.hass = {states:{demo:sensor("N00", at(5), "09:30")}, callWS:async () => {
    calls++;
    return {age:0, rows:[]};
  }};
  card.setConfig({entity:"demo", limit:3});
  assert.equal(card.getCardSize(), 3);
  assert.equal(card.getGridOptions().columns, 12);
  card.isConnected = true;
  card.connectedCallback();
  assert.equal(calls, 0);
  visibility([{isIntersecting:true}]);
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(calls, 1);
  assert.ok(card.shadowRoot.text().includes("N00"));
  card.render();
  assert.ok(!card.shadowRoot.all().some(n => n.tag === "details" || n.icon === "mdi:information-outline"));
  visibility([{isIntersecting:false}]);
  assert.equal(calls, 1);
  card.hass = {...card._hass,states:{demo:sensor("N01",at(12),"09:30")}};
  assert.ok(card.shadowRoot.text().includes("N00"));
  visibility([{isIntersecting:true}]);
  assert.ok(card.shadowRoot.text().includes("N01"));
});

test("missing times cannot hide a valid later row or keep a stale live page", () => {
  const data = structuredClone(states);
  Object.assign(data.demo.attributes, {
    "Next 1, Departure Timestamp":"invalid",
    "Next 2, Departure Timestamp":at(20),
    "Next 2, Headsign":"Test C",
  });
  const page = new Map([["demo", {rows:sample.get("demo").rows, expires:Number.NaN}]]);
  assert.deepEqual(board(data, ["demo"], 3, now, {}, page).rows.map(r => r.headsign), ["Test A", "Test C"]);
});

test("live and sensor rows stop at the end of tomorrow in Warsaw even across a clock change", () => {
  for (const [start, cutoff] of [
    ["2026-03-27T23:00Z", "2026-03-29T22:00Z"],
    ["2026-10-23T22:00Z", "2026-10-25T23:00Z"],
    ["2026-12-31T22:55Z", "2027-01-01T23:00Z"],
  ]) {
    const current = Date.parse(start);
    const last = Date.parse(cutoff) - 60000;
    const finalMinute = new Date(last).toISOString();
    const later = new Date(current + 6283 * 60000).toISOString();
    const data = {a:sensor("000", later), b:sensor("001", finalMinute)};
    const pages = new Map([["a", {expires:current + 60000, rows:[
      {scheduled:later, headsign:"After the holiday"},
      {scheduled:finalMinute, estimated:cutoff, headsign:"Delayed past cutoff"},
      {scheduled:cutoff, estimated:finalMinute, headsign:"Early"},
      {scheduled:cutoff, cancelled:true, headsign:"Cancelled"},
    ]}]]);
    assert.deepEqual(board(data, ["a", "b"], 5, current, {}, pages).rows.map(r => [r.headsign, r.at]),
      [["Early", last], ["Test A", last]]);
    assert.deepEqual(board(data, ["a"], 5, current, {realtime:false}, pages), {rows:[], unavailable:false});
  }
});

test("right column keeps the clock with the countdown and changes days at Warsaw midnight", t => {
  const before = Date.parse("2026-12-31T22:57Z");
  const clock = t.mock.method(Date, "now", () => before);
  const card = document.createElement("ztm-warsaw-card");
  t.after(() => card.disconnectedCallback());
  const data = {
    near:sensor("N00","2026-12-31T23:03Z"),
    morning:sensor("001","2027-01-01T05:10Z"),
    later:sensor("002","2027-01-04T05:10Z"),
  };
  card.hass = {language:"pl", states:data};
  card.setConfig({entities:Object.keys(data),realtime:false});
  card.isConnected = true;
  card.connectedCallback();
  const columns = () => card.shadowRoot.querySelectorAll("button").map(button => {
    const [direction, times] = button.children.slice(-2);
    assert.equal(direction.className, "ztm-direction");
    assert.equal(times.className, "trip");
    return times.text();
  });
  assert.deepEqual(columns(), ["6 min Jutro 00:03", "Jutro 06:10"]);
  clock.mock.mockImplementation(() => Date.parse("2026-12-31T23:00Z"));
  card.render();
  assert.deepEqual(columns(), ["3 min 00:03", "6 godz. 10 min 06:10"]);
  card.hass = {language:"en", states:data};
  clock.mock.mockImplementation(() => Date.parse("2027-01-01T04:10Z"));
  card.render();
  assert.deepEqual(columns(), ["1 hr 06:10"]);
  card.setConfig({entity:"later",realtime:false});
  assert.equal(card.shadowRoot.text().includes("No more departures today or tomorrow"),true);
});

test("invalid live pages leave the timetable with an explicit outage and recover on the next poll", async t => {
  t.mock.method(Date, "now", () => now);
  const card = document.createElement("ztm-warsaw-card");
  t.after(() => card.disconnectedCallback());
  let response = {age:0, rows:null};
  card.hass = {language:"en",states,callWS:async () => response};
  card.setConfig({entity:"demo"});
  card.isConnected = true;
  card.connectedCallback();
  await new Promise(resolve => setImmediate(resolve));
  for (const bad of [null, {scheduled:"bad"}, {scheduled:at(10),estimated:at(6293)}]) {
    response = {age:0,rows:[bad]};
    await card.refresh();
    assert.ok(card.shadowRoot.text().includes("Live data unavailable"));
    assert.ok(card.shadowRoot.text().includes("10 min"));
  }
  const cancelled = {scheduled:at(10),estimated:"invalid",cancelled:true,headsign:"Test A"};
  response = {age:0,rows:[cancelled, {scheduled:"bad"}]};
  await card.refresh();
  assert.ok(card.shadowRoot.text().includes("Live data unavailable"));
  assert.ok(card.shadowRoot.text().includes("Cancelled"));
  response = {age:0,rows:[cancelled]};
  await card.refresh();
  assert.equal(card.failed, false);
  assert.equal(card.shadowRoot.querySelectorAll("button")[0].text().includes("Cancelled"),true);
});

test("each switch uses native helper text in all eight languages", () => {
  const editor = document.createElement("ztm-warsaw-editor");
  editor.isConnected = true;
  editor.setConfig({entity:"demo"});
  const translations = new Set();
  for (const language of ["pl-PL","en","de","fr","es","it","ru","uk"]) {
    editor.hass = {language, states};
    const hints = [];
    for (const form of editor.forms.values()) {
      const field = form.schema[0];
      const hint = form.computeHelper(field);
      if (field.selector.boolean) {
        assert.ok(hint.length > 10);
        hints.push(hint);
      } else assert.equal(hint, "");
    }
    assert.equal(new Set(hints).size, 17);
    translations.add(hints.join());
  }
  assert.equal(translations.size, 8);
});

test("preview remounts share the same in-flight request and start with the live time", async t => {
  let stamp = now;
  t.mock.method(Date, "now", () => stamp);
  let calls = 0;
  const pending = Promise.withResolvers();
  const hass = {states, language:"en", connection:{}, user:{id:"test"}, callWS:() => {
    calls++;
    return pending.promise;
  }};
  const mount = (options = {}) => {
    const card = document.createElement("ztm-warsaw-card");
    card.setConfig({entity:"demo", ...options});
    card.hass = hass;
    card.isConnected = true;
    card.connectedCallback();
    t.after(() => card.disconnectedCallback());
    return card;
  };
  const first = mount();
  first.disconnectedCallback();
  const second = mount({compact:true});
  assert.equal(calls, 1);
  pending.resolve({age:40,rows:[{scheduled:at(10),estimated:at(15),headsign:"Test A"}]});
  await new Promise(resolve => setImmediate(resolve));
  assert.ok(second.shadowRoot.text().includes("+5 min"));
  const preview = mount({icons:false});
  assert.ok(preview.shadowRoot.text().includes("+5 min"));
  assert.equal(calls, 1);
  assert.equal(mount({realtime:false}).shadowRoot.text().includes("+5 min"),false);
  stamp += 21000;
  assert.equal(mount().shadowRoot.text().includes("+5 min"),false);
  assert.equal(calls, 2);
});

test("a new user, connection or sensor never inherits a cached preview", async t => {
  t.mock.method(Date, "now", () => now);
  const card = document.createElement("ztm-warsaw-card");
  t.after(() => card.disconnectedCallback());
  let calls = 0;
  const hass = {states:structuredClone(states),connection:{},user:{id:"one"},callWS:async () => {
    calls++;
    return {age:0,rows:sample.get("demo").rows};
  }};
  card.setConfig({entity:"demo"});
  card.isConnected = true;
  card.connectedCallback();
  for (const change of [{},{user:{id:"two"}},{connection:{}},{states:structuredClone(states)}]) {
    const before = calls;
    card.disconnectedCallback();
    card.isConnected = false;
    Object.assign(hass,change);
    card.hass = {...hass};
    card.setConfig({entity:"demo",realtime:false});
    card.setConfig({entity:"demo"});
    card.isConnected = true;
    card.connectedCallback();
    assert.equal(card.shadowRoot.text().includes("+11 min"),false);
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(calls, before+1);
    assert.ok(card.shadowRoot.text().includes("+11 min"));
  }
});

test("editing appearance preserves the shell, rows, clock and icons across unchanged updates", t => {
  t.mock.method(Date, "now", () => now);
  const card = document.createElement("ztm-warsaw-card");
  t.after(() => card.disconnectedCallback());
  card.hass = {states};
  const base = {entity:"demo",realtime:false};
  card.setConfig(base);
  card.isConnected = true;
  card.connectedCallback();
  const root = card.shadowRoot;
  const shell = root.querySelectorAll("ha-card")[0];
  const [first,second] = root.querySelectorAll("button");
  const [icon,badge,direction,trip] = first.children;
  card.setConfig({...base,compact:true,colors:false,title:"Test"});
  assert.equal(root.querySelectorAll("ha-card")[0],shell);
  assert.equal(root.querySelectorAll("button")[0],first);
  assert.equal(first.children[0],icon);
  assert.equal(first.children[1].style.background,"");
  assert.equal(first.children[3],trip);
  card.setConfig({...base,icons:false,limit:1});
  assert.deepEqual(first.children,[badge,direction,trip]);
  assert.ok(!root.all().includes(second));
  assert.equal(root.querySelectorAll("h2").length,0);
  assert.equal(root.querySelectorAll("ha-icon").length,0);
});

test("reordering live times restores lost focus to the same scheduled trip", async t => {
  t.mock.method(Date, "now", () => now);
  const card = document.createElement("ztm-warsaw-card");
  t.after(() => card.disconnectedCallback());
  card.hass = {states,callWS:async () => ({age:0,rows:[{scheduled:at(10),estimated:at(90),headsign:"Test A"}]})};
  card.setConfig({entity:"demo"});
  card.isConnected = true;
  card.connectedCallback();
  const buttons = () => card.shadowRoot.querySelectorAll("button");
  const second = buttons()[1];
  card.shadowRoot.activeElement = second;
  const move = card.content.insertBefore.bind(card.content);
  card.content.insertBefore = (node,next) => {
    if (node === second) card.shadowRoot.activeElement = null;
    move(node,next);
  };
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(buttons()[0],second);
  assert.deepEqual(second.focusOptions, {preventScroll:true});
  assert.equal(buttons()[1].focusOptions, undefined);
});

test("clearing the preview restores the selection prompt and unsupported languages use English hints", () => {
  const editor = document.createElement("ztm-warsaw-editor");
  editor.isConnected = true;
  editor.setConfig({entities:[]});
  editor.hass = {language:"nl",states:{}};
  const form = editor.forms.get("compact");
  assert.equal(form.computeHelper(form.schema[0]),"Reduce the space between departures.");
  const card = document.createElement("ztm-warsaw-card");
  card.hass = editor._hass;
  card.setConfig({entities:[]});
  card.isConnected = true;
  card.connectedCallback();
  assert.ok(card.shadowRoot.text().includes("Select a departure sensor"));
  card.disconnectedCallback();
});

test("a delay crossing midnight moves the day label and keeps an unfamiliar route readable", async t => {
  t.mock.method(Date, "now", () => Date.parse("2026-12-31T22:54Z"));
  const card = document.createElement("ztm-warsaw-card");
  t.after(() => card.disconnectedCallback());
  const scheduled = "2026-12-31T22:58Z";
  const estimated = "2026-12-31T23:03Z";
  card.hass = {language:"pl",states:{demo:sensor("X01",scheduled)},callWS:async () => ({
    age:0, rows:[{scheduled,estimated,headsign:"Test A"}],
  })};
  card.setConfig({entity:"demo"});
  card.isConnected = true;
  card.connectedCallback();
  const [button] = card.shadowRoot.querySelectorAll("button");
  const [icon,badge] = button.children;
  assert.equal(icon.icon,"mdi:bus");
  assert.ok(badge.style.background);
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(card.shadowRoot.querySelectorAll("button")[0],button);
  assert.equal(button.text(),"X01 Test A 9 min +5 min 23:58 Jutro 00:03");
  card.setConfig({entity:"demo",show_plan:false});
  assert.equal(button.text(),"X01 Test A 9 min +5 min Jutro 00:03");
});

test("reserve the chosen number of rows through departures, outages and filters without fake trips", t => {
  t.mock.method(Date, "now", () => now);
  const card = document.createElement("ztm-warsaw-card");
  card.hass = {states};
  t.after(() => card.disconnectedCallback());
  const base = {entity:"demo",limit:4,realtime:false};
  card.setConfig(base);
  card.isConnected = true;
  card.connectedCallback();
  const reserved = count => {
    assert.equal(card.content.className, "departures fixed");
    assert.equal(card.content.style.getPropertyValue("--ztm-slots"), "4");
    assert.equal(card.content.querySelectorAll("button").length, count);
  };
  reserved(2);
  card.setConfig({...base,title:"Test",compact:true,direction:"Test B"});
  reserved(1);
  assert.equal(card.frame.className,"card-content compact");
  assert.ok(!card.content.querySelectorAll("h2").length);
  card.hass = {states:{demo:{state:"unavailable"}}};
  reserved(0);
  assert.ok(card.content.text().includes("Departure data unavailable"));
  card.hass = {states:{demo:{state:"unknown"}}};
  reserved(0);
  assert.ok(card.content.text().includes("Departure data unavailable"));
  card.hass = {states};
  card.setConfig({...base,limit:2});
  assert.equal(card.content.style.getPropertyValue("--ztm-slots"),"2");
  card.setConfig({...base,fixed_height:false});
  assert.equal(card.content.className,"departures");
  assert.equal(card.content.querySelectorAll("button").length,2);
  card.setConfig({entities:[]});
  assert.equal(card.content.className,"departures");
});

test("Lovelace owns layout before connection and can change it without collapsing the board", t => {
  t.mock.method(Date, "now", () => now);
  for (const layout of [undefined, "masonry", "section"]) {
    const card = document.createElement("ztm-warsaw-card");
    t.after(() => card.disconnectedCallback());
    card.setConfig({entity:"demo", limit:4, realtime:false});
    card.hass = {states};
    // hui-card sets all three properties, even if layout is undefined.
    card.layout = layout;
    card.preview = false;
    card.editMode = false;
    card.isConnected = true;
    card.connectedCallback();
    const rows = () => card.shadowRoot.querySelectorAll("button");
    assert.equal(rows().length, 2);
    assert.equal(card.layout, layout);
    assert.equal(card.content.className, "departures fixed");
    card.layout = "grid";
    card.setConfig({entity:"demo", limit:4, realtime:false, fixed_height:false});
    assert.equal(rows().length, 2);
    assert.equal(card.content.className, "departures");
    assert.equal(card.layout, "grid");
  }
});

test("today-only mode wakes at Warsaw midnight and keeps the first estimated time", async t => {
  const before = Date.parse("2026-12-31T22:58Z");
  t.mock.timers.enable({apis:["Date","setTimeout"],now:before});
  const scheduled = "2026-12-31T23:10Z";
  const card = document.createElement("ztm-warsaw-card");
  t.after(() => card.disconnectedCallback());
  card.hass = {language:"pl",states:{demo:sensor("N00",scheduled)},callWS:async () => ({
    age:0,rows:[{scheduled,estimated:"2026-12-31T23:12Z",headsign:"Test A"}],
  })};
  card.setConfig({entity:"demo",show_tomorrow:false,limit:1});
  card.isConnected = true;
  card.connectedCallback();
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(card.content.querySelectorAll("button").length,0);
  assert.equal(card.content.text(),"Na dziś to już wszystko N00 Test A Jutro · 00:12");
  assert.equal(card.content.children[0].className,"day-end short");
  assert.equal(card.content.querySelectorAll("ha-icon")[0].icon,"mdi:weather-night");
  card.setConfig({entity:"demo",realtime:false,show_tomorrow:false});
  assert.equal(card.content.text(),"Na dziś to już wszystko N00 Test A Jutro · 00:10");
  assert.equal(card.content.children[0].className,"day-end");
  t.mock.timers.tick(120001);
  assert.equal(card.content.querySelectorAll("button").length,1);
  assert.ok(card.content.text().includes("10 min"));
  assert.ok(!card.content.text().includes("Jutro"));
});

test("only a confirmed end of service can show the moon, never a filter, outage or hidden cancellation time", async t => {
  t.mock.method(Date,"now",()=>now);
  const card = document.createElement("ztm-warsaw-card");
  t.after(() => card.disconnectedCallback());
  const empty = {state:"unknown",attributes:{"Upcoming, Headsign":"No service","Line, Number":"N00"}};
  const base = {entities:["a","b"],realtime:false};
  const isFinished = () => card.content.text().includes("That’s all for today");
  card.hass = {states:{a:empty,b:empty}};
  card.setConfig(base);
  card.isConnected = true;
  card.connectedCallback();
  assert.ok(isFinished());
  assert.equal(card.content.querySelectorAll("small").length,0);
  card.setConfig({...base,direction:"Test"});
  assert.equal(card.content.text(),"No matching departures Test");
  card.setConfig({...base,show_tomorrow:false});
  card.hass = {states:{a:empty,b:{...empty,attributes:{...empty.attributes,"Walking time, Minutes":5}}}};
  assert.equal(card.content.text(),"No matching departures today Check filters");
  card.hass = {states:{a:empty,b:{state:"unavailable"}}};
  assert.equal(card.content.text(),"Departure data unavailable Updates resume automatically");
  card.hass = {states:{a:empty,b:empty},callWS:async()=>{throw new Error("offline");}};
  card.setConfig({...base,realtime:true,show_tomorrow:false});
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(card.content.text(),"Live data unavailable Updates resume automatically");
  card.hass = {...card._hass,callWS:async()=>({age:0,rows:[{scheduled:at(1440),cancelled:true}]})};
  await card.refresh();
  assert.ok(isFinished());
  assert.equal(card.content.querySelectorAll("small").length,0);
});

test("the last trip stays visible with the first running line and destination tomorrow", async t => {
  t.mock.method(Date, "now", () => now);
  const card = document.createElement("ztm-warsaw-card");
  t.after(() => card.disconnectedCallback());
  const a = sensor("101", at(5), "00:08", "tomorrow");
  const b = sensor("N02", at(1440));
  const data = {a, b};
  const base = {entities:["a","b"], show_tomorrow:false, limit:4};
  card.hass = {states:data, callWS:async ({entity_id:id}) => ({age:0, rows:id === "a" ? [
    {scheduled:at(5), estimated:at(4), headsign:"Test A"},
    {scheduled:"2026-01-03T23:08Z", cancelled:true, headsign:"Test B"},
  ] : [{scheduled:at(1440), estimated:at(1442), headsign:"Test A"}]})};
  card.setConfig(base);
  card.isConnected = true;
  card.connectedCallback();
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(card.content.querySelectorAll("button").length,1);
  assert.ok(card.content.text().includes("4 min"));
  assert.ok(card.content.text().includes("Last departure today N02 Test A Tomorrow · 08:17"));
  assert.equal(card.content.children[1].className,"day-end");
  card.setConfig({...base, limit:2, colors:false});
  assert.equal(card.content.children[1].className,"day-end short");
  assert.equal(card.nextBadge.style.background,"#555");
  card.setConfig({...base, show_tomorrow:true});
  assert.ok(card.content.children[0].text().includes("Last departure today"));
  assert.equal(card.content.querySelectorAll("small").filter(n => n.className === "last-today").length,1);
  assert.equal(card.content.querySelectorAll("button").length,3);
  card.setConfig({...base, limit:1});
  assert.equal(card.content.children.length,1);
  assert.ok(card.content.children[0].text().includes("Last departure today"));
  card.setConfig({...base, limit:1, fixed_height:false});
  assert.ok(card.content.text().includes("N02 Test A Tomorrow"));
});

test("tomorrow previews keep legacy forecasts free of source links", async t => {
  t.mock.method(Date, "now", () => now);
  const base = {entity:"demo", show_tomorrow:false, limit:2};
  const data = {demo:sensor("101", at(5), "00:08", "tomorrow")};
  const tomorrow = {scheduled:"2026-01-03T23:08Z", estimated:"2026-01-03T23:10Z",
    headsign:"Test B", prediction_source:"zbiorkom.live"};
  const card = await tripCard(t, base, data, [
    {scheduled:at(5), estimated:at(5), headsign:"Test A"}, tomorrow,
  ]);
  const links = () => card.frame.querySelectorAll("a").map(link => link.href);
  assert.match(card.content.text(), /Last departure today 101 Test B Tomorrow · 00:10/);
  assert.deepEqual(links(), []);
  card.setConfig({...base, limit:1});
  assert.doesNotMatch(card.content.text(), /Tomorrow/);
  assert.deepEqual(links(), []);
  card.setConfig({...base, limit:1, fixed_height:false});
  assert.match(card.content.text(), /Tomorrow · 00:10/);
  assert.deepEqual(links(), []);
});

test("next-day previews never add a source row", async t => {
  t.mock.method(Date, "now", () => now);
  const config = {entity:"demo", show_tomorrow:false};
  const data = {demo:sensor("101", at(1440))};
  const card = await tripCard(t, config, data, [
    {scheduled:at(1440), headsign:"Test A", zbiorkom:{estimated:at(1442)}},
  ]);
  for (const tile of [false,true]) {
    card.setConfig({...config, tile});
    assert.match(card.content.text(), /Tomorrow · 08:17/);
    assert.equal(card.frame.querySelectorAll("a").length, 0);
    card.setConfig({...config, tile, direction:"Test A"});
    assert.doesNotMatch(card.content.text(), /08:15|08:17/);
    assert.equal(card.frame.querySelectorAll("a").length, 0);
  }
});

test("no last-trip claim for truncated, filtered or incomplete boards", t => {
  t.mock.method(Date, "now", () => now);
  const card = document.createElement("ztm-warsaw-card");
  t.after(() => card.disconnectedCallback());
  const base = {entities:["a","b"], realtime:false, limit:1};
  const empty = {state:"unknown", attributes:{"Upcoming, Headsign":"No service"}};
  const a = {state:at(5), attributes:{"Line, Number":"101","Upcoming, Headsign":"Test A",
    "Upcoming, Departure Day":"today","Upcoming, Route ID":"Not available"}};
  const marked = () => card.content.text().includes("Last departure today");
  card.hass = {states:{a,b:empty}};
  card.setConfig(base);
  card.isConnected = true;
  card.connectedCallback();
  assert.ok(marked());
  card.hass = {states:{a, b:sensor("102",at(12))}};
  assert.equal(marked(),false);
  card.hass = {states:{a:states.demo,b:empty}};
  assert.equal(marked(),false);
  card.hass = {states:{a,b:{state:"unknown"}}};
  assert.equal(marked(),false);
  card.hass = {states:{a,b:{state:"unavailable"}}};
  assert.equal(marked(),false);
  card.hass = {states:{a:sensor("101",at(5),"invalid"),b:empty}};
  assert.equal(marked(),false);
  card.hass = {states:{a,b:empty}};
  card.setConfig({...base,direction:"Test A"});
  assert.equal(marked(),false);
  card.setConfig({...base,limit:4});
  assert.ok(marked());
  assert.equal(card.content.children[1].querySelectorAll("small").length,0);
  assert.equal(card.content.children[1].text(),"Last departure today");
});

test("departure rows never underline the destination like a link", () => {
  const card = document.createElement("ztm-warsaw-card");
  const [style] = card.shadowRoot.querySelectorAll("style");
  assert.doesNotMatch(style.textContent, /text-decoration(?:-line)?\s*:[^;}]*\bunderline\b/);
});

test("remapping a mounted sensor discards both cached and pending estimates", async t => {
  t.mock.method(Date, "now", () => now);
  const card = document.createElement("ztm-warsaw-card");
  t.after(() => card.disconnectedCallback());
  const pending = Promise.withResolvers();
  const old = {age:0, rows:[{headsign:"Old",scheduled:at(5),estimated:at(7)}]};
  const responses = [old, pending.promise, {age:0, rows:[]}];
  const change = name => {
    const data = sensor("101", at(10), "10:00");
    data.attributes["Stop, Name"] = name;
    card.hass = {...card._hass,states:{demo:data}};
  };
  card.hass = {states:{},callWS:async () => responses.shift()};
  change("A");
  card.setConfig({entity:"demo"});
  card.isConnected = true;
  card.connectedCallback();
  await new Promise(resolve=>setImmediate(resolve));
  assert.ok(card.content.text().includes("Old"));
  const request = card.refresh();
  change("B");
  assert.ok(!card.content.text().includes("Old"));
  pending.resolve(old);
  await request;
  await new Promise(resolve=>setImmediate(resolve));
  assert.ok(!card.content.text().includes("Old"));
  assert.equal(responses.length,0);
});

test("cancelled services do not decide which running departure is last", async t => {
  t.mock.method(Date, "now", () => now);
  const card = document.createElement("ztm-warsaw-card");
  t.after(() => card.disconnectedCallback());
  const data = sensor("101",at(5),"08:25");
  data.attributes["Upcoming, Route ID"] = "Test";
  const rows = [
    {scheduled:at(3),headsign:"First",cancelled:true},
    {scheduled:at(10),headsign:"Test B",cancelled:true},
  ];
  card.hass = {states:{demo:data},callWS:async()=>({age:0,rows})};
  card.setConfig({entity:"demo"});
  card.isConnected = true;
  card.connectedCallback();
  await new Promise(resolve=>setImmediate(resolve));
  const buttons = card.content.querySelectorAll("button");
  assert.equal(buttons.length,3);
  assert.ok(!buttons[0].text().includes("Last departure today"));
  assert.ok(buttons[1].text().includes("Last departure today"));
  card.setConfig({entity:"demo",show_cancelled:false});
  assert.equal(card.content.children[1].text(),"Last departure today");
  card.setConfig({entity:"demo",limit:1,fixed_height:false});
  assert.ok(!card.content.text().includes("Last departure today"));
});

test("a delay past midnight shows the actual next trip in today-only mode", async t => {
  const before = Date.parse("2026-12-29T22:30Z");
  t.mock.method(Date,"now",()=>before);
  const scheduled = "2026-12-29T22:57Z";
  const card = document.createElement("ztm-warsaw-card");
  t.after(() => card.disconnectedCallback());
  card.hass = {language:"pl",states:{demo:sensor("101",scheduled,"00:16","tomorrow")},
    callWS:async()=>({age:0,rows:[{scheduled,estimated:"2026-12-29T23:05Z",headsign:"Test A"}]})};
  card.setConfig({entity:"demo",show_tomorrow:false});
  card.isConnected = true;
  card.connectedCallback();
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(card.content.text(),"Na dziś to już wszystko 101 Test A Jutro · 00:05");
});

test("a full scheduled window cannot prove the one remaining running trip is the last", async t => {
  t.mock.method(Date,"now",()=>now);
  const card = document.createElement("ztm-warsaw-card");
  t.after(() => card.disconnectedCallback());
  const data = sensor("101",at(5),"08:25");
  const rows = [{scheduled:at(10),headsign:"Test B",cancelled:true}];
  for (const seq of [2,3]) {
    data.attributes["Next " + seq + ", Departure Timestamp"] = at(10 * seq);
    data.attributes["Next " + seq + ", Headsign"] = "Test " + seq;
    rows.push({scheduled:at(10 * seq),headsign:"Test " + seq,cancelled:true});
  }
  card.hass = {states:{demo:data},callWS:async()=>({age:0,rows})};
  card.setConfig({entity:"demo",show_cancelled:false});
  card.isConnected = true;
  card.connectedCallback();
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(card.content.querySelectorAll("button").length,1);
  assert.ok(!card.content.text().includes("Last departure today"));
});

async function tripCard(t, config = {}, data = states, rows = []) {
  const card = document.createElement("ztm-warsaw-card");
  t.after(() => card.disconnectedCallback());
  card.hass = {language:"en", states:data, callWS:async () => ({age:0, rows})};
  card.setConfig({entity:"demo", ...config});
  card.isConnected = true;
  card.connectedCallback();
  await new Promise(resolve => setImmediate(resolve));
  return card;
}

test("tile follows predictions, skips cancellations and opens only a local view", async t => {
  t.mock.method(Date, "now", () => now);
  const routes = [];
  window.history = {pushState:(_state, _title, path) => routes.push(path)};
  window.dispatchEvent = event => routes.push(event.type);
  t.after(() => { delete window.history; delete window.dispatchEvent; });
  const card = await tripCard(t, {tile:true, navigation_path:"/dashboard-test/board"}, states, sample.get("demo").rows);
  assert.equal(card.getGridOptions().rows, 1);
  assert.equal(card.getCardSize(), 1);
  assert.equal(card.content.children.length, 1);
  assert.match(card.content.text(), /000 B 4 min 08:19 -2 min/);
  card.content.children[0].dispatchEvent(new Event("click"));
  assert.deepEqual(routes, ["/dashboard-test/board", "location-changed"]);
  card.setConfig({entity:"demo", tile:true, navigation_path:"//example.invalid"});
  card.content.children[0].dispatchEvent(new Event("click"));
  assert.equal(routes.length, 2);
  assert.equal(card.dialog.headerTitle, "000 → B");
  card.setConfig({entity:"demo", tile:false, limit:3});
  assert.equal(card.dialog.open, false);
  assert.equal(card.content.children.length, 3);
});

test("tile tells the next day, end of service and unavailable data apart", async t => {
  t.mock.method(Date, "now", () => now);
  const card = await tripCard(t, {tile:true,realtime:false}, {demo:sensor("101",at(1440))});
  assert.match(card.content.text(), /08:15 Tomorrow/);
  card.setConfig({entity:"demo",tile:true,realtime:false, show_tomorrow:false});
  assert.match(card.content.text(), /No departures/);
  card.hass = {states:{demo:{state:"unavailable"}}};
  assert.match(card.content.text(), /No data/);
  assert.equal(card.content.children[0].disabled, true);
  card.content.children[0].dispatchEvent(new Event("click"));
  assert.equal(card.dialog, undefined);
});

test("tile editor preserves the board settings and uses a native navigation selector", () => {
  const editor = document.createElement("ztm-warsaw-editor");
  editor.isConnected = true;
  editor.hass = {states, language:"pl"};
  editor.setConfig({entity:"demo",limit:4});
  const path = editor.forms.get("navigation_path");
  assert.equal(path.hidden, true);
  editor.forms.get("display").dispatchEvent(new CustomEvent("value-changed", {detail:{value:{display:"small"}}}));
  assert.deepEqual(path.schema[0].selector, {navigation:{}});
  assert.equal(path.hidden, false);
  assert.equal(editor.forms.get("limit").hidden, true);
  assert.equal(editor.config.limit, 4);
});

const markerId = "geo_location.test";
const gpsRow = {scheduled:at(10),headsign:"Test A",gps:{entity:markerId,trip:"example"}};
function withPosition(seen, trip = "example") {
  return {...states, [markerId]:{state:"1", attributes:{
    "Trip ID":trip, "Position time":seen, "Vehicle number":"TEST", Line:"000",
  }}};
}

test("GPS is independent of estimates, loads the HA map on tap and expires while open", async t => {
  let stamp = now;
  t.mock.method(Date, "now", () => stamp);
  let map;
  window.loadCardHelpers = async () => ({createCardElement:config => {
    map = config;
    return document.createElement("hui-map-card");
  }});
  t.after(() => { delete window.loadCardHelpers; });
  const card = await tripCard(t, {}, withPosition(at(-1)), [gpsRow]);
  const gps = () => card.content.all().filter(n => n.className === "gps");
  assert.equal(gps().length, 1);
  assert.equal(map, undefined);
  card.content.children[0].dispatchEvent(new Event("click"));
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(map.type, "map");
  assert.deepEqual(map.entities, [markerId]);
  assert.match(card.dialog.text(), /Vehicle TEST GPS position 08:14/);
  card.render();
  assert.equal(card.dialog.querySelectorAll("hui-map-card").length, 1);
  stamp += 30000;
  card.render();
  assert.equal(gps().length, 0);
  assert.match(card.dialog.text(), /No confirmed GPS/);
  assert.equal(card.dialog.querySelectorAll("hui-map-card").length, 0);
  card.hass = {...card._hass, states:withPosition(at(0),"different")};
  assert.equal(gps().length, 0);
  card.hass = {...card._hass, states:withPosition(at(0))};
  assert.equal(gps().length, 1);
  card.hass = {...card._hass, states};
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(gps().length, 0);
  assert.equal(card.dialog.querySelectorAll("hui-map-card").length, 0);
});

test("the tile never infers GPS from a prediction and a pending map cannot outlive a trip", async t => {
  t.mock.method(Date, "now", () => now);
  const pending = Promise.withResolvers();
  window.loadCardHelpers = () => pending.promise;
  t.after(() => { delete window.loadCardHelpers; });
  const card = await tripCard(t, {tile:true}, withPosition(at(0)), [{...gpsRow, estimated:at(11)}]);
  assert.equal(card.content.all().filter(n => n.className === "gps").length, 1);
  card.content.children[0].dispatchEvent(new Event("click"));
  card.hass = {...card._hass, states:withPosition(at(1))};
  assert.equal(card.content.all().filter(n => n.className === "gps").length, 0);
  pending.resolve({createCardElement:() => document.createElement("hui-map-card")});
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(card.dialog.querySelectorAll("hui-map-card").length, 0);
  card.hass = {...card._hass, states:withPosition(at(0))};
  window.loadCardHelpers = async () => { throw new Error("offline"); };
  card.dialog.dispatchEvent(new Event("closed"));
  card.content.children[0].dispatchEvent(new Event("click"));
  await new Promise(resolve => setImmediate(resolve));
  assert.match(card.dialog.text(), /Vehicle TEST/);
});

test("editor changes tile height without losing a line, filter, width or navigation path", () => {
  const editor = document.createElement("ztm-warsaw-editor");
  editor.isConnected = true;
  editor.hass = {states, language:"pl"};
  const grid = Object.freeze({columns:6,rows:1});
  editor.setConfig({entity:"demo",tile:true,direction:"Test A",navigation_path:"/dashboard-test/home",grid_options:grid});
  const mode = editor.forms.get("display");
  const change = display => mode.dispatchEvent(new CustomEvent("value-changed",{detail:{value:{display}}}));
  assert.equal(mode.data.display,"small");
  assert.equal(editor.forms.get("icons").hidden,true);
  change("large");
  assert.equal(editor.config.tile_size,"large");
  assert.equal(editor.config.display,undefined);
  assert.deepEqual(editor.config.grid_options,{columns:6,rows:2});
  assert.equal(editor.forms.get("icons").hidden,false);
  assert.equal(editor.forms.get("tile_time").hidden,false);
  assert.equal(editor.forms.get("tile_status").hidden,false);
  assert.equal(editor.forms.get("tile_stop").hidden,false);
  assert.equal(editor.forms.get("tile_time").schema[0].selector.select.options.length,3);
  assert.equal(editor.config.direction,"Test A");
  assert.equal(editor.config.navigation_path,"/dashboard-test/home");
  change("small");
  assert.deepEqual(editor.config.grid_options,grid);
  change("board");
  assert.deepEqual(editor.config.grid_options,{columns:6});
  assert.equal(editor.config.tile,false);
  assert.equal(editor.forms.get("limit").hidden,false);
  assert.equal(editor.forms.get("tile_time").hidden,true);
  assert.equal(editor.forms.get("tile_status").hidden,true);
  assert.equal(editor.forms.get("tile_stop").hidden,true);
  assert.deepEqual(editor.config.entities,["demo"]);
});

test("large tile uses two grid rows and can hide GPS, transport and delay independently", async t => {
  t.mock.method(Date, "now", () => now);
  const config = {entity:"demo",tile:true,tile_size:"large"};
  const card = await tripCard(t, config, withPosition(at(0)), [{...gpsRow,estimated:at(12)}]);
  const has = name => card.content.all().some(n=>n.className === name);
  assert.equal(card.getCardSize(),2);
  assert.equal(card.getGridOptions().rows,2);
  assert.ok(has("tile-icon"));
  assert.ok(has("gps"));
  assert.ok(has("late"));
  assert.match(card.content.text(),/12\s+min \+2 min 08:27/);
  card.setConfig({...config,icons:false,show_gps:false,tile_status:false,colors:false,tile_time:"clock"});
  assert.equal(has("tile-icon"),false);
  assert.equal(has("gps"),false);
  assert.equal(has("late"),false);
  assert.match(card.content.text(),/08:27 12 min/);
  card.content.children[0].dispatchEvent(new Event("click"));
  assert.match(card.dialog.text(),/Vehicle TEST/);
  card.setConfig({...config,grid_options:{columns:6,rows:1}});
  assert.equal(card.getCardSize(),1);
  assert.equal(has("tile-icon"),false);
  card.setConfig({entity:"demo",tile:true,grid_options:{columns:6,rows:2}});
  assert.equal(card.getCardSize(),2);
  assert.ok(has("tile-icon"));
});

test("tiles prioritise the clock an hour ahead and always name tomorrow", async t => {
  t.mock.method(Date,"now",()=>now);
  const config = {entity:"demo",tile:true,tile_size:"large",realtime:false};
  const card = await tripCard(t,config,{demo:sensor("S1",at(245))});
  const main = () => card.content.all().find(n=>n.className?.startsWith("tile-time")).textContent;
  assert.equal(main(),"12:20");
  card.setConfig({...config,tile_time:"countdown"});
  assert.equal(main(),"4 hr 5 min");
  card.hass = {language:"en",states:{demo:sensor("S1",at(1440))}};
  assert.equal(main(),"08:15");
  assert.match(card.content.text(),/Tomorrow/);
  card.hass = {language:"en",states:{demo:{state:"unavailable"}}};
  assert.match(card.content.text(),/No data/);
  assert.equal(card.getCardSize(),2);
});


test("intent prepares one native map and live changes follow the same vehicle", async t => {
  t.mock.method(Date, "now", () => now);
  const marker = document.createElement("hui-map-card");
  const createCardElement = t.mock.fn(() => marker);
  window.loadCardHelpers = async () => ({createCardElement});
  t.after(() => { delete window.loadCardHelpers; });
  const first = withPosition(at(-1));
  first.demo = {...first.demo, attributes:{...first.demo.attributes, "Stop, Name":"Test stop", "Stop, Number":"02"}};
  const card = await tripCard(t, {}, first, [{...gpsRow, estimated:gpsRow.scheduled}]);
  const button = card.content.children[0];
  const badge = button.all().find(n=>n.className === "ztm-line");
  assert.equal(badge.all().find(n=>n.className === "gps").icon, "mdi:map-marker");
  for (const event of ["pointerenter", "focus", "pointerdown"]) button.dispatchEvent(new Event(event));
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(createCardElement.mock.callCount(), 1);
  assert.equal(createCardElement.mock.calls[0].arguments[0].auto_fit, true);
  assert.equal(marker.hass, undefined);
  button.dispatchEvent(new Event("click"));
  assert.ok(card.dialog.all().some(n=>n.className === "map-slot"));
  await new Promise(resolve => setImmediate(resolve));
  assert.match(card.dialog.text(), /Test stop 02 Scheduled 08:25 On time/);
  assert.equal(card.dialog.text().match(/08:25/g).length, 1);
  const moved = withPosition(at(0));
  moved[markerId].attributes.latitude = 52.1;
  moved.demo = first.demo;
  card.hass = {...card._hass,states:moved};
  assert.equal(marker.hass.states[markerId].attributes.latitude,52.1);
  assert.equal(card.dialog.querySelectorAll("hui-map-card")[0],marker);
  assert.equal(createCardElement.mock.callCount(),1);
  card.hass = {...card._hass,states:withPosition(at(0),"new-trip")};
  assert.equal(card.dialog.querySelectorAll("hui-map-card").length,0);
  assert.equal(card.dialog.all().some(n=>n.className === "map-slot"), false);
});

test("the large tile labels the boarding pole of the winning trip only", async t => {
  t.mock.method(Date, "now", () => now);
  const a = sensor("123", at(6));
  const b = sensor("321", at(3));
  a.attributes["Stop, Name"] = "First";
  b.attributes["Stop, Name"] = "Second";
  b.attributes["Stop, Number"] = "07";
  const config = {entity:undefined,entities:["a","b"],tile:true,tile_size:"large",realtime:false};
  const card = await tripCard(t, config, {a,b});
  const origin = () => card.content.all().find(n=>n.className === "tile-origin");
  assert.equal(origin().title, "Second 07");
  assert.equal(origin().text(), "Second 07");
  card.setConfig({...config,entities:["a"]});
  assert.equal(origin().text(),"First");
  card.setConfig({...config,tile_stop:false});
  assert.equal(origin(),undefined);
  card.setConfig({...config,tile_size:"small"});
  assert.equal(origin(),undefined);
});

for (const outcome of ["drawn", "leaflet", "error", "registration failure", "timeout", "lost GPS", "closed"]) {
  test("native map keeps its controls hidden until ready: " + outcome, async t => {
    t.mock.method(Date, "now", () => now);
    const native = document.createElement("hui-map-card");
    let inspect, map, fallback, alert, loaded;
    const disconnected = t.mock.fn();
    const timer = globalThis.setTimeout;
    t.mock.method(globalThis, "setTimeout", (fn, ms, ...args) => {
      if (ms === 4000) fallback = fn;
      return timer(fn, ms, ...args);
    });
    globalThis.MutationObserver = class {
      constructor(fn) { inspect = fn; }
      observe(root) { assert.ok(root === native.shadowRoot || root === map?.shadowRoot); }
      disconnect() { disconnected(); }
    };
    customElements.whenDefined = async name => {
      assert.equal(name,"hui-map-card");
      if (outcome === "registration failure") throw new Error("Map unavailable");
    };
    window.loadCardHelpers = async () => ({createCardElement:() => native});
    t.after(() => {
      delete globalThis.MutationObserver;
      delete customElements.whenDefined;
      delete window.loadCardHelpers;
    });
    native.shadowRoot = {querySelector:s => s === "ha-alert" ? alert : map};
    const card = await tripCard(t, {}, withPosition(at(0)), [gpsRow]);
    card.content.children[0].dispatchEvent(new Event("click"));
    const {slot} = card.map;
    assert.equal(slot.dataset.loading, "true");
    await new Promise(resolve => setImmediate(resolve));
    if (outcome === "registration failure") {
      assert.equal(slot.inert,false);
      assert.equal(slot.dataset.loading,undefined);
      assert.equal(disconnected.mock.callCount(),1);
      return;
    }
    const layer = {
      classList:{contains:c => c === "leaflet-container" ? outcome === "leaflet" : c === "drawn" && loaded},
      querySelector:s => s === ".leaflet-tile-loaded" && loaded,
    };
    map = {shadowRoot:{querySelector:s => s === "#map" && layer}};
    inspect();
    assert.equal(slot.inert,true);
    assert.equal(slot.dataset.loading,"true");
    assert.equal(disconnected.mock.callCount(),0);
    if (outcome === "timeout") fallback();
    else if (outcome === "closed") card.clearTrip();
    else if (outcome === "lost GPS") card.hass = {...card._hass,states:withPosition(at(-15))};
    else {
      alert = outcome === "error";
      loaded = !alert;
      inspect();
    }
    assert.equal(slot.inert,false);
    assert.equal(slot.dataset.loading,undefined);
    inspect();
    assert.equal(disconnected.mock.callCount(),1);
  });
}

test("later trips use the whole available board but respect the pole, destination and day", async t => {
  t.mock.method(Date, "now", () => now);
  const rows = [
    {scheduled:at(5),headsign:"A"},
    {scheduled:at(8),headsign:"A",cancelled:true},
    {scheduled:at(11),headsign:"B"},
    {scheduled:at(20),estimated:at(25),headsign:"A"},
    {scheduled:at(1440),headsign:"A"},
  ];
  const config = {entity:"demo", tile:true};
  const card = await tripCard(t,config,{demo:sensor("WKD",at(5))},rows);
  const open = settings => {
    card.setConfig({...config,...settings});
    card.content.children[0].dispatchEvent(new Event("click"));
    return card.dialog.all().filter(n=>n.className === "next-item").map(n=>n.text());
  };
  assert.deepEqual(open({}),["08:40 +5 min","Tomorrow · 08:15"]);
  assert.deepEqual(open({show_tomorrow:false}),["08:40 +5 min"]);
  assert.deepEqual(open({detail_count:1,detail_direction:false}),["08:26 B"]);
  for (const detail_count of [0,-1,6,1.5]) assert.deepEqual(open({detail_count}),[]);
  assert.deepEqual(open({tile:false, limit:1}),["08:40 +5 min","Tomorrow · 08:15"]);
  assert.doesNotMatch(card.dialog.text(),/On time/);
  const a = sensor("R1",at(5)), b = sensor("R1",at(15));
  a.attributes["Stop, Number"] = "00";
  a.attributes["Stop, Name"] = "Station";
  const rail = await tripCard(t,{entities:["a","b"],tile:true,tile_size:"large",realtime:false},{a,b});
  rail.content.children[0].dispatchEvent(new Event("click"));
  assert.doesNotMatch(rail.dialog.text(),/Next departures|Station 00/);
  assert.equal(rail.content.all().find(n=>n.className==="tile-icon").icon,"mdi:train");
});

test("map and schedule options in the dialog are independent of the GPS badge", async t => {
  t.mock.method(Date,"now",()=>now);
  window.loadCardHelpers = t.mock.fn();
  t.after(()=>{delete window.loadCardHelpers;});
  const config = {entity:"demo",detail_map:false,detail_plan:false};
  const card = await tripCard(t, config, withPosition(at(0)), [{...gpsRow,estimated:at(12)}]);
  assert.ok(card.content.all().some(n=>n.className==="gps"));
  for (const type of ["focus","click"]) card.content.children[0].dispatchEvent(new Event(type));
  assert.equal(window.loadCardHelpers.mock.callCount(),0);
  assert.match(card.dialog.text(),/Expected 08:27 \+2 min/);
  assert.doesNotMatch(card.dialog.text(),/GPS|Scheduled|Vehicle/);
  card.setConfig({...config,detail_map:true,detail_no_gps:false});
  card.hass = {...card._hass,states:withPosition(at(-15))};
  card.content.children[0].dispatchEvent(new Event("click"));
  assert.doesNotMatch(card.dialog.text(),/No confirmed GPS/);
});

test("wheelchair access belongs to one trip, even without GPS or a prediction", async t => {
  t.mock.method(Date,"now",()=>now);
  const stop = {...states.demo,attributes:{...states.demo.attributes,"Stop, Name":"Test","Stop, Number":"01"}};
  for (const [wheelchair, cancelled, enabled, show] of [
    [true,false,true,true],[true,false,false,false],[true,true,true,false],
    [undefined,false,true,false],["false",false,true,false],[false,false,true,false],
  ]) {
    const card = await tripCard(t,{detail_accessibility:enabled,detail_map:false},{demo:stop},
      [{scheduled:at(2),headsign:"Test A",wheelchair,cancelled}]);
    card.content.children[0].dispatchEvent(new Event("click"));
    assert.equal(card.content.all().some(n=>n.className === "row-access"),show);
    const icon = card.dialog.all().find(n=>n.className === "wheelchair");
    assert.equal(Boolean(icon),show);
    if (show) {
      assert.equal(icon.icon,"mdi:wheelchair-accessibility");
      assert.match(icon.ariaLabel,/wheelchair accessible/);
    }
  }
});

test("native detail controls keep zero, reject invalid counts and hide irrelevant settings", () => {
  const editor = document.createElement("ztm-warsaw-editor");
  editor.isConnected = true;
  editor.setConfig({entity:"demo",tile:true});
  editor.hass = {language:"pl",states};
  const change = (name,value) => editor.forms.get(name).dispatchEvent(
    new CustomEvent("value-changed", {detail:{value:{[name]:value}}}));
  const access = editor.forms.get("detail_accessibility");
  assert.deepEqual(access.schema[0].selector.boolean,{});
  assert.match(access.computeHelper(access.schema[0]),/wózka/);
  change("detail_accessibility",false);
  assert.equal(editor.config.detail_accessibility,false);
  change("realtime",false);
  assert.equal(access.hidden,false);
  change("realtime",true);
  assert.equal(access.hidden,false);
  const filter = editor.forms.get("detail_direction");
  assert.equal(filter.hidden,false);
  change("direction","Test A");
  assert.equal(filter.hidden,true);
  change("direction","*");
  assert.equal(filter.hidden,false);
  const count = editor.forms.get("detail_count");
  assert.deepEqual(count.schema[0].selector.number,{min:0,max:5,step:1,mode:"box"});
  for(const n of [-1,6,1.2,undefined]) change("detail_count",n);
  assert.equal(editor.config.detail_count,3);
  change("detail_count",0);
  assert.equal(editor.config.detail_count,0);
  assert.equal(editor.forms.get("detail_direction").hidden,true);
  change("detail_map",false);
  assert.equal(editor.forms.get("detail_no_gps").hidden,true);
  change("display","board");
  assert.equal(editor.config.detail_count,0);
  assert.equal(editor.config.detail_map,false);
});

for (const tile of [false, true]) {
  test("a same-time replacement cannot inherit the selected trip, tile=" + tile, async t => {
    t.mock.method(Date, "now", () => now);
    const first = {scheduled:at(10), headsign:"Test A", trip:"first"};
    const other = {...first, trip:"second", estimated:at(11)};
    const card = await tripCard(t, {tile}, states, [first, other]);
    card.content.children[0].dispatchEvent(new Event("click"));
    const page = card.pages.get("demo");
    card.pages.set("demo", {...page, rows:[{...first, estimated:at(9)}, other]});
    card.render();
    assert.equal(card.dialog.open,true);
    card.pages.set("demo", {...page, rows:[{...first, estimated:at(12)}, other]});
    card.render();
    assert.equal(card.dialog.open,false);
    assert.equal(card.map,undefined);
  });
}

test("a stalled HA helper cannot leave a permanent map spinner", async t => {
  t.mock.method(Date, "now", () => now);
  const pending = Promise.withResolvers();
  window.loadCardHelpers = () => pending.promise;
  t.after(() => { delete window.loadCardHelpers; });
  t.mock.timers.enable({apis:["setTimeout"]});
  const card = await tripCard(t, {}, withPosition(at(0)), [gpsRow]);
  card.content.children[0].dispatchEvent(new Event("click"));
  assert.equal(card.map.slot.dataset.loading,"true");
  t.mock.timers.tick(3999);
  assert.equal(card.map.slot.dataset.loading,"true");
  t.mock.timers.tick(1);
  assert.equal(card.dialog.all().some(n => n.className === "map-slot"),false);
  pending.resolve({createCardElement:() => document.createElement("hui-map-card")});
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(card.map,undefined);
  assert.equal(card.dialog.open,true);
});

test("startup and missing sensors have a bounded wait, recover and never request an unavailable board", async t => {
  t.mock.timers.enable({apis:["Date","setTimeout"],now});
  const card = document.createElement("ztm-warsaw-card");
  t.after(() => card.disconnectedCallback());
  const callWS = t.mock.fn(async () => ({age:0, rows:[]}));
  const offline = {language:"en",states:{demo:{state:"unavailable"}},callWS};
  card.hass = {...offline,config:{state:"STARTING"}};
  card.setConfig({entity:"demo",limit:3});
  card.isConnected = true;
  card.connectedCallback();
  const ghosts = () => card.content.all().filter(n => n.className === "skeleton-row").length;
  assert.equal(ghosts(),3);
  assert.equal(card.content.children[0].ariaLabel,"Loading departures");
  t.mock.timers.tick(45001);
  assert.equal(ghosts(),0);
  assert.equal(card.content.text(),"Departure data unavailable Updates resume automatically");
  card.hass = {...offline,config:{state:"RUNNING"},states:{}};
  assert.equal(ghosts(),3);
  t.mock.timers.tick(5001);
  assert.equal(ghosts(),0);
  assert.equal(callWS.mock.callCount(),0);
  card.hass = {...offline,states};
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(callWS.mock.callCount(),1);
  assert.match(card.content.text(),/Test A/);
  card.hass = {...offline,states:{}};
  assert.equal(ghosts(),0);
  assert.doesNotMatch(card.content.text(),/Test A|Live data|today/);
});

test("a missing line preserves other departures without claiming a final service", async t => {
  t.mock.method(Date,"now",()=>now);
  const card = await tripCard(t,{entities:["a","b"],limit:1,realtime:false},
    {a:sensor("101",at(5)),b:{state:"unavailable"}});
  assert.equal(card.content.children[0].className,"warning inline");
  assert.match(card.content.text(),/Some departures unavailable.*101 Test A/);
  assert.doesNotMatch(card.content.text(),/Last departure/);
  card.hass = {states:{a:sensor("101",at(5)),b:sensor("102",at(7))}};
  assert.doesNotMatch(card.content.text(),/unavailable/);
});

test("both tile sizes retain tomorrow, remove stale times on outage and respect stop visibility", async t => {
  t.mock.method(Date,"now",()=>now);
  const demo = sensor("101",at(1440));
  demo.attributes["Stop, Name"] = "Example";
  for (const tile_size of ["small","large"]) {
    const config = {entity:"demo",tile:true,tile_size,realtime:false,show_tomorrow:false,
      navigation_path:"/dashboard-test/board"};
    const card = await tripCard(t,config,{demo});
    assert.match(card.content.text(),/Tomorrow · 08:15/);
    card.hass = {states:{demo:{...demo,state:"unavailable"}}};
    assert.match(card.content.text(),/No data/);
    assert.doesNotMatch(card.content.text(),/Tomorrow|08:15/);
    assert.equal(card.content.children[0].disabled,false);
    card.setConfig({...config,tile_stop:false});
    assert.doesNotMatch(card.content.text(),/Example/);
    card.hass = {states};
    assert.match(card.content.text(),/Test A/);
  }
});

test("explicit transport modes govern badges and icons on board and tile", async t => {
  t.mock.method(Date, "now", () => now);
  for (const [line, mode, icon] of [
    ["1", "BUS", "mdi:bus"], ["M1", "BUS", "mdi:bus"], ["R1", "BUS", "mdi:bus"],
    ["WKD", "BUS", "mdi:bus"], ["151", "BUS", "mdi:bus"],
    ["151", "TRAM", "mdi:tram"], ["151", "SUBWAY", "mdi:subway-variant"],
    ["1", "SUBURBAN", "mdi:train"], ["WKD", "REGIONAL_RAIL", "mdi:train"],
    ["1", "RAIL", "mdi:train"], ["1", "REGIONAL_FAST_RAIL", "mdi:train"], ["EN406", "NIGHT_RAIL", "mdi:train"],
  ]) {
    const demo = sensor(line, at(5));
    demo.attributes["Line, Transport Mode"] = mode;
    const card = await tripCard(t, {realtime:false}, {demo});
    assert.equal(card.content.all().find(n=>n.className === "ztm-icon").icon, icon);
    card.setConfig({entity:"demo", tile:true,tile_size:"large",realtime:false});
    assert.equal(card.content.all().find(n=>n.className === "tile-icon").icon, icon);
  }
});

test("the picker excludes foreign registry entries and tolerates removed entities", () => {
  const Card = tags.get("ztm-warsaw-card");
  const demo = sensor("101", at(5));
  Object.assign(demo.attributes, {"Stop, ID":"TEST","Stop, Number":"01"});
  const hass = {states:{"sensor.a":demo,"sensor.b":demo,"sensor.c":demo},
    entities:{"sensor.a":{platform:"ztm_warsaw"},"sensor.b":{platform:"other"}}};
  assert.deepEqual(Card.getStubConfig(hass).entities, ["sensor.a","sensor.c"]);
  const editor = Card.getConfigElement();
  editor.isConnected = true;
  editor.setConfig({entities:["sensor.removed"]});
  editor.hass = hass;
  assert.deepEqual(editor.directions(), []);
  editor.forms.get("display").dispatchEvent(new CustomEvent("value-changed",
    {detail:{value:{display:undefined}}}));
  assert.equal(editor.config.tile, false);
  assert.deepEqual(editor.config.entities, ["sensor.removed"]);
  const card = new Card();
  card.setConfig({});
  assert.deepEqual(card.config.entities, []);
});

test("incomplete legacy and malformed provider times cannot masquerade as departures", () => {
  const demo = sensor("101", at(5), "09:00");
  demo.attributes["Upcoming, Departure Day"] = "unknown";
  delete demo.attributes["Upcoming, Headsign"];
  demo.attributes["Upcoming, Wheelchair Accessible"] = true;
  const legacy = board({demo}, ["demo"], 5, now);
  assert.deepEqual(legacy.rows.map(r => [r.headsign,r.accessible]), [["",true]]);
  const invalid = {...demo,attributes:{...demo.attributes,"Line, Number":undefined}};
  assert.deepEqual(board({demo:invalid}, ["demo"], 5, now), {rows:[],unavailable:true});
  demo.attributes["Walking time, Minutes"] = 20;
  const pages = new Map([["demo",{expires:now+60000, rows:[
    {scheduled:at(6),estimated:"invalid",headsign:"Bad"},
    {scheduled:at(7),estimated:at(7),headsign:"Good"},
    {scheduled:"invalid",headsign:"Bad plan"},
  ]}]]);
  const result = board({demo}, ["demo"], 5, now, {walking:false}, pages);
  assert.deepEqual(result.rows.map(r=>r.headsign), ["","Good"]);
});

test("empty boards distinguish an uncertain day and startup without fixed height", async t => {
  t.mock.method(Date,"now",()=>now);
  const old = sensor("REGIO",at(-5));
  const card = await tripCard(t,{realtime:false,show_tomorrow:false,limit:1},{demo:old});
  assert.equal(card.content.children[0].className,"state compact-state");
  assert.match(card.content.text(),/No matching departures today/);
  card.setConfig({entity:"demo",fixed_height:false,realtime:false});
  card.hass = {config:{state:"STARTING"},states:{}};
  assert.equal(card.content.all().filter(n=>n.className==="skeleton-row").length,1);
  card.hass = {states:{demo:sensor("REGIO",at(5))}};
  assert.equal(card.content.all().find(n=>n.className==="ztm-icon").icon,"mdi:bus");
});

test("empty tile does not retain previous destination or arm a map", async t => {
  t.mock.method(Date,"now",()=>now);
  const demo = sensor("101",at(5));
  const card = await tripCard(t,{tile:true,realtime:false},{demo});
  const tile = card.content.children[0];
  tile.dispatchEvent(new Event("click"));
  assert.equal(card.dialog.open,true);
  card.hass = {...card._hass,states:{demo:sensor("101",at(8))}};
  assert.equal(card.dialog.open,false);
  assert.match(tile.text(),/8 min/);
  tile.dispatchEvent(new Event("click"));
  card.hass = {...card._hass,states:{demo:sensor("101",at(-5))}};
  assert.equal(card.dialog.open,false);
  assert.equal(tile.disabled,true);
  tile.dispatchEvent(new Event("pointerenter"));
  assert.equal(card.prepared,undefined);
  card.hass = {config:{state:"STARTING"},states:{}};
  card.waitUntil = undefined;
  card.render();
  assert.equal(tile.all().filter(n=>n.className==="skeleton-row").length,1);
});

test("a concurrent refresh never duplicates requests or continues a retired multi-line poll", async t => {
  t.mock.method(Date,"now",()=>now);
  const card = document.createElement("ztm-warsaw-card");
  t.after(()=>card.disconnectedCallback());
  const pending = Promise.withResolvers();
  const callWS = t.mock.fn(()=>pending.promise);
  card.hass = {states:{a:states.demo,b:states.demo},callWS};
  card.setConfig({entities:["a","b"]});
  const first = card.refresh();
  await card.refresh();
  assert.equal(callWS.mock.callCount(),1);
  card.setConfig({entities:[]});
  pending.resolve({age:0,rows:[]});
  await first;
  assert.equal(callWS.mock.callCount(),1);
  assert.equal(card.pages.size,0);
});

test("grid metadata is safe before configuration and accessibility stays configurable on tiles", async t => {
  t.mock.method(Date,"now",()=>now);
  const unconfigured = document.createElement("ztm-warsaw-card");
  assert.equal(unconfigured.getCardSize(),5);
  assert.deepEqual(unconfigured.getGridOptions(),{columns:12,min_columns:6,max_columns:12});
  const card = await tripCard(t,{tile:true,detail_accessibility:false},states,
    [{scheduled:at(5),headsign:"Test A",wheelchair:true}]);
  assert.equal(card.content.all().some(n=>n.className==="row-access"),false);
  card.setConfig({entity:"demo",tile:true,detail_accessibility:true});
  assert.ok(card.content.all().some(n=>n.icon==="mdi:wheelchair-accessibility"));
});

test("the next day can omit a destination without keeping the old label", async t => {
  t.mock.method(Date,"now",()=>now);
  const demo = sensor("101",at(1440));
  const card = await tripCard(t,{realtime:false,show_tomorrow:false},{demo});
  assert.equal(card.nextDestination.textContent,"Test A");
  const updated = {...demo,attributes:{...demo.attributes,"Upcoming, Headsign":""}};
  card.hass = {...card._hass,states:{demo:updated}};
  assert.equal(card.nextDestination.textContent,"");
  assert.equal(card.nextDestination.title,"");
});

test("render and refresh remain safe across incomplete setup and disabled polling", async t => {
  t.mock.method(Date,"now",()=>now);
  t.mock.timers.enable({apis:["setTimeout"]});
  const card = document.createElement("ztm-warsaw-card");
  t.after(()=>card.disconnectedCallback());
  card.isConnected = true;
  card.render();
  assert.equal(card.content.children.length,0);
  card.setConfig({entity:"demo",realtime:false});
  card.render();
  assert.equal(card.content.children.length,0);
  const callWS = t.mock.fn(async()=>({age:0,rows:[]}));
  card.hass = {states,callWS};
  card.connectedCallback();
  await card.refresh();
  assert.equal(callWS.mock.callCount(),1);
  t.mock.timers.tick(180000);
  assert.equal(callWS.mock.callCount(),1);
});

test("a navigation tile and a disabled detail map do not preload map helpers", async t => {
  t.mock.method(Date,"now",()=>now);
  const helpers = t.mock.fn();
  window.loadCardHelpers = helpers;
  t.after(()=>{delete window.loadCardHelpers;});
  const card = await tripCard(t,{tile:true,navigation_path:"/dashboard-test/board"},withPosition(at(0)),[gpsRow]);
  card.content.children[0].dispatchEvent(new Event("pointerenter"));
  assert.equal(helpers.mock.callCount(),0);
  card.setConfig({entity:"demo",tile:true,detail_map:false});
  card.content.children[0].dispatchEvent(new Event("focus"));
  assert.equal(helpers.mock.callCount(),0);
});

test("even an already dispatched stale map timeout cannot remove a newer dialog map", async t => {
  t.mock.method(Date,"now",()=>now);
  const callbacks = [];
  const original = globalThis.setTimeout;
  t.mock.method(globalThis,"setTimeout",(callback,delay,...args)=>{
    if (delay===4000) callbacks.push(callback);
    return original(callback,delay,...args);
  });
  const pending = Promise.withResolvers();
  window.loadCardHelpers = ()=>pending.promise;
  t.after(()=>{delete window.loadCardHelpers;});
  const card = await tripCard(t,{},withPosition(at(0)),[gpsRow]);
  card.content.children[0].dispatchEvent(new Event("click"));
  const old = card.map;
  card.dialog.dispatchEvent(new Event("closed"));
  card.content.children[0].dispatchEvent(new Event("click"));
  const current = card.map;
  assert.notEqual(current,old);
  assert.equal(callbacks.length,2);
  callbacks[0]();
  assert.equal(card.map,current);
  assert.equal(card.dialog.open,true);
  pending.resolve({createCardElement:()=>document.createElement("hui-map-card")});
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(card.map,current);
});

test("the editor groups a migrated stop and a new line by resolved boarding ID", () => {
  const item = (id, place) => ({attributes:{"Stop, ID":id, "Stop, Name":"Test", "Stop, Number":"01",
    "Line, Number":"151", "Upcoming, Departure Day":"today", "Stop, Transitous ID":place}});
  const grouped = sources({states:{"sensor.a":item("1234","place"),"sensor.b":item("t000","place"),"sensor.c":item("t001","other")}});
  assert.deepEqual(grouped.map(row=>row.stop),["place","place","other"]);
});

test("tomorrow's departure shows the boarding time and later trips without a second origin clock", async t => {
  t.mock.method(Date, "now", () => Date.parse("2026-01-03T22:20:00Z"));
  const rows = ["05:37", "05:53", "06:21", "06:49"].map((time, i) => ({
    scheduled:"2026-01-04T" + time + ":00+01:00", headsign:"Test A",
    trip:"20260104_" + ["05:03","05:19","05:47","06:15"][i] + "_pl-Warszawa_test",
  }));
  const data = {demo:sensor("126", rows[0].scheduled)};
  for (const config of surfaces) {
    const card = await tripCard(t, config, data, rows);
    tapFirst(card);
    assert.match(card.dialog.text(), /Scheduled Tomorrow · 05:37 Next departures Tomorrow · 05:53 Tomorrow · 06:21 Tomorrow · 06:49/);
    assert.doesNotMatch(card.dialog.text(), /05:03|Scheduled start|No confirmed GPS/);
    assert.equal(hasMarker(card.dialog, "no-pin"), false);
  }
});

test("a fresh position can appear in an open dialog before the trip starts", async t => {
  t.mock.method(Date, "now", () => now);
  const trip = "20260103_08:16_pl-Warszawa_test";
  const row = {...gpsRow, trip, gps:{entity:markerId, trip}};
  const card = await tripCard(t, {}, states, [row]);
  tapFirst(card);
  assert.equal(hasMarker(card.dialog, "no-pin"), false);
  assert.equal(hasMarker(card.frame, "gps"), false);
  card.hass = {...card._hass, states:withPosition(at(0), trip)};
  assert.ok(hasMarker(card.frame, "gps"));
  assert.match(card.dialog.text(), /Vehicle TEST GPS position 08:15/);
  assert.doesNotMatch(card.dialog.text(), /08:16/);
});

test("the origin controls when to show GPS notices without adding another clock", async t => {
  let stamp = now;
  t.mock.method(Date, "now", () => stamp);
  const row = {scheduled:at(10), headsign:"Test A", trip:"20260103_08:16_pl-Warszawa_test"};
  const card = await tripCard(t, {}, states, [row]);
  card.content.children[0].dispatchEvent(new Event("click"));
  assert.equal(hasMarker(card.dialog, "no-pin"), false);
  assert.equal(card.selected.wake, Date.parse(at(1)));
  stamp += 60000;
  card.render();
  assert.match(card.dialog.text(), /No confirmed GPS/);
  assert.doesNotMatch(card.dialog.text(), /Scheduled start/);
  assert.equal(card.dialog.querySelectorAll("hui-map-card").length, 0);
  const night = await tripCard(t, {}, states, [{...row, trip:"20260102_24:45_pl-Warszawa_test"}]);
  night.content.children[0].dispatchEvent(new Event("click"));
  assert.match(night.dialog.text(), /No confirmed GPS/);
  assert.doesNotMatch(night.dialog.text(), /Scheduled start/);
  for (const trip of ["20260230_08:15_pl-Warszawa_test", "20260103_08:30_pl-Warszawa_test", "unknown"]) {
    const other = await tripCard(t, {}, states, [{...row, trip}]);
    other.content.children[0].dispatchEvent(new Event("click"));
    assert.match(other.dialog.text(), /No confirmed GPS/);
    assert.doesNotMatch(other.dialog.text(), /Scheduled start/);
  }
});

test("line map includes both directions without borrowing a vehicle for the selected trip", async t => {
  let stamp = now;
  t.mock.method(Date, "now", () => stamp);
  const maps = [];
  window.loadCardHelpers = async () => ({createCardElement:config => {
    maps.push(config.entities);
    return document.createElement("hui-map-card");
  }});
  t.after(() => { delete window.loadCardHelpers; });
  const marker = (extra = {}) => ({state:"1", attributes:{source:"ztm_warsaw", Line:"000",
    "Vehicle number":"1", "Position time":at(0), ...extra}});
  const data = {...states, "geo_location.removed":undefined, "geo_location.a":marker({attribution:"Data: zbiorkom.live"}), "geo_location.b":marker({"Vehicle number":"2",Direction:"Other"}),
    "geo_location.c":marker({Line:"001"}), "geo_location.d":marker({source:"other"}),
    "geo_location.e":marker({"Position time":at(-2)}), "geo_location.f":{...marker(),state:"unavailable"}};
  const card = await tripCard(t, {}, data, [{scheduled:at(45), headsign:"Test A"}]);
  card.content.children[0].dispatchEvent(new Event("click"));
  assert.match(card.dialog.text(), /All vehicles on line 000 \(2\)/);
  const toggle = () => card.toggle.dispatchEvent(new Event("click"));
  toggle();
  await new Promise(resolve => setImmediate(resolve));
  assert.deepEqual(maps[0], ["geo_location.a","geo_location.b"]);
  assert.equal(card.dialog.querySelectorAll("a")[0].href, "https://zbiorkom.live/");
  assert.match(card.dialog.text(), /Selected trip/);
  assert.match(card.dialog.text(), /No confirmed GPS/);
  toggle();
  assert.equal(card.dialog.querySelectorAll("hui-map-card").length, 0);
  toggle();
  card.hass = {...card._hass, states:{...data,"geo_location.a":marker({Line:"001"})}};
  await new Promise(resolve => setImmediate(resolve));
  assert.deepEqual(maps.at(-1), ["geo_location.b"]);
  stamp += 90000;
  card.render();
  assert.equal(card.toggle, undefined);
  assert.equal(card.dialog.querySelectorAll("hui-map-card").length, 0);
});

test("only a GPS outage with a confirmed city notice shows municipal maintenance", async t => {
  t.mock.method(Date, "now", () => now);
  const row = {scheduled:at(10), headsign:"Test A", city_maintenance:true};
  const maintenance = {...row, gps_unavailable:true};
  for (const [departure, expected] of [
    [row, /No confirmed GPS/],
    [maintenance, /GPS unavailable · Warsaw’s open data portal reports maintenance/],
    [{...maintenance, city_maintenance:"true"}, /GPS data temporarily unavailable/],
  ]) {
    const card = await tripCard(t, {}, states, [departure]);
    card.content.children[0].dispatchEvent(new Event("click"));
    assert.match(card.dialog.text(), expected);
  }
  const before = await tripCard(t, {}, states, [{...maintenance, trip:"20260103_08:16_pl-Warszawa_test"}]);
  tapFirst(before);
  assert.equal(hasMarker(before.dialog, "no-pin"), false);
  assert.doesNotMatch(before.dialog.text(), /maintenance|08:16/);
  const pl = await tripCard(t, {}, states, [maintenance]);
  pl.hass = {...pl._hass, language:"pl-PL"};
  pl.content.children[0].dispatchEvent(new Event("click"));
  assert.match(pl.dialog.text(), /Warszawa informuje o pracach serwisowych/);
});

test("details distinguish a GPS outage from an indirect match and a missing trip", async t => {
  t.mock.method(Date, "now", () => now);
  const outage = await tripCard(t, {}, states, [{scheduled:at(10), headsign:"Test A", gps_unavailable:true}]);
  outage.content.children[0].dispatchEvent(new Event("click"));
  assert.match(outage.dialog.text(), /GPS data temporarily unavailable/);
  assert.doesNotMatch(outage.dialog.text(), /No confirmed GPS/);
  const known = {scheduled:at(10), headsign:"Test A", gps_unavailable:true};
  const before = await tripCard(t, {}, states, [{...known, trip:"20260103_08:16_pl-Warszawa_test"}]);
  tapFirst(before);
  assert.equal(hasMarker(before.dialog, "no-pin"), false);
  const running = await tripCard(t, {}, states, [{...known, trip:"20260103_08:14_pl-Warszawa_test"}]);
  tapFirst(running);
  assert.match(running.dialog.text(), /GPS data temporarily unavailable/);
  const data = withPosition(at(0));
  data[markerId].attributes["Trip match"] = "schedule";
  const backup = await tripCard(t, {}, data, [gpsRow]);
  backup.content.children[0].dispatchEvent(new Event("click"));
  assert.match(backup.dialog.text(), /Trip matched by schedule/);
  assert.equal(backup.dialog.querySelectorAll("a")[0].href, "https://zbiorkom.live/");
  assert.equal(backup.frame.querySelectorAll("a").length, 0);
  assert.ok(backup.frame.all().some(n => n.className === "gps"));
  assert.match(backup.dialog.text(), /TEST/);
});

const surfaces = [{}, {tile:true, tile_size:"small"}, {tile:true, tile_size:"large"}];
const hasMarker = (node, name) => node.all().some(n => n.className === name);
const tapFirst = card => card.content.children[0].dispatchEvent(new Event("click"));

test("supplemental clocks agree without a dashboard footer and details retain the source", async t => {
  let stamp = now;
  t.mock.method(Date, "now", () => stamp);
  const first = {trip:"first", scheduled:at(10), headsign:"Test A", zbiorkom:{estimated:at(14)}};
  const second = {trip:"second", scheduled:at(16), headsign:"Test B", estimated:at(16)};
  for (const config of surfaces) {
    stamp = now;
    const card = await tripCard(t, config, states, [first, second]);
    const front = card.content.children[0];
    assert.match(front.text(), /Test A/);
    assert.match(front.text(), /08:29/);
    assert.equal(hasMarker(front, "on-time"), false);
    assert.deepEqual(card.frame.querySelectorAll("a").map(link => link.href),
      []);
    if (config.tile) assert.equal(card.frame.children.length, 1);
    tapFirst(card);
    assert.equal(card.dialog.headerTitle, "000 → Test A");
    assert.match(card.dialog.text(), /Expected 08:29 Scheduled 08:25/);
    assert.equal(card.dialog.querySelectorAll("a")[0].text(), "Data: zbiorkom.live");
    card.hass = {...card._hass, language:"pl-PL"};
    const links = card.dialog.querySelectorAll("a");
    assert.equal(links.length, 1);
    assert.equal(links[0].text(), "Dane: zbiorkom.live");
    assert.equal(links[0].href, "https://zbiorkom.live/");
    assert.equal(links[0].target, "_blank");
    assert.equal(links[0].rel, "noopener noreferrer");
    const [external] = links[0].querySelectorAll("ha-icon");
    assert.equal(external.icon, "mdi:open-in-new");
    assert.equal(external.ariaHidden, "true");
    stamp += 121000;
    card.render();
    assert.equal(card.dialog.querySelectorAll("a").length, 0);
    assert.doesNotMatch(card.frame.text(), /08:29|zbiorkom/);
  }
});

test("a live board keeps the direction filter in details and closes on loss of its sensor", async t => {
  t.mock.method(Date, "now", () => now);
  const rows = [
    {trip:"a", scheduled:at(10), headsign:"Test A", zbiorkom:{estimated:at(11)}},
    {trip:"b", scheduled:at(12), headsign:"Test B", zbiorkom:{estimated:at(13)}},
    {trip:"c", scheduled:at(20), headsign:"Test A", zbiorkom:{estimated:at(21)}},
  ];
  for (const offline of [{}, {demo:{...states.demo, state:"unavailable"}}]) {
    const card = await tripCard(t, {direction:"Test A", detail_direction:false}, states, rows);
    tapFirst(card);
    card.hass = {...card._hass, states:{demo:{...states.demo, state:"unknown"}}};
    card.render();
    assert.equal(card.dialog.open, true);
    assert.match(card.dialog.text(), /08:26.*08:36/);
    assert.doesNotMatch(card.dialog.text(), /Test B|08:28/);
    assert.match(card.frame.text(), /08:26.*08:36/);
    assert.doesNotMatch(card.frame.text(), /zbiorkom/);
    card.hass = {...card._hass, states:offline};
    card.render();
    assert.equal(card.dialog.open, false);
    assert.equal(card.dialog.querySelectorAll("a").length, 0);
  }
});

test("a delayed departure and its map survive the scheduled time on every surface", async t => {
  let stamp = now;
  t.mock.method(Date, "now", () => stamp);
  t.after(() => { delete window.loadCardHelpers; });
  const first = {...gpsRow, scheduled:at(1), zbiorkom:{estimated:at(4)}};
  const next = {trip:"next", scheduled:at(11), headsign:"Test B"};
  for (const config of surfaces) {
    stamp = now;
    const pending = Promise.withResolvers();
    window.loadCardHelpers = () => pending.promise;
    const data = {...withPosition(at(0)), demo:sensor("000", at(1))};
    const card = await tripCard(t, config, data, [first, next]);
    tapFirst(card);
    assert.match(card.dialog.text(), /Expected 08:19 Scheduled 08:16/);
    stamp += 61000;
    card.render();
    assert.match(card.content.children[0].text(), /Test A.*08:19/);
    assert.doesNotMatch(card.frame.text(), /zbiorkom/);
    assert.ok(hasMarker(card.frame, "gps"));
    assert.equal(card.dialog.open, true);
    assert.equal(card.dialog.headerTitle, "000 → Test A");
    assert.match(card.dialog.text(), /Vehicle TEST/);
    assert.match(card.dialog.text(), /Data: zbiorkom.live/);
    pending.resolve({createCardElement:() => document.createElement("hui-map-card")});
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(card.dialog.querySelectorAll("hui-map-card").length, 1);
    const page = card.pages.get("demo");
    card.pages.set("demo", {...page, rows:[next, {...first, zbiorkom:{estimated:at(3)}}]});
    card.render();
    assert.match(card.dialog.text(), /Expected 08:18/);
    stamp = page.expires;
    card.render();
    assert.equal(card.dialog.open, false);
    assert.equal(card.map, undefined);
  }
});

test("a delayed tile waits for a new reading before closing a delayed trip", async t => {
  let stamp = now;
  t.mock.method(Date, "now", () => stamp);
  const timers = new Map();
  t.mock.method(globalThis, "setTimeout", (fn, ms) => {
    timers.set(fn, ms);
    return fn;
  });
  const first = {trip:"last", scheduled:at(1), headsign:"Test A", estimated:at(1.5)};
  const card = await tripCard(t, {tile:true}, {demo:sensor("000", at(1))}, [first]);
  tapFirst(card);
  stamp += 61000;
  card.render();
  assert.equal(card.content.children[0].disabled, false);
  assert.equal(card.dialog.open, true);
  assert.equal(timers.get(card.timer), 29001);
  stamp += timers.get(card.timer);
  card.timer();
  assert.equal(card.dialog.open, true);
  assert.ok(timers.get(card.timer) > 0);
  stamp += timers.get(card.timer);
  card.timer();
  assert.equal(card.dialog.open, false);
});

test("a replacement, withdrawn forecast or cancellation cannot prolong an elapsed trip", async t => {
  let stamp = now;
  t.mock.method(Date, "now", () => stamp);
  const row = {trip:"first", scheduled:at(1), headsign:"Test A", zbiorkom:{estimated:at(4)}};
  for (const change of [{trip:"other"}, {scheduled:at(0)}, {zbiorkom:null}, {zbiorkom:{cancelled:true}}]) {
    stamp = now;
    const card = await tripCard(t, {}, {demo:sensor("000", at(1))}, [row]);
    tapFirst(card);
    stamp += 61000;
    card.render();
    assert.equal(card.dialog.open, true);
    const page = card.pages.get("demo");
    card.pages.set("demo", {...page, rows:[{...row, ...change}]});
    card.render();
    assert.equal(card.dialog.open, false);
  }
});

test("secondary cancellations remove countdowns and pins on every surface", async t => {
  t.mock.method(Date, "now", () => now);
  const row = {...gpsRow, wheelchair:true, zbiorkom:{cancelled:true}};
  for (const config of surfaces) {
    const card = await tripCard(t, {...config, show_cancelled:false}, withPosition(at(0)), [row]);
    assert.doesNotMatch(card.frame.text(), /08:25|Test A|Cancelled/);
    assert.equal(hasMarker(card.frame, "gps"), false);
  }
  const card = await tripCard(t, {}, withPosition(at(0)), [row]);
  assert.match(card.frame.text(), /Cancelled/);
  assert.doesNotMatch(card.frame.text(), /zbiorkom/);
  assert.equal(hasMarker(card.frame, "gps"), false);
  tapFirst(card);
  assert.match(card.dialog.text(), /Cancelled.*Data: zbiorkom.live/);
  assert.doesNotMatch(card.dialog.text(), /Vehicle TEST/);
  assert.equal(card.map, undefined);
});

test("a recovered marker needs a new authorized link before the next page poll", async t => {
  t.mock.method(Date, "now", () => now);
  for (const config of surfaces) {
    const rows = [{...gpsRow, trip:"example", gps:undefined}];
    const card = await tripCard(t, config, states, rows);
    assert.equal(hasMarker(card.frame, "gps"), false);
    const data = withPosition(at(0));
    data[markerId].attributes.source = "ztm_warsaw";
    rows[0] = {...gpsRow, trip:"example"};
    card.hass = {...card._hass, states:data};
    await new Promise(resolve => setImmediate(resolve));
    assert.ok(hasMarker(card.frame, "gps"));
  }
});

test("switching GPS feeds keeps the pin on every surface and the credit inside details", async t => {
  t.mock.method(Date, "now", () => now);
  for (const config of surfaces) {
    const card = await tripCard(t, config, withPosition(at(0)), [gpsRow]);
    assert.ok(hasMarker(card.frame, "gps"));
    const data = withPosition(at(0));
    data[markerId].attributes.attribution = "Data: zbiorkom.live";
    card.hass = {...card._hass, states:data};
    assert.ok(hasMarker(card.frame, "gps"));
    assert.doesNotMatch(card.frame.text(), /zbiorkom|Vehicle TEST/);
    assert.equal(card.frame.querySelectorAll("a").length, 0);
    tapFirst(card);
    assert.match(card.dialog.text(), /Vehicle TEST/);
    assert.match(card.dialog.text(), /Data: zbiorkom.live/);
    card.hass = {...card._hass, states:withPosition(at(0))};
    assert.ok(hasMarker(card.frame, "gps"));
    assert.doesNotMatch(card.dialog.text(), /zbiorkom/);
  }
});

test("an upcoming assignment shows the same pin until the vehicle is reassigned", async t => {
  t.mock.method(Date, "now", () => now);
  for (const config of surfaces) {
    const data = withPosition(at(0), "current");
    data[markerId].attributes["Upcoming trip IDs"] = ["example"];
    data[markerId].attributes["Trip match"] = "schedule";
    const card = await tripCard(t, config, data, [{...gpsRow, trip:"example"}]);
    assert.ok(hasMarker(card.frame, "gps"));
    tapFirst(card);
    assert.match(card.dialog.text(), /Vehicle TEST/);
    card.hass = {...card._hass, states:withPosition(at(0), "current")};
    assert.equal(hasMarker(card.frame, "gps"), false);
    assert.doesNotMatch(card.dialog.text(), /Vehicle TEST/);
  }
});

test("the GPS indicator needs a fresh position for this departure, even with a busy line map", async t => {
  t.mock.method(Date, "now", () => now);
  const position = withPosition(at(0));
  const attrs = position[markerId].attributes;
  attrs.source = "ztm_warsaw";
  attrs["Trip match"] = "schedule";
  for (const config of surfaces) {
    const row = {...gpsRow, trip:"example"};
    const card = await tripCard(t, config, position, [row]);
    assert.ok(hasMarker(card.frame, "gps"));
    for (const change of [{"Trip ID":"other"}, {Line:"999"}, {"Position time":at(-1.5)}]) {
      card.hass = {...card._hass, states:{...position, [markerId]:{state:"1", attributes:{...attrs, ...change}}}};
      assert.equal(hasMarker(card.frame, "gps"), false);
      card.hass = {...card._hass, states:position};
      assert.ok(hasMarker(card.frame, "gps"));
    }
    const wrong = await tripCard(t, config, position, [{...row, trip:"different"}]);
    assert.equal(hasMarker(wrong.frame, "gps"), false);
    const disabled = await tripCard(t, {...config, show_gps:false}, position, [row]);
    assert.equal(hasMarker(disabled.frame, "gps"), false);
  }
});

test("only displayed later predictions receive a credit, in predicted order", async t => {
  t.mock.method(Date, "now", () => now);
  const base = {headsign:"Test A", scheduled:at(10), estimated:at(10)};
  const rows = [base, {headsign:"Test A", scheduled:at(20), zbiorkom:{estimated:at(18)}},
    {...base, scheduled:at(19), estimated:at(19)}];
  const hidden = await tripCard(t, {detail_count:0}, states, rows);
  tapFirst(hidden);
  assert.match(hidden.dialog.text(), /On time/);
  assert.doesNotMatch(hidden.dialog.text(), /zbiorkom/);
  const shown = await tripCard(t, {detail_count:1}, states, rows);
  tapFirst(shown);
  assert.match(shown.dialog.text(), /08:33 -2 min/);
  assert.doesNotMatch(shown.dialog.text(), /08:34/);
  assert.equal(shown.dialog.querySelectorAll("a").length, 1);
  assert.match(shown.frame.text(), /08:33.*08:34/);
  assert.doesNotMatch(shown.frame.text(), /zbiorkom/);
});

test("invalid detail estimates leave the schedule intact and early trips never count below zero", async t => {
  t.mock.method(Date, "now", () => now);
  const open = async estimated => {
    const card = await tripCard(t, {}, states, [{...gpsRow, zbiorkom:{estimated}}]);
    tapFirst(card);
    return card.dialog;
  };
  for (const value of ["bad", at(1450)]) assert.doesNotMatch((await open(value)).text(), /On time|Expected|zbiorkom/);
  const early = await tripCard(t, {}, states, [{...gpsRow, zbiorkom:{estimated:at(-1)}}]);
  assert.doesNotMatch(early.frame.text(), /Test A|08:25|08:14|zbiorkom/);
});

test("sub-minute details show punctuality and keep the overview free of extra text", async t => {
  t.mock.method(Date, "now", () => now);
  const first = {headsign:"Test A", scheduled:at(10), estimated:at(10 + 2/60), prediction_source:"zbiorkom.live"};
  const next = {...first, scheduled:at(20), estimated:at(20 - 19/60)};
  const card = await tripCard(t, {}, states, [first,next]);
  card.content.children[0].dispatchEvent(new Event("click"));
  assert.doesNotMatch(card.content.text(), /\+2 s|-19 s/);
  assert.doesNotMatch(card.dialog.text(), /\+2 s|-19 s/);
  assert.match(card.dialog.text(), /On time/);
  assert.equal(hasMarker(card.dialog, "on-time"), true);
  assert.equal(hasMarker(card.content, "on-time"), true);
  assert.doesNotMatch(card.frame.text(), /zbiorkom/);
});

test("a fresh update can move an open departure behind a faster trip without switching its identity", async t => {
  t.mock.method(Date, "now", () => now);
  const a = {trip:"a", scheduled:at(10), headsign:"Test A", estimated:at(10)};
  const b = {trip:"b", scheduled:at(12), headsign:"Test B", estimated:at(12), zbiorkom:{estimated:at(20)}};
  for (const config of surfaces) {
    const card = await tripCard(t, {...config, limit:1}, states, [a, b]);
    assert.ok(hasMarker(card.frame, "on-time"));
    tapFirst(card);
    assert.match(card.dialog.text(), /On time/);
    const page = card.pages.get("demo");
    card.pages.set("demo", {...page, rows:[{...a, estimated:at(14)}, b]});
    card.render();
    assert.match(card.content.children[0].text(), /Test B/);
    assert.match(card.frame.text(), /08:27/);
    assert.doesNotMatch(card.frame.text(), /zbiorkom|08:35/);
    assert.match(card.dialog.text(), /Expected 08:29/);
    assert.equal(card.dialog.headerTitle, "000 → Test A");
  }
});

test("a sensor advancing past a delayed trip cannot remove it before the live clock", async t => {
  let stamp = now;
  t.mock.method(Date, "now", () => stamp);
  const first = {trip:"176-a", scheduled:at(0), headsign:"Test A", estimated:at(65/60)};
  const next = {trip:"176-b", scheduled:at(20), headsign:"Test B"};
  for (const config of surfaces) {
    stamp = now;
    const card = await tripCard(t, config, {demo:sensor("176", at(0))}, [first,next]);
    stamp = now + 31000;
    card.hass = {...card._hass, states:{demo:sensor("176", at(20))}};
    assert.match(card.content.children[0].text(), /08:16/);
    assert.match(card.content.children[0].text(), /Test A/);
    stamp = now + 64999;
    card.render();
    assert.match(card.content.children[0].text(), /Test A/);
    stamp = now + 65001;
    await card.refresh();
    assert.match(card.content.children[0].text(), /Test B/);
    assert.doesNotMatch(card.frame.text(), /08:16|zbiorkom/);
  }
});

test("an open train stays past its scheduled time until a new reading withdraws the delay", async t => {
  let stamp = now;
  t.mock.method(Date, "now", () => stamp);
  const first = {trip:"north", scheduled:at(0), estimated:at(1), headsign:"Test A"};
  const next = {trip:"south", scheduled:at(23), headsign:"Test B"};
  const sensorAfter = sensor("S4", next.scheduled);
  sensorAfter.attributes["Upcoming, Headsign"] = next.headsign;
  for (const config of surfaces) {
    stamp = now - 17000;
    const card = await tripCard(t, config, {demo:sensor("S4", first.scheduled)}, [first, next]);
    tapFirst(card);
    stamp = now + 34000;
    card.hass = {...card._hass, states:{demo:sensorAfter}};
    assert.match(card.content.children[0].text(), /Test A/);
    assert.equal(card.dialog.open, true);
    assert.match(card.dialog.text(), /Expected 08:16 Scheduled 08:15/);
    stamp = now + 47000;
    card._hass.callWS = async () => ({age:0, rows:[{...first, estimated:first.scheduled}, next]});
    await card.refresh();
    assert.equal(card.dialog.open, false);
    assert.match(card.content.children[0].text(), /Test B/);
    assert.doesNotMatch(card.frame.text(), /Test A|08:15|08:16/);
  }
});

test("a growing delay spans two readings without leaving the list, tiles or dialog", async t => {
  let stamp = now;
  t.mock.method(Date, "now", () => stamp);
  const first = {trip:"bus", scheduled:at(0), headsign:"Test A"};
  const next = {trip:"later", scheduled:at(30), headsign:"Test B"};
  const rows = seconds => [{...first, estimated:at(seconds/60)}, next];
  for (const config of surfaces) {
    stamp = now + 63000;
    const card = await tripCard(t, config, {demo:sensor("314", at(30))}, rows(111));
    tapFirst(card);
    stamp = now + 118000;
    card.render();
    assert.match(card.content.children[0].text(), /Test A/);
    assert.match(card.content.children[0].text(), / 0 +min/);
    assert.match(card.dialog.text(), /Expected 08:16 Scheduled 08:15/);
    assert.doesNotMatch(card.dialog.text(), /-0/);
    stamp = now + 126000;
    card._hass.callWS = async () => ({age:0, rows:rows(133)});
    await card.refresh();
    assert.match(card.content.children[0].text(), /Test A/);
    assert.equal(card.dialog.open, true);
    assert.match(card.dialog.text(), /Expected 08:17 Scheduled 08:15/);
    stamp = now + 187000;
    await card.refresh();
    assert.equal(card.dialog.open, false);
    assert.match(card.content.children[0].text(), /Test B/);
  }
});

test("waiting for a reading ends after one poll and respects walking and punctual departures", () => {
  const data = {demo:sensor("000", at(30))};
  const rows = [{scheduled:at(0), estimated:at(0.5), headsign:"Bus"}];
  const pages = new Map([["demo", {rows, expires:now+120000}]]);
  const first = ms => board(data, ["demo"], 1, now+ms, {}, pages).rows[0].headsign;
  assert.equal(first(89999), "Bus");
  assert.notEqual(first(90000), "Bus");
  data.demo.attributes["Walking time, Minutes"] = 1;
  assert.notEqual(first(31000), "Bus");
  data.demo.attributes["Walking time, Minutes"] = 0;
  rows[0].scheduled = at(0.5);
  assert.notEqual(first(31000), "Bus");
});

test("the last delayed trip and its dialog expire together when the page lapses", async t => {
  let stamp = now;
  t.mock.method(Date, "now", () => stamp);
  const timers = new Map();
  t.mock.method(globalThis, "setTimeout", (fn, ms) => {
    timers.set(fn, ms);
    return fn;
  });
  const first = {trip:"last", scheduled:at(1), headsign:"Test A", estimated:at(1.5)};
  const card = await tripCard(t, {tile:true}, {demo:sensor("000", at(1))}, [first]);
  tapFirst(card);
  stamp += 61000;
  card.render();
  assert.equal(card.content.children[0].disabled, false);
  assert.equal(card.dialog.open, true);
  assert.equal(timers.get(card.timer), 29001);
  stamp += timers.get(card.timer);
  card.timer();
  assert.equal(card.dialog.open, true);
  assert.ok(timers.get(card.timer) > 0);
  stamp += timers.get(card.timer);
  card.timer();
  assert.equal(card.content.children[0].disabled, true);
  assert.equal(card.dialog.open, false);
});

test("sub-minute differences show the planned minute and a dot on every surface", async t => {
  t.mock.method(Date, "now", () => now);
  for (const config of surfaces) {
    for (const seconds of [-59, -4, 0, 4, 59, 60, -60]) {
      const first = {trip:"one", headsign:"Test A", scheduled:at(10), estimated:at(10 + seconds/60)};
      const next = {trip:"two", headsign:"Test A", scheduled:at(20), estimated:at(20 - 19/60)};
      const card = await tripCard(t, config, states, [first,next]);
      const front = card.content.children[0];
      tapFirst(card);
      assert.equal(card.selected.row.at, Date.parse(first.estimated));
      assert.doesNotMatch(card.frame.text() + card.dialog.text(), /[+-]\d+ s/);
      assert.match(card.dialog.text(), /Next departures 08:35/);
      assert.ok(hasMarker(card.dialog, "on-time"));
      if (Math.abs(seconds) < 60) {
        assert.match(front.text(), /08:25/);
        assert.ok(hasMarker(front, "on-time"));
        assert.match(card.dialog.text(), /Scheduled 08:25 On time/);
        assert.doesNotMatch(card.dialog.text(), /Expected/);
        assert.equal(front.querySelectorAll("s").length, 0);
      } else {
        const label = seconds > 0 ? "+1 min" : "-1 min";
        assert.ok(front.text().includes(label));
        assert.ok(card.dialog.text().includes(label));
        assert.equal(hasMarker(front,"on-time"), false);
      }
    }
  }
});

test("deviation labels agree with the displayed clocks on the list, both tiles and in details", async t => {
  t.mock.method(Date, "now", () => now);
  for (const config of surfaces) {
    for (const [offset, seconds, clock, label] of [
      [0, 95, "08:26", "+1 min"], [0, 119, "08:26", "+1 min"], [0, 120, "08:27", "+2 min"],
      [0, -61, "08:23", "-2 min"], [45, 80, "08:27", "+2 min"], [45, -95, "08:24", "-1 min"],
    ]) {
      const first = {trip:"one", headsign:"Test A", scheduled:at(10 + offset/60), estimated:at(10 + (offset + seconds)/60)};
      const next = {trip:"two", headsign:"Test A", scheduled:at(20), estimated:at(20 + 95/60)};
      const data = {demo:sensor("000", first.scheduled)};
      const card = await tripCard(t, config, data, [first, next]);
      assert.ok(card.content.children[0].text().includes(clock));
      assert.ok(card.content.children[0].text().includes(label));
      tapFirst(card);
      assert.ok(card.dialog.text().includes("Expected " + clock + " Scheduled 08:25 " + label));
      assert.match(card.dialog.text(), /Next departures 08:36 \+1 min/);
      assert.equal(card.selected.row.at, Date.parse(first.estimated));
    }
  }
});

test("a filtered last train includes next morning trains in the same direction", async t => {
  const evening = Date.parse("2026-12-28T20:51:00Z");
  t.mock.method(Date, "now", () => evening);
  const event = (hour, headsign) => ({
    scheduled:new Date(evening + hour*60000).toISOString(), trip:"test"+hour, headsign,
  });
  const rows = [event(27,"North"),event(50,"South"),event(87,"North"),event(111,"Short turn"),
    event(470,"South"), event(530,"South"), event(590,"South")];
  const data = {demo:sensor("S4",rows[0].scheduled)};
  data.demo.attributes["Upcoming, Headsign"] = "North";
  for (const config of surfaces) {
    const card = await tripCard(t, {...config, direction:"South", limit:1}, data, rows);
    tapFirst(card);
    assert.match(card.dialog.text(), /22:41/);
    assert.match(card.dialog.text(), /Next departures Tomorrow · 05:41 Tomorrow · 06:41 Tomorrow · 07:41/);
    assert.doesNotMatch(card.dialog.text(), /23:42|23:18/);
    card.setConfig({...config, entity:"demo", direction:"South", show_tomorrow:false});
    tapFirst(card);
    assert.doesNotMatch(card.dialog.text(), /Tomorrow/);
  }
});

test("rail and metro keep live times without a misleading GPS outage", async t => {
  t.mock.method(Date, "now", () => now);
  for (const [mode,trip] of [["SUBWAY","metro"],["SUBURBAN","train"],[undefined,"20260103_08:15_pl-Polish-Trains_a"], [undefined,undefined]]) {
    const data = {demo:sensor("S4", at(10), "09:30")};
    data.demo.attributes["Line, Transport Mode"] = mode;
    if (!trip) data.demo.attributes["Stop, Transitous ID"] = "pl-Polish-Trains_test";
    const card = await tripCard(t, {}, data, [{trip, scheduled:at(10), estimated:at(10), headsign:"Test A"}]);
    card.content.children[0].dispatchEvent(new Event("click"));
    assert.match(card.dialog.text(), /On time/);
    assert.doesNotMatch(card.dialog.text(), /GPS|zbiorkom/);
    assert.equal(card.toggle, undefined);
  }
});

test("GPS recovery during a board request still requires a readable server link", async t => {
  t.mock.method(Date, "now", () => now);
  const missing = {...gpsRow, gps:undefined, trip:"example"};
  const card = await tripCard(t, {}, states, [missing]);
  const pending = Promise.withResolvers();
  let requests = 0;
  const callWS = async () => ++requests === 1 ? pending.promise : {age:0, rows:[missing]};
  card.hass = {...card._hass, callWS};
  const refreshing = card.refresh();
  const data = withPosition(at(0), "previous");
  Object.assign(data[markerId].attributes, {source:"ztm_warsaw", "Upcoming trip IDs":["example"]});
  card.hass = {...card._hass, states:data};
  pending.resolve({age:0, rows:[missing]});
  await refreshing;
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(requests, 2);
  assert.equal(hasMarker(card.frame, "gps"), false);
  card.hass = {...card._hass, states:{...data, "sensor.other":{state:"1"}}};
  assert.equal(requests, 2);
});

test("a bus 17 minutes past schedule can still be caught on foot until its new departure", async t => {
  t.mock.method(Date, "now", () => now);
  const delayed = {scheduled:at(-17), headsign:"Test A", trip:"late", zbiorkom:{estimated:at(4)}};
  const next = {scheduled:at(12), headsign:"Test B", trip:"next"};
  for (const config of surfaces) {
    for (const walk of [3, 5]) {
      const demo = sensor("000", at(12));
      demo.attributes["Walking time, Minutes"] = walk;
      const card = await tripCard(t, config, {demo}, [delayed, next]);
      assert.match(card.content.children[0].text(), walk === 3 ? /Test A.*08:19/ : /Test B/);
      if (walk === 3) {
        tapFirst(card);
        assert.match(card.dialog.text(), /Expected 08:19 Scheduled 07:58/);
      }
    }
  }
});

test("denied links retry on a changed candidate set but not ordinary movement", async t => {
  t.mock.method(Date, "now", () => now);
  const missing = {...gpsRow, gps:undefined, trip:"example"};
  const card = await tripCard(t, {}, states, [missing]);
  let requests = 0;
  const callWS = async () => {
    requests++;
    return {age:0, rows:[missing]};
  };
  async function move(latitude, disputed) {
    const data = withPosition(at(0));
    Object.assign(data[markerId].attributes, {source:"ztm_warsaw", latitude});
    if (disputed) data["geo_location.other"] = {...data[markerId],
      attributes:{...data[markerId].attributes, "Vehicle number":"OTHER"}};
    card.hass = {...card._hass, states:data, callWS};
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(hasMarker(card.frame, "gps"), false);
  }
  await move(52.1, true);
  await move(52.2, true);
  assert.equal(requests, 1);
  await move(52.3, false);
  await move(52.4, false);
  assert.equal(requests, 2);
  card.hass = {...card._hass, states};
  await move(52.5, false);
  assert.equal(requests, 3);
});

test("both tile sizes prefer Transitous even when a fallback reports a conflicting delay", async t => {
  t.mock.method(Date, "now", () => now);
  for (const tile_size of ["small", "large"]) {
    for (const minutes of [10, 11]) {
      const row = {...gpsRow, scheduled:at(10), estimated:at(minutes), zbiorkom:{estimated:at(17)}};
      const card = await tripCard(t, {tile:true, tile_size}, withPosition(at(0)), [row]);
      assert.equal(hasMarker(card.frame, "gps"), true);
      assert.equal(hasMarker(card.frame, "on-time"), minutes === 10);
      assert.match(card.frame.text(), minutes === 10 ? /08:25/ : /08:26/);
      if (minutes === 11) assert.match(card.frame.text(), /\+1 min/);
      assert.doesNotMatch(card.frame.text(), /08:32|zbiorkom/i);
      tapFirst(card);
      assert.match(card.dialog.text(), minutes === 10 ? /08:25/ : /08:26/);
      assert.doesNotMatch(card.dialog.text(), /08:32/);
    }
  }
});

test("a matching supplemental forecast shows punctuality on both tiles without a footer", async t => {
  t.mock.method(Date, "now", () => now);
  for (const config of surfaces.filter(c => c.tile)) {
    const card = await tripCard(t, config, states, [{...gpsRow, zbiorkom:{estimated:gpsRow.scheduled}}]);
    assert.ok(hasMarker(card.frame, "on-time"));
    assert.equal(card.frame.querySelectorAll("a").length, 0);
    tapFirst(card);
    assert.match(card.dialog.text(), /On time/);
  }
});

test("schedule pins show the last observation, recover and expire on every surface", async t => {
  t.mock.method(Date, "now", () => now);
  for (const config of surfaces) {
    const data = withPosition(at(-2));
    data[markerId].attributes["Trip match"] = "schedule";
    data[markerId].attributes["Position lifetime, seconds"] = 150;
    const card = await tripCard(t, config, data, [gpsRow]);
    const icon = () => card.frame.all().find(n => n.className === "gps");
    assert.equal(icon()?.icon, "mdi:map-marker-clock");
    assert.match(icon().title, /08:13/);
    tapFirst(card);
    assert.match(card.dialog.text(), /2 min.*ago/);
    card.hass = {...card._hass, states:withPosition(at(0))};
    assert.equal(icon().icon, "mdi:map-marker");
    const expired = withPosition(at(-2.5));
    expired[markerId].attributes["Trip match"] = "schedule";
    expired[markerId].attributes["Position lifetime, seconds"] = 150;
    card.hass = {...card._hass, states:expired};
    assert.equal(icon(), undefined);
  }
});

test("failed refresh and missing forecasts preserve warnings until their original deadline", async t => {
  let stamp = now;
  t.mock.method(Date,"now",()=>stamp);
  for (const config of surfaces) {
    for (const failure of ["offline","missing"]) {
      for (const cancelled of [true,false]) {
        stamp = now;
        const row = {trip:"run",headsign:"Test A",scheduled:at(10)};
        const card = await tripCard(t,config,{demo:sensor("176",at(10))},[
          {...row,zbiorkom:cancelled ? {cancelled:true} : {estimated:at(20)}},
        ]);
        card._hass.callWS = async () => {
          if (failure === "offline") throw new Error("offline");
          return {age:0,rows:[row]};
        };
        stamp += 61000;
        await card.refresh();
        assert.doesNotMatch(card.content.text(),/\b9 min/);
        if (!cancelled) assert.match(card.content.text(),/08:35/);
        if (cancelled && config.tile) assert.doesNotMatch(card.content.text(),/08:25/);
        if (cancelled && !config.tile) assert.match(card.content.text(),/Cancelled/);
        assert.equal(card.failed, true);
        stamp = now + 120001;
        card.render();
        assert.doesNotMatch(card.content.text(),/08:35|Cancelled/);
        card._hass.callWS = async () => ({age:0,rows:[{...row,estimated:at(12)}]});
        await card.refresh();
        assert.match(card.content.text(),/08:27/);
      }
    }
  }
});

test("a fresh correction immediately replaces a retained cancellation", async t => {
  let stamp = now;
  t.mock.method(Date,"now",()=>stamp);
  const row = {trip:"run",headsign:"Test A",scheduled:at(10)};
  const card = await tripCard(t,{tile:true},{demo:sensor("176",at(10))},[{...row,cancelled:true}]);
  stamp += 61000;
  card._hass.callWS = async () => ({age:0,rows:[row]});
  await card.refresh();
  assert.doesNotMatch(card.content.text(),/08:25/);
  card._hass.callWS = async () => ({age:0,rows:[{...row,estimated:at(10)}]});
  await card.refresh();
  assert.ok(hasMarker(card.frame,"on-time"));
});

test("the list shares the exact punctuality dot and a stale plan warns on tiles", async t => {
  t.mock.method(Date,"now",()=>now);
  const card = await tripCard(t,{},states,[{...gpsRow,zbiorkom:{estimated:gpsRow.scheduled}}]);
  assert.ok(hasMarker(card.frame,"on-time"));
  tapFirst(card);
  assert.match(card.dialog.text(),/On time/);
  const demo = sensor("176",at(10));
  demo.attributes["Timetable, Stale"] = true;
  const tile = await tripCard(t,{tile:true},{demo});
  assert.ok(tile.frame.all().some(n=>n.icon==="mdi:alert-circle-outline"));
  assert.match(tile.frame.text(),/08:25/);
});

test("a future supplementary forecast is distinguishable from a running trip", async t => {
  let stamp = now;
  t.mock.method(Date,"now",()=>stamp);
  const row = {trip:"20260103_08:20_pl-Warszawa_run",headsign:"Test A",scheduled:at(10),zbiorkom:{estimated:at(10)}};
  for (const config of surfaces) {
    stamp = now;
    const card = await tripCard(t, config, states, [row]);
    const dot = () => card.frame.all().find(n => n.className === "on-time");
    assert.ok(!dot().style.background && !dot().style.border);
    assert.equal(dot().title, "Expected · On time");
    assert.doesNotMatch(card.frame.text(), /zbiorkom/i);
    tapFirst(card);
    assert.match(card.dialog.text(), /Expected · On time/);
    assert.match(card.dialog.text(), /Data: zbiorkom.live/);
    stamp += 301000;
    await card.refresh();
    assert.equal(dot().title, "On time");
  }
});

test("a reused list switches to Transitous even when the forecast time stays unchanged", async t => {
  t.mock.method(Date,"now",()=>now);
  const row = {trip:"20260103_08:20_pl-Warszawa_run",headsign:"Test A",scheduled:at(10)};
  const card = await tripCard(t,{},states,[{...row,zbiorkom:{estimated:row.scheduled}}]);
  const title = () => card.frame.all().find(n=>n.className==="on-time").title;
  assert.equal(title(),"Expected · On time");
  card._hass.callWS = async () => ({age:0,rows:[{...row,estimated:row.scheduled}]});
  await card.refresh();
  assert.equal(title(),"On time");
});
