// End-to-end test of "the debugger stops, the panel shows where", without opening a VS Code window.
//
// 1. Runs every configuration in <project>/.vscode/launch.json under the real debugpy adapter, with a breakpoint on
//    every stop that `tour.py check` reports.
// 2. On each stop, hands the adapter's messages to vscode/extension.js itself (only the vscode module is faked), so the
//    extension asks for the stack and builds the message exactly as it does in the editor.
// 3. Sends those messages to learn/diagrams/player.html in a headless Chrome and reads what the panel shows.
//
// Fails when a stop is missing, a frame path does not come back as the breakpoint's file and line, the panel picks the
// wrong scenario, or the panel cannot place a stop on the diagram.
//
// usage: node tests/follow_debugger.js <project>
//   The project needs learn/tour.json, a built .vscode/launch.json and player.html, and debugpy in the project's
//   interpreter (pip install debugpy).
// environment:
//   UCBR_CHROME       Chrome or Chromium executable (default: the installed Google Chrome)
//   PLAYWRIGHT_CORE   path to the playwright-core package if require("playwright-core") does not find it
const fs = require("fs"), path = require("path"), cp = require("child_process"), Module = require("module");

const root = path.resolve(process.argv[2] || "");
if (!process.argv[2] || !fs.existsSync(path.join(root, ".vscode", "launch.json"))) {
  console.error("usage: node tests/follow_debugger.js <project>   (run tour.py build and player first)"); process.exit(2);
}
let pw;
try { pw = require(process.env.PLAYWRIGHT_CORE || "playwright-core"); }
catch (e) { console.error("playwright-core not found: npm i playwright-core, or set PLAYWRIGHT_CORE"); process.exit(2); }
const TOOL = path.join(__dirname, "..");
const isWin = process.platform === "win32";
// VS Code reports Windows folders with a lower-case drive letter; do the same so that case is covered
const rootFs = isWin ? root[0].toLowerCase() + root.slice(1) : root;

// ---------- a fake vscode module, enough for extension.js ----------
const posted = []; let factory = null;
const fakeVscode = {
  Uri: { parse: s => ({ path: new URL(s).pathname }) },
  ViewColumn: { One: 1, Beside: -2 }, Range: function () {},
  l10n: { t: (m, ...args) => m.replace(/\{(\d+)\}/g, (_, i) => args[i]) },
  workspace: {
    workspaceFolders: [{ uri: { fsPath: rootFs } }],
    getConfiguration: () => ({ get: k => ({ playerPath: "learn/diagrams/player.html", openOnStop: true })[k] }),
  },
  window: {
    showWarningMessage: m => console.error("extension warning:", m),
    createWebviewPanel: () => ({ webview: { set html(v) {}, postMessage: m => posted.push(m), onDidReceiveMessage() {} },
                                 onDidDispose() {}, reveal() {}, dispose() {} }),
  },
  commands: { registerCommand: () => ({}) },
  debug: { registerDebugAdapterTrackerFactory: (_, f) => { factory = f; return {}; } },
};
const origLoad = Module._load;
Module._load = function (req, ...rest) { return req === "vscode" ? fakeVscode : origLoad.call(this, req, ...rest); };
require(path.join(TOOL, "vscode", "extension.js")).activate({ subscriptions: [] });

// ---------- breakpoints: the file:line and hit count of every stop, from tour.py check ----------
const launch = JSON.parse(fs.readFileSync(path.join(root, ".vscode", "launch.json"), "utf8"));
const configs = launch.configurations.filter(c => c.type === "debugpy" && c.program && c.program.includes("/learn/"));
const py = configs[0].python.replace("${workspaceFolder}", root);
const check = cp.spawnSync(py, [path.join(TOOL, "scripts", "tour.py"), "check", path.join(root, "learn", "tour.json")],
                           { cwd: root, encoding: "utf8", env: { ...process.env, PYTHONIOENCODING: "utf-8" } });
if (check.status !== 0) { console.error(check.stdout + check.stderr); console.error("tour.py check failed"); process.exit(1); }
const bps = []; let sc = -1;
for (const ln of check.stdout.split(/\r?\n/)) {
  if (/^== /.test(ln)) { sc++; bps[sc] = { files: {}, hits: 0 }; continue; }
  const m = /^\s+\d+\. OK\s+(\S+):(\d+)\s+hit (\d+)x/.exec(ln);
  if (m && sc >= 0) { (bps[sc].files[m[1]] = bps[sc].files[m[1]] || []).push(+m[2]); bps[sc].hits += +m[3]; }
}

