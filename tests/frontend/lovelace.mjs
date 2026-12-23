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

const files = new Map([
  ["/panel.js", loader],
  ["/card.js", readFileSync("custom_components/ztm_warsaw/frontend/ztm-warsaw-card.js")],
  ["/smoke.js", readFileSync("tests/frontend/smoke.js")],
]);
const profile = mkdtempSync(join(tmpdir(), "lovelace-"));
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
    res.end('<!doctype html><meta charset="utf-8"><link rel="icon" href="data:,"><script type="module" src="/smoke.js"></script>');
    return;
  }
  if (files.has(path)) {
    res.setHeader("Content-Type", "application/javascript");
    res.end(files.get(path));
    return;
  }
  try {
    if (/^\/[a-z0-9_-]+\.[a-f0-9]+\.js$/.test(path)) {
      res.setHeader("Content-Type", "application/javascript");
      res.end(readFileSync(join(latest, path)));
      return;
    }
    if (/^\/static\/(mdi\/[a-f0-9]+|locale-data\/intl-[a-z]+\/en)\.json$/.test(path)) {
      res.setHeader("Content-Type", "application/json");
      res.end(readFileSync(join(root, path)));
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
const chrome = spawn(process.env.CHROME_BIN || "google-chrome", [
  "--headless", "--no-first-run", "--disable-background-networking", "--disable-dev-shm-usage",
  "--user-data-dir=" + profile, "http://127.0.0.1:" + server.address().port + "/",
], { stdio: "inherit" });
chrome.once("error", reject);
chrome.once("exit", code => reject(new Error("Chrome exited early: " + code)));
const timeout = setTimeout(() => reject(new Error("Lovelace did not finish in 45 s")), 45000);
try {
  await done;
  console.log("Native Lovelace rendered the board and editor in Chrome.");
} finally {
  clearTimeout(timeout);
  server.close();
  server.closeAllConnections();
  const closed = once(chrome, "close");
  if (chrome.kill()) await closed;
  // A Chrome helper can finish writing after the parent exits. Retry the whole
  // profile asynchronously and still fail the job if cleanup never succeeds.
  await rm(profile, { recursive:true, force:true, maxRetries:7, retryDelay:200 });
}
