// The only substitutes are the clock, sensor data and the backend connection.
const errors = [];
window.addEventListener("error", event => errors.push(event.message || "Resource error"), true);
window.addEventListener("unhandledrejection", event => errors.push(String(event.reason)));

function check(value, message) {
  if (!value) throw new Error(message);
}

async function settle(host) {
  await host.updateComplete;
  for (let frame = 0; frame < 3; frame++) await new Promise(resolve => requestAnimationFrame(resolve));
  check(!errors.length, errors.join("\n"));
  const card = host.querySelector("ztm-warsaw-card");
  check(card?.shadowRoot, "Lovelace did not mount the ZTM card");
  return card.shadowRoot;
}

function visible(node) {
  return node?.checkVisibility({ visibilityProperty:true, opacityProperty:true }) &&
    node.offsetWidth > 0 && node.offsetHeight > 0;
}

// ha-dialog can finish its Lit update before the native dialog is on screen.
async function waitForDialog(dialog, selector) {
  for (let frame = 0; frame < 120; frame++) {
    await new Promise(resolve => requestAnimationFrame(resolve));
    if (visible(dialog.querySelector(selector))) return;
  }
  throw new Error("Dialog field invisible: " + selector + " in " + dialog.textContent);
}

async function closeDialog(dialog) {
  const closed = new Promise(resolve => dialog.addEventListener("closed", resolve, {once:true}));
  dialog.open = false;
  await closed;
}

async function checkRecovery(hass, config, width, size) {
  document.body.style.width = width + "px";
  const host = document.createElement("hui-card");
  const id = "sensor.a";
  const states = {[id]:{...hass.states[id],state:"unavailable"}};
  host.layout = "sections";
  host.hass = {...hass, config:{state:"STARTING"}, states};
  host.config = {...config, entities:[id], tile:!!size, tile_size:size};
  document.body.append(host);
  const root = await settle(host);
  const shell = root.querySelector("ha-card");
  const height = shell.offsetHeight;
  const box = root.querySelector(size ? ".tile-button" : ".departures");
  const fits = () => shell.offsetHeight === height && box.scrollWidth <= box.clientWidth + 1 &&
    box.scrollHeight <= box.clientHeight + 1;
  check(visible(root.querySelector(".ghost-route")) && fits(), "Loading layout collapsed " + width);
  host.hass = {...hass, config:{state:"RUNNING"}, states};
  await settle(host);
  check(visible(root.querySelector(".state-icon")) && fits(), "Outage layout clipped " + width);
  check(!root.querySelector(".warning,.skeleton,.gps") && box.textContent.includes(size ? "No data" : "Departure data unavailable"),
    "Outage must have one message and no live indicators");
  host.hass = hass;
  await settle(host);
  check(visible(root.querySelector(size ? ".tile-time" : ".ztm-time")) && fits(), "Recovery failed " + width);
  check(!root.querySelector(".state-icon,.skeleton"), "Placeholder survived recovery");
  host.remove();
}

