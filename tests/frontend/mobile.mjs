// Repeatable emulation. This does not claim coverage of physical phones or tablets.
import assert from "node:assert/strict";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { chromium, firefox, webkit } from "playwright-core";

async function measure(page, width) {
  const session = await page.context().newCDPSession(page);
  try {
    const samples = [];
    for (let round = 0; round < 3; round++) {
      const result = await page.evaluate(() => window.lab.lifecycle());
      await session.send("HeapProfiler.collectGarbage");
      const {usedSize} = await session.send("Runtime.getHeapUsage");
      const {nodes, jsEventListeners} = await session.send("Memory.getDOMCounters");
      assert.ok(usedSize > 0 && nodes > 0);
      samples.push({cycles:(round + 1) * result.cycles, usedSize, nodes, jsEventListeners});
    }
    console.table(samples);
    const delta = samples.at(-1).usedSize - samples[0].usedSize;
    console.log("Retained JS heap delta (bytes), viewport", width, delta);
    const last = samples.at(-1);
    await writeFile(width === 360 ? "browser-results/phone.json" : "browser-results/tablet.json",
      JSON.stringify({width, samples, retainedBytes:delta}, null, 2));
    assert.ok(delta < 4 * 1024 * 1024, "Retained at least 4 MiB in ten warmed cycles");
    assert.ok(last.nodes <= samples[0].nodes + 10, "DOM nodes grew after unmount");
    assert.ok(last.jsEventListeners <= samples[0].jsEventListeners + 2, "Listeners grew after unmount");
  } finally {
    await session.detach();
  }
}

// Compare decoded pixels, independent of PNG compression or metadata.
async function difference([actual, expected]) {
  async function decode(data) {
    const img = new Image();
    img.src = "data:image/png;base64," + data;
    await img.decode();
    const canvas = document.createElement("canvas");
    canvas.width = img.naturalWidth;
    canvas.height = img.naturalHeight;
    const context = canvas.getContext("2d");
    context.drawImage(img, 0, 0);
    return context.getImageData(0, 0, canvas.width, canvas.height);
  }
  const a = await decode(actual);
  const b = await decode(expected);
  if (a.width !== b.width || a.height !== b.height) return 1;
  let changed = 0;
  for (let i = 0; i < a.data.length; i += 4) {
    for (let channel = i; channel < i + 4; channel++) {
      if (Math.abs(a.data[channel] - b.data[channel]) > 24) {
        changed++;
        break;
      }
    }
  }
  return changed / (a.width * a.height);
}

const references = {
  board:["board-light.png", "board-dark.png"],
  small:["small-light.png", "small-dark.png"],
  large:["large-light.png", "large-dark.png"],
};

const changedScreens = [];

async function capture(page, size, dark) {
  const name = references[size][Number(dark)];
  await page.evaluate(() => document.fonts.ready.then(() => true));
  const png = await page.locator("ztm-warsaw-card ha-card").first().screenshot({
    animations:"disabled", scale:"css",
  });
  await writeFile("browser-results/" + name, png);
  const read = file => readFile(new URL("./references/" + file, import.meta.url), "base64");
  const actual = png.toString("base64");
  const fraction = await page.evaluate(difference, [actual, await read(name)]);
  console.log("Visual difference", name, fraction);
  if (fraction > 0.001) {
    changedScreens.push(name);
    for (const chunk of actual.match(/.{1,3000}/g)) console.log("REFERENCE", name, chunk);
  }
  if (!dark) {
    const opposite = await read(references[size][1]);
    assert.ok(await page.evaluate(difference, [actual, opposite]) > 0.5, "Theme regression went undetected");
  }
}

async function keyboard(page, size) {
  const button = page.locator(size === "board" ? "button.ztm-entry" : "button.tile-button").first();
  await button.focus();
  await page.keyboard.press(size === "small" ? "Space" : "Enter");
  await page.locator("ha-dialog [data-marker]").waitFor({state:"attached"});
  await page.evaluate(() => window.lab.expire());
  await page.keyboard.press("Escape");
  await page.waitForFunction(() => !document.querySelector("ztm-warsaw-card").dialog.open);
}

async function screen(browser, origin, viewport) {
  const page = await browser.newPage({viewport, isMobile:browser.browserType() !== firefox, hasTouch:true, deviceScaleFactor:2,
    serviceWorkers:"block", timezoneId:"Europe/Warsaw", locale:"en-US"});
  page.setDefaultTimeout(10000);
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  await page.route("**/*", route => {
    if (new URL(route.request().url()).origin === origin) return route.continue();
    errors.push("Unexpected external request");
    return route.abort();
  });
  const phone = viewport.width === 360;
  try {
    await page.goto(origin);
    await page.waitForFunction(() => !!window.lab);
    const sizes = {board:phone ? 320 : 520, small:phone ? 174 : 244, large:phone ? 174 : 244};
    for (const [size, width] of Object.entries(sizes)) {
      for (const dark of [false, true]) {
        await page.emulateMedia({colorScheme:dark ? "dark" : "light"});
        for (const largeText of [false, true]) {
          const scenario = {size, width, dark, largeText};
          console.log(browser.browserType().name(), viewport.width, scenario);
          const height = await page.evaluate(options => window.lab.exercise(options), scenario);
          assert.ok(height > 0);
          if (phone && browser.browserType() === chromium && !largeText) await capture(page, size, dark);
          await keyboard(page, size);
          await page.evaluate(() => window.lab.remove());
          assert.deepEqual(errors, []);
        }
      }
    }
    if (browser.browserType() === chromium) await measure(page, viewport.width);
    else console.log("Lifecycle", viewport.width, await page.evaluate(() => window.lab.lifecycle()));
    assert.deepEqual(errors, []);
  } catch (error) {
    console.error("Browser errors", errors);
    throw error;
  } finally {
    await page.close();
  }
}

export async function runMobile(origin) {
  await mkdir("browser-results", {recursive:true});
  for (const engine of [chromium, webkit, firefox]) {
    const browser = await engine.launch();
    try {
      console.log("Simulated screens", engine.name(), browser.version());
      await screen(browser, origin, {width:360, height:800});
      await screen(browser, origin, {width:768, height:1024});
    } finally {
      await browser.close();
    }
  }
  assert.deepEqual(changedScreens, [], "Review the changed screenshots in browser-results");
}
