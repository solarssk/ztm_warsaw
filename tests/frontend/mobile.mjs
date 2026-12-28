// Repeatable emulation. This does not claim coverage of physical phones or tablets.
import assert from "node:assert/strict";
import { chromium, webkit } from "playwright-core";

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
  const page = await browser.newPage({viewport, isMobile:true, hasTouch:true, deviceScaleFactor:2,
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
          if (!dark && !largeText) await keyboard(page, size);
          await page.evaluate(() => window.lab.remove());
          assert.deepEqual(errors, []);
        }
      }
    }
    console.log("Lifecycle", viewport.width, await page.evaluate(() => window.lab.lifecycle()));
    assert.deepEqual(errors, []);
  } catch (error) {
    console.error("Browser errors", errors);
    throw error;
  } finally {
    await page.close();
  }
}

export async function runMobile(origin) {
  for (const engine of [chromium, webkit]) {
    const browser = await engine.launch(engine === chromium ? {channel:"chrome"} : {});
    try {
      console.log("Simulated screens", engine.name(), browser.version());
      await screen(browser, origin, {width:360, height:800});
      await screen(browser, origin, {width:768, height:1024});
    } finally {
      await browser.close();
    }
  }
}
