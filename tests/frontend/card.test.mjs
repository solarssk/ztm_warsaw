// Run with node --test tests/frontend/card.test.mjs. No browser or HA connection needed.
import assert from "node:assert/strict";
import test from "node:test";

globalThis.HTMLElement = class { attachShadow() {} };
globalThis.window = {};
const tags = new Map();
globalThis.customElements = { get: key => tags.get(key), define: (key, cls) => tags.set(key, cls) };
const { board } = await import("../../custom_components/ztm_warsaw/frontend/ztm-warsaw-card.js");

function sensor(line, state, time, day = "today") {
  return { state, attributes: {
    friendly_name: "Przystanek", "Line, Number": line, "Upcoming, Headsign": "Test A",
    "Upcoming, Departure Day": "today", "Next 1, Departure Day": day,
    "Next 1, Departure Time": time, "Next 1, Headsign": "Test B",
  }};
}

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
  assert.equal(board({a: {state: "unknown"}}, ["a"], 4, now).unavailable, false);
});

test("Warsaw spring gap and autumn fold match the legacy sensor", () => {
  const spring = sensor("N00", "2026-03-29T00:55Z", "02:20");
  const autumn = sensor("N00", "2026-10-24T23:55Z", "02:20");
  assert.equal(board({spring}, ["spring"], 4, 0).rows.length, 1);
  assert.equal(board({autumn}, ["autumn"], 4, 0).rows[1].at, Date.parse("2026-10-25T00:20Z"));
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
});