// ---------- the debug adapter protocol, over the adapter's stdin/stdout ----------
function runScenario(k) {
  return new Promise((resolve, reject) => {
    const sub = s => JSON.parse(JSON.stringify(s).split("${workspaceFolder}").join(root.replace(/\\/g, "\\\\")));
    const ad = cp.spawn(py, ["-m", "debugpy.adapter"], { cwd: root });
    const timer = setTimeout(() => { ad.kill(); reject(new Error(`${configs[k].name}: no end after 120 s`)); }, 120000);
    let buf = Buffer.alloc(0), seq = 1; const waits = {};
    const send = (command, args) => new Promise(r => {
      const s = seq++; waits[s] = r;
      const body = Buffer.from(JSON.stringify({ seq: s, type: "request", command, arguments: args }), "utf8");
      ad.stdin.write(`Content-Length: ${body.length}\r\n\r\n`); ad.stdin.write(body);
    });
    const session = { workspaceFolder: fakeVscode.workspace.workspaceFolders[0], configuration: { ...configs[k] },
                      customRequest: (c, a) => send(c, a).then(r => r.body) };
    const tracker = factory.createDebugAdapterTracker(session);
    const got = [];
    ad.stdout.on("data", async d => {
      buf = Buffer.concat([buf, d]);
      for (;;) {
        const h = buf.indexOf("\r\n\r\n"); if (h < 0) break;
        const len = +/Content-Length: (\d+)/.exec(buf.slice(0, h).toString())[1];
        if (buf.length < h + 4 + len) break;
        const m = JSON.parse(buf.slice(h + 4, h + 4 + len).toString("utf8")); buf = buf.slice(h + 4 + len);
        if (m.type === "response" && waits[m.request_seq]) { waits[m.request_seq](m); delete waits[m.request_seq]; continue; }
        tracker.onDidSendMessage(m);
        if (m.type === "event" && m.event === "initialized") {
          for (const [rel, lines] of Object.entries(bps[k].files))
            await send("setBreakpoints", { source: { path: path.join(root, rel) }, breakpoints: lines.map(line => ({ line })) });
          await send("configurationDone", {});
        }
        if (m.type === "event" && m.event === "stopped") {
          const before = posted.length;
          while (posted.length === before) await new Promise(r => setTimeout(r, 20));
          got.push(posted[posted.length - 1]);
          send("continue", { threadId: m.body.threadId });
        }
        if (m.type === "event" && m.event === "terminated") { clearTimeout(timer); ad.kill(); resolve(got); }
      }
    });
    send("initialize", { adapterID: "debugpy", pathFormat: "path", linesStartAt1: true, columnsStartAt1: true });
    send("launch", sub(configs[k]));
  });
}

(async () => {
  const runs = [];
  for (let k = 0; k < configs.length; k++) runs.push(await runScenario(k));
  const browser = await pw.chromium.launch(process.env.UCBR_CHROME ? { executablePath: process.env.UCBR_CHROME } : { channel: "chrome" });
  const player = "file:///" + path.join(root, "learn", "diagrams", "player.html").replace(/\\/g, "/").replace(/^\/+/, "");
  const failures = [];
  for (let k = 0; k < configs.length; k++) {
    const name = configs[k].name, msgs = runs[k];
    console.log(`== ${name}`);
    if (msgs.length !== bps[k].hits) failures.push(`${name}: ${msgs.length} stops, tour.py check counted ${bps[k].hits}`);
    const page = await browser.newPage({ viewport: { width: 700, height: 900 } });
    await page.goto(player);
    for (const msg of msgs) {
      await page.evaluate(m => window.postMessage(m, "*"), msg);
      await page.waitForTimeout(150);
      const shown = await page.evaluate(() => {
        const here = document.getElementById("here"), tabs = document.getElementById("tabs");
        return { cls: here.className, text: here.textContent, tab: tabs.selectedOptions.length ? tabs.selectedOptions[0].text : "" };
      });
      const top = msg.frames[0] || {}, at = `${top.rel}:${top.line}`;
      console.log(`   ${at.padEnd(34)} ${shown.text}`);
      if (!(bps[k].files[top.rel] || []).includes(top.line)) failures.push(`${name}: stopped at ${at}, not at one of the breakpoints`);
      if (!shown.cls.includes("on")) failures.push(`${name}: panel could not place the stop at ${at}`);
      if (shown.tab && !name.includes(shown.tab)) failures.push(`${name}: panel switched to "${shown.tab}"`);
    }
    await page.close();
  }
  await browser.close();
  if (failures.length) { console.log("\nFAILED\n  " + failures.join("\n  ")); process.exit(1); }
  console.log(`\nall ${runs.reduce((n, r) => n + r.length, 0)} stops followed by the panel`);
})().catch(e => { console.error(e); process.exit(1); });
