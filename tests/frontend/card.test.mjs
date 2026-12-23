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
    friendly_name: "Przystanek", "Line, Number": line, "Upcoming, Headsign": "Centrum",
    "Upcoming, Departure Day": "today", "Next 1, Departure Day": day,
    "Next 1, Departure Time": time, "Next 1, Headsign": "Dworzec",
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
    a: sensor("N64", "2026-12-23T23:59:00+01:00", "00:03", "tomorrow"),
    b: sensor("176", "2026-12-23T23:57:00+01:00", "00:15", "tomorrow"),
  };
  const page = board(states, ["a", "a", "b"], 3, Date.parse("2026-12-23T22:56Z"));
  assert.deepEqual(page.rows.map(r => [r.line, r.headsign]), [
    ["176", "Centrum"], ["N64", "Centrum"], ["N64", "Dworzec"],
  ]);
  assert.equal(page.rows[2].at, Date.parse("2026-12-23T23:03Z"));
});

test("do not move stale departures to tomorrow or show old unavailable attributes", () => {
  const states = { a: sensor("176", "2026-12-23T12:00Z", "13:10"), b: sensor("126", "unavailable", "15:00") };
  const now = Date.parse("2026-12-23T12:20Z");
  assert.deepEqual(board(states, ["a", "b"], 4, now), { rows: [], unavailable: true });
  assert.equal(board({a: {state: "unknown"}}, ["a"], 4, now).unavailable, false);
});

test("Warsaw spring gap and autumn fold match the legacy sensor", () => {
  const spring = sensor("N64", "2026-03-29T00:55Z", "02:20");
  const autumn = sensor("N64", "2026-10-24T23:55Z", "02:20");
  assert.equal(board({spring}, ["spring"], 4, 0).rows.length, 1);
  assert.equal(board({autumn}, ["autumn"], 4, 0).rows[1].at, Date.parse("2026-10-25T00:20Z"));
});