async function smoke() {
  await import("/panel.js");
  await globalThis.loadPanel();
  await import("/card.js");
  check(customElements.get("hui-card"), "Missing native hui-card");
  const base = Date.parse("2026-12-30T22:40Z");
  Date.now = () => base;
  const time = minutes => new Date(base + minutes * 60000).toISOString();
  const states = {};
  const data = {};
  for (const [id, line, minutes] of [["sensor.a","101",3], ["sensor.b","N01",29]]) {
    states[id] = {state:time(minutes),attributes:{
      "Line, Number":line, "Upcoming, Headsign":"Centrum", "Upcoming, Departure Day":"today",
      "Upcoming, Route ID":"test", "Stop, ID":"TEST", "Stop, Number":"01",
    }};
    data[id] = {age:0,rows:[{scheduled:time(minutes),estimated:time(minutes + 2),headsign:"Centrum"}]};
  }
  const hass = {
    language:"en", locale:{language:"en"}, localize:key=>key, config:{}, entities:{},
    user:{id:"test"}, connection:{}, states, callWS:async message=>data[message.entity_id],
  };
  const host = document.createElement("hui-card");
  host.hass = hass;
  const config = {type:"custom:ztm-warsaw-card",entities:Object.keys(states),limit:4};
  const pin = "geo_location.test";
  states[pin] = {state:"1", attributes:{"Trip ID":"example", "Position time":time(0), Line:"101", "Vehicle number":"TEST"}};
  data["sensor.a"].rows[0].gps = {entity:pin, trip:"example"};
  host.config = config;
  document.body.append(host);
  for (const width of [320, 520]) {
    document.body.style.width = width + "px";
    host.layout = "sections";
    host.preview = false;
    host.config = {...config};
    let root = await settle(host);
    const shell = root.querySelector("ha-card");
    const rows = [...root.querySelectorAll("button.ztm-entry")];
    check(visible(shell) && shell.offsetHeight >= 4 * 48, "Collapsed card");
    check(rows.length === 2, "Expected two departures");
    for (const row of rows) {
      check(visible(row) && row.offsetHeight >= 44 && row.scrollWidth <= row.clientWidth + 1, "Invisible or clipped row");
      check(visible(row.querySelector(".ztm-direction")) && visible(row.querySelector(".clock")), "Missing direction or clock");
    }
    check(visible(rows[0].querySelector(".ztm-line .gps")) && !rows[1].querySelector(".gps"), "GPS leaked to an estimate");
    check(rows[1].textContent.includes("Tomorrow"), "Missing next-day label");
    check(visible(rows[0].querySelector(".last-today")), "Missing final departure in continuous mode");
    const height = shell.offsetHeight;
    host.layout = "masonry";
    host.config = {...config, show_tomorrow:false};
    root = await settle(host);
    check(root.querySelectorAll("button.ztm-entry").length === 1, "Tomorrow leaked into today");
    check(root.querySelector("ha-card").offsetHeight === height, "Board moved as departures disappeared");
    check(visible(root.querySelector(".day-end")) && root.textContent.includes("Last departure today"), "Missing final trip notice");
    check(root.querySelector(".next-trip").textContent === "N01CentrumTomorrow · 00:11", "Missing next trip details");
    host.preview = true;
    host.config = {...config, entities:["sensor.b"], show_tomorrow:false};
    root = await settle(host);
    check(visible(root.querySelector(".day-end ha-icon")), "Missing end-of-day icon");
    check(visible(root.querySelector(".next-trip .destination")) &&
      root.querySelector(".next-trip").textContent === "N01CentrumTomorrow · 00:11", "Missing first departure tomorrow");
    check(root.querySelector("ha-card").offsetHeight === height, "Empty state resized the card");
  }

  for (const width of [174, 244, 320]) {
    document.body.style.width = width + "px";
    host.config = {...config, tile:true, grid_options:{columns:6, rows:2}};
    const root = await settle(host);
    const large = root.querySelector(".tile-button.large");
    const shell = root.querySelector("ha-card");
    check(!large.querySelector(".tile-meta .gps, .tile-heading .gps") && visible(large.querySelector(".ztm-line .gps")), "GPS displaced tile content");
    check(visible(large) && shell.offsetHeight >= 118 && shell.offsetHeight <= 120, "Wrong two-row tile height");
    check(large.scrollWidth <= large.clientWidth + 1 && large.scrollHeight <= large.clientHeight + 1, "Oversized tile");
    for (const selector of [".tile-time",".tile-secondary",".late",".gps"]) {
      const field = large.querySelector(selector);
      check(visible(field) && field.getBoundingClientRect().right <= large.getBoundingClientRect().right + 1, "Missing or clipped " + selector);
    }
    host.config = {...config, tile:true, tile_time:"clock", show_gps:false, tile_status:false};
    const small = (await settle(host)).querySelector(".tile-button");
    check(small.querySelector(".tile-time").textContent === "23:45", "Clock priority ignored");
    check(!small.querySelector(".gps, .late"), "Disabled indicators visible");
  }

  for (const [width, headsign] of [
    [174, "Osiedle Przyjaźni Zachód"], [220, "Warszawa Lotnisko Chopina"],
    [244, "BardzoDługaNazwaBezWidocznychOdstępówNaKońcuTrasy"], [320, "Port"],
  ]) {
    document.body.style.width = width + "px";
    const id = "sensor.test_" + width;
    const attributes = {...states["sensor.a"].attributes, "Stop, Name":"Dworzec Testowy Południowy",
      "Stop, Number":"07", "Upcoming, Headsign":headsign};
    const row = {...data["sensor.a"].rows[0],headsign};
    host.hass = {...hass,states:{...states,[id]:{state:time(3),attributes}},
      callWS:async () => ({age:0,rows:[row]})};
    host.config = {...config,entities:[id],tile:true,grid_options:{columns:6,rows:2}};
    const tile = (await settle(host)).querySelector(".tile-button.large");
    const direction = tile.querySelector(".ztm-direction");
    const pole = tile.querySelector(".origin-code");
    const clock = tile.querySelector(".tile-secondary");
    check(visible(pole) && pole.textContent === "07", "Long stop hid pole");
    check(visible(direction) && direction.title === headsign && direction.offsetHeight <= 38, "Lost destination or third line");
    check(tile.scrollWidth <= tile.clientWidth + 1 && tile.scrollHeight <= tile.clientHeight + 1, "Long name resized tile");
    const bounds = direction.getBoundingClientRect();
    check(tile.querySelector(".gps").getBoundingClientRect().bottom <= bounds.top + 1, "Pin covers destination");
    check(visible(clock) && clock.scrollWidth <= clock.clientWidth + 1 &&
      bounds.bottom <= tile.querySelector(".tile-time").getBoundingClientRect().top + 1, "Destination covers time");
  }
  host.hass = hass;
  document.body.style.width = "196px";
  host.preview = false;
  host.config = {...config, tile:true};
  const tile = await settle(host);
  const target = tile.querySelector(".tile-button");
  check(visible(target) && target.offsetHeight >= 44 && target.offsetHeight <= 56, "Tile does not fit one grid row");
  check(tile.querySelector("ha-card").offsetHeight <= 56, "Tile shell exceeds the grid row");
  const countdown = target.querySelector(".tile-time");
  check(target.scrollWidth <= target.clientWidth + 1 && visible(countdown), "Clipped tile");
  check(countdown.scrollWidth <= countdown.clientWidth + 1, "Clipped countdown");
  check(visible(target.querySelector(".ztm-line .gps")), "Missing tile GPS");
  host.hass = {...hass, states:{...states, [pin]:undefined}};
  await settle(host);
  check(!target.querySelector(".gps"), "Stale tile GPS");
  target.click();
  const dialog = tile.querySelector("ha-dialog");
  check(customElements.get("ha-dialog") && dialog?.open, "HA trip dialog did not open");
  await dialog.updateComplete;
  check(dialog.headerTitle === "101 → Centrum" && dialog.textContent.includes("23:45"), "Wrong trip");
  await waitForDialog(dialog, ".no-pin ha-icon");
  check(dialog.textContent.includes("No confirmed GPS"), "Missing location notice");
  await closeDialog(dialog);
  document.body.style.width = "420px";
  const station = {...states["sensor.a"].attributes, "Stop, Name":"Test", "Stop, Number":"00", "Line, Number":"WKD"};
  const departures = [3, 10, 31].map(n => ({wheelchair:n === 3, scheduled:time(n), estimated:time(n), headsign:"Centrum"}));
  host.hass = {...hass, states:{"sensor.rail":{state:time(3), attributes:station}},
    callWS:async () => ({age:0, rows:departures})};
  host.config = {...config, entities:["sensor.rail"], tile:true, tile_size:"large", detail_count:2};
  const rail = await settle(host);
  rail.querySelector(".tile-button").click();
  const details = rail.querySelector("ha-dialog");
  await waitForDialog(details, ".punctual");
  await settle(host);
  check(visible(details.querySelector(".punctual")) && !rail.querySelector(".origin-code"), "Wrong railway status");
  check(visible(rail.querySelector(".row-access")), "Missing tile accessibility");
  const access = details.querySelector(".stop .wheelchair");
  check(visible(access) && access.ariaLabel.includes("wheelchair"), "Missing trip accessibility");
  const clock = details.querySelector(".main-clock").getBoundingClientRect();
  const status = details.querySelector(".punctual").getBoundingClientRect();
  const remaining = details.querySelector(".remaining").getBoundingClientRect();
  check(clock.right <= status.left && status.right <= remaining.left &&
    status.top < clock.bottom && remaining.top < clock.bottom, "On-time summary must stay on one row");
  const later = [...details.querySelectorAll(".next-item")];
  check(later.length === 2 && later.every(visible) && later[1].textContent.includes("00:11"), "Missing later trains");
  await closeDialog(details);
  host.hass = hass;

  await checkRecovery(hass, config, 320);
  for (const width of [174, 244]) {
    await checkRecovery(hass, config, width, "small");
    await checkRecovery(hass, config, width, "large");
  }
  document.body.style.width = "520px";

  // Multi-select pickers obtain translations from the surrounding HA application.
  document.addEventListener("context-request", event => {
    if (event.context === "hassInternationalization") event.callback(hass);
  });
  const editor = await customElements.get("ztm-warsaw-card").getConfigElement();
  editor.hass = hass;
  editor.setConfig(config);
  document.body.append(editor);
  const display = editor.shadowRoot.querySelector("ha-form.display");
  check(display && !display.hidden && display.schema[0].selector.select.options.length === 3, "Missing native display selector");
  const destinations = editor.shadowRoot.querySelector("ha-form.detail_direction");
  check(destinations && !destinations.hidden, "Missing destination switch for an unfiltered board");
  const control = editor.shadowRoot.querySelector("ha-form.show_tomorrow");
  check(control, "Missing day setting");
  control.closest("details").open = true;
  await customElements.whenDefined("ha-switch");
  await control.updateComplete;
  const findSwitch = parent => {
    for (const child of parent.querySelectorAll("*")) {
      if (child.localName === "ha-switch") return child;
      const found = child.shadowRoot && findSwitch(child.shadowRoot);
      if (found) return found;
    }
  };
  let toggle;
  for (let i=0; i<120 && !toggle; i++) {
    await new Promise(resolve => requestAnimationFrame(resolve));
    if (control.shadowRoot) toggle = findSwitch(control.shadowRoot);
  }
  await new Promise(resolve => requestAnimationFrame(resolve));
  check(visible(toggle) && toggle.checked, "Hidden or unchecked native switch");
  let updated;
  editor.addEventListener("config-changed", event => { updated = event.detail.config; });
  toggle.shadowRoot.querySelector("input").click();
  await new Promise(resolve => requestAnimationFrame(resolve));
  check(updated?.show_tomorrow === false && updated.entities.length === 2, "HA editor did not save the mode");
  check(!errors.length, errors.join("\n"));
}

try {
  await smoke();
  await fetch("/result", {method:"POST",body:"pass"});
} catch (error) {
  await fetch("/result", {method:"POST",body:String(error.stack || error)});
}
