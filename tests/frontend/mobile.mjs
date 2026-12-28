// Repeatable emulation. This does not claim coverage of physical phones or tablets.
import assert from "node:assert/strict";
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
    assert.ok(delta < 4 * 1024 * 1024, "More than 4 MiB retained in ten warmed cycles");
  } finally {
    await session.detach();
  }
}

async function capture(page, size, dark) {
  const name = size + (dark ? "-dark" : "-light");
  await page.evaluate(() => document.fonts.ready.then(() => true));
  const png = await page.locator("ztm-warsaw-card ha-card").first().screenshot({
    animations:"disabled", scale:"css",
  });
  const encoded = png.toString("base64");
  for (const chunk of encoded.match(/.{1,3000}/g)) console.log("REFERENCE", name, chunk);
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
          if (!dark && !largeText) await keyboard(page, size);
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
}
