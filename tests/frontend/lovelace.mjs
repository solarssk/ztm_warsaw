// Run from the repository root with the pinned hass_frontend directory as argv[2].
// Only this loopback origin is available to the isolated browser test.
import { spawn } from "node:child_process";
import { once } from "node:events";
import { mkdtempSync, readFileSync, readdirSync } from "node:fs";
import { rm } from "node:fs/promises";
import { createServer } from "node:http";
import { tmpdir } from "node:os";
import { join } from "node:path";

const root = process.argv[2];
const latest = join(root, "frontend_latest");
const app = readdirSync(latest).find(name => /^app\.[a-f0-9]+\.js$/.test(name));
const bundle = readFileSync(join(latest, app), "utf8");

// The pinned HA bundle normally boots authentication and opens a backend connection.
// Expose its module loader instead. Use HA's own Lovelace chunk list and entry point.
// Fail closed on build changes. No component, including hui-card, is stubbed.
const boot = "var n=r(89018);n=await n;";
const panel = bundle.split("lovelace:{load:()=>Promise.all([")[1]?.split(",waitForReady:")[0];
const entry = panel?.match(/\]\)\.then\(a\.bind\(a,(\d+)\)\)/);
if (!bundle.includes(boot) || !entry) throw new Error("Review Lovelace bootstrap for this HA frontend");
const chunks = Array.from(panel.slice(0, entry.index).matchAll(/a\.e\((\d+)\)/g), match => Number(match[1]));
if (!chunks.length) throw new Error("No native Lovelace chunks");
const loader = bundle.replace(boot, "globalThis.loadPanel = async () => { await Promise.all(" +
  JSON.stringify(chunks) + ".map(id => r.e(id))); await r(" + entry[1] + "); };");

const mobile = process.argv[3] === "--mobile";
const files = new Map([
  ["/panel.js", loader],
  ["/card.js", readFileSync("custom_components/ztm_warsaw/frontend/ztm-warsaw-card.js")],
  ["/smoke.js", mobile ? readFileSync("tests/frontend/mobile.js") : readFileSync("tests/frontend/smoke.js")],
]);
// Only names enumerated from the pinned frontend can reach the filesystem.
// Keep the bytes lazy since Lovelace needs only a fraction of the chunks.
const assets = new Map();
function indexAssets(directory, prefix, pattern, type) {
  for (const file of readdirSync(directory, { withFileTypes: true })) {
    if (!file.isFile() || !pattern.test(file.name)) continue;
    const filename = join(directory, file.name);
    assets.set(prefix + file.name, { type, read: () => readFileSync(filename) });
  }
}
indexAssets(latest, "/", /^[a-z0-9_-]+\.[a-f0-9]+\.js$/, "application/javascript");
indexAssets(join(root, "static", "mdi"), "/static/mdi/", /^[a-f0-9]+\.json$/, "application/json");
const locales = join(root, "static", "locale-data");
for (const dir of readdirSync(locales, { withFileTypes: true })) {
  if (dir.isDirectory() && /^intl-[a-z]+$/.test(dir.name)) {
    indexAssets(join(locales, dir.name), "/static/locale-data/" + dir.name + "/", /^en\.json$/, "application/json");
  }
}

let resolve, reject;
const done = new Promise((ok, fail) => { resolve = ok; reject = fail; });
const server = createServer((req, res) => {
  const path = req.url;
  if (req.method === "POST" && path === "/result") {
    let report = "";
    req.setEncoding("utf8");
    req.on("data", chunk => { report += chunk.slice(0, 2048); });
    req.on("end", () => {
      res.end();
      if (report === "pass") resolve();
      else reject(new Error(report));
    });
    return;
  }
  if (path === "/") {
    res.setHeader("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:");
    res.setHeader("Content-Type", "text/html");
    res.end('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><link rel="icon" href="data:,"><script type="module" src="/smoke.js"></script>');
    return;
  }
  if (files.has(path)) {
    res.setHeader("Content-Type", "application/javascript");
    res.end(files.get(path));
    return;
  }
  const asset = assets.get(path);
  try {
    if (asset) {
      res.setHeader("Content-Type", asset.type);
      res.end(asset.read());
      return;
    }
  } catch {
    // Missing assets must fail the smoke test as well.
  }
  res.writeHead(404).end();
  reject(new Error("Missing HA asset: " + path));
});

server.listen(0, "127.0.0.1");
await once(server, "listening");
const origin = "http://127.0.0.1:" + server.address().port;

async function chromeSmoke() {
  const profile = mkdtempSync(join(tmpdir(), "lovelace-"));
  const chrome = spawn(process.env.CHROME_BIN || "google-chrome", [
    "--headless", "--no-first-run", "--disable-background-networking", "--disable-dev-shm-usage",
    "--user-data-dir=" + profile, origin + "/",
  ], { stdio: "inherit" });
  chrome.once("error", reject);
  chrome.once("exit", code => reject(new Error("Chrome exited early: " + code)));
  const timeout = setTimeout(() => reject(new Error("Lovelace did not finish in 45 s")), 45000);
  try {
    await done;
    console.log("Native Lovelace rendered the board and editor in Chrome.");
  } finally {
    clearTimeout(timeout);
    const closed = once(chrome, "close");
    if (chrome.kill()) await closed;
    // A Chrome helper can finish writing after the parent exits. Retry the whole
    // profile asynchronously and still fail the job if cleanup never succeeds.
    await rm(profile, { recursive:true, force:true, maxRetries:7, retryDelay:200 });
  }
}

try {
  if (mobile) {
    const { runMobile } = await import("./mobile.mjs");
    await Promise.race([runMobile(origin), done]);
  } else {
    await chromeSmoke();
  }
} finally {
  server.close();
  server.closeAllConnections();
}
