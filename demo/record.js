// Record the demo video: browser VS Code (openvscode-server) with a drawn cursor, click ripples, English captions and
// title cards. Frames are captured with CDP screencast plus time marks; demo/cut.py turns them into an mp4.
// usage: node demo/record.js <outdir>        (see demo/README.md for the setup)
//
// Environment:
//   UCBR_VSCODE_URL   VS Code URL with the httpx workspace open (default http://127.0.0.1:3010/?folder=$UCBR_WORKSPACE)
//   UCBR_WORKSPACE    path of the httpx checkout that has learn/ from examples/httpx
//   UCBR_CHROME       Chrome or Chromium executable (default: Playwright's own browser)
//   UCBR_PROFILE      browser profile folder kept between runs (default ./.demo-profile)
//   PLAYWRIGHT_CORE   path to the playwright-core package if require("playwright-core") does not find it
let pw;
try { pw = require(process.env.PLAYWRIGHT_CORE || "playwright-core"); } catch (e) { console.error("playwright-core not found: npm i playwright-core, or set PLAYWRIGHT_CORE"); process.exit(1); }
const { chromium } = pw;
const fs = require("fs"), path = require("path");
const OUT = process.argv[2]; if (!OUT) { console.error("usage: node demo/record.js <outdir>"); process.exit(1); }
fs.mkdirSync(path.join(OUT, "frames"), { recursive: true });
const WS = process.env.UCBR_WORKSPACE || "";
const URL = process.env.UCBR_VSCODE_URL || `http://127.0.0.1:3010/?folder=${WS}`;
const PROFILE = process.env.UCBR_PROFILE || path.resolve(".demo-profile");
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const marks = []; const mark = (name) => { marks.push({ name, t: Date.now() / 1000 }); console.log("mark", name); };

const OVERLAY = `
window.addEventListener('DOMContentLoaded', () => {
  const css = document.createElement('style');
  css.textContent = \`
    #demo-cursor{position:fixed;left:0;top:0;z-index:2147483647;pointer-events:none;transform:translate(800px,450px);transition:transform var(--dur,0ms) cubic-bezier(.4,0,.2,1)}
    .demo-ripple{position:fixed;z-index:2147483646;pointer-events:none;width:46px;height:46px;border-radius:50%;border:3px solid rgba(255,255,255,.95);background:rgba(255,255,255,.18);transition:transform .5s ease-out,opacity .5s ease-out}
    #demo-cap{position:fixed;left:70px;bottom:40px;z-index:2147483645;pointer-events:none;max-width:860px;
      background:rgba(20,18,16,.88);color:#f4f1ea;font:500 24px/1.35 -apple-system,"Segoe UI",Inter,Arial,sans-serif;padding:12px 22px;border-radius:14px;
      box-shadow:0 6px 24px rgba(0,0,0,.35);opacity:0;transition:opacity .35s}
    #demo-card{position:fixed;inset:0;z-index:2147483644;display:none;align-items:center;justify-content:center;flex-direction:column;gap:18px;
      background:#f4f1ea;color:#1f1d1a;text-align:center;font-family:-apple-system,"Segoe UI",Inter,Arial,sans-serif}
    #demo-card h1{font:600 54px/1.15 Georgia,"Iowan Old Style",serif;margin:0;letter-spacing:.005em}
    #demo-card p{font-size:26px;color:#67625a;margin:0;max-width:1100px}
    #demo-card .tag{font-size:18px;letter-spacing:.12em;text-transform:uppercase;color:#b3532f}\`;
  document.head.appendChild(css);
  const c = document.createElement('div'); c.id = 'demo-cursor';
  c.innerHTML = '<svg width="30" height="30" viewBox="0 0 24 24" style="filter:drop-shadow(0 1px 2px rgba(0,0,0,.6))"><path d="M3 2 L3 19 L7.5 14.5 L10.5 21 L13 20 L10 13.5 L16.5 13.5 Z" fill="white" stroke="black" stroke-width="1.2" stroke-linejoin="round"/></svg>';
  const cap = document.createElement('div'); cap.id = 'demo-cap';
  const card = document.createElement('div'); card.id = 'demo-card';
  document.body.append(c, cap, card);
});
window.__demo = {
  glide(x, y, ms) { const c = document.getElementById('demo-cursor'); c.style.setProperty('--dur', ms + 'ms'); c.style.transform = 'translate(' + x + 'px,' + y + 'px)'; },
  ripple(x, y) { const r = document.createElement('div'); r.className = 'demo-ripple'; r.style.left = (x - 23) + 'px'; r.style.top = (y - 23) + 'px';
    r.style.transform = 'scale(.3)'; r.style.opacity = '1'; document.body.appendChild(r);
    requestAnimationFrame(() => requestAnimationFrame(() => { r.style.transform = 'scale(1.1)'; r.style.opacity = '0'; })); setTimeout(() => r.remove(), 700); },
  caption(text) { const el = document.getElementById('demo-cap'); if (!text) { el.style.opacity = '0'; return; } el.textContent = text; el.style.opacity = '1'; },
  card(html) { const el = document.getElementById('demo-card'); if (!html) { el.style.display = 'none'; return; } el.innerHTML = html; el.style.display = 'flex'; },
};`;

(async () => {
  const ctx = await chromium.launchPersistentContext(PROFILE, {
    ...(process.env.UCBR_CHROME ? { executablePath: process.env.UCBR_CHROME } : {}),
    headless: true, viewport: { width: 1600, height: 900 }, colorScheme: "dark" });
  await ctx.addInitScript(OVERLAY);
  const page = ctx.pages()[0] || await ctx.newPage();
  await page.goto(URL); await sleep(6000);
  // first run with a new profile: trust the folder, stop showing the welcome page
  const trust = page.getByRole("button", { name: "Yes, I trust the authors" });
  if (await trust.isVisible().catch(() => false)) { await trust.click(); await sleep(1500); }
  const welcome = page.getByText("Show welcome page on startup");
  if (await welcome.isVisible().catch(() => false)) { await welcome.click(); await sleep(500); }
  const cmd = async (name) => { await page.keyboard.press("F1"); await sleep(400); await page.keyboard.type(name); await sleep(700); await page.keyboard.press("Enter"); await sleep(700); };
  await cmd("Debug: Remove All Breakpoints"); await cmd("View: Close All Editors");
  for (let k = 0; k < 2; k++) {
    const hp = page.locator(".part.panel [aria-label^='Hide Panel'], .part.panel .codicon-panel-close").first();
    if (await hp.isVisible().catch(() => false)) { await hp.click(); await sleep(500); }
  }
  const auxClose = page.locator(".part.auxiliarybar [aria-label^='Hide Secondary Side Bar']").first();
  if (await auxClose.isVisible().catch(() => false)) { await auxClose.click(); await sleep(500); }
  await page.locator(".activitybar .codicon-explorer-view-icon").first().click(); await sleep(600);
  const httpxRow = page.locator(".explorer-folders-view .monaco-list-row", { hasText: /^httpx$/ }).first();
  const clientRow = page.locator(".explorer-folders-view .monaco-list-row", { hasText: "_client.py" }).first();
  if (await clientRow.isVisible().catch(() => false)) { await httpxRow.click(); await sleep(600); }   // collapse; it is expanded on camera

  let cur = { x: 800, y: 450 };
  const demo = (fn, ...args) => page.evaluate(([f, a]) => window.__demo[f](...a), [fn, args]);
  const glide = async (x, y, ms = 700) => { await demo("glide", x, y, ms); await page.mouse.move(x, y, { steps: 12 }); await sleep(ms + 80); cur = { x, y }; };
  const clickAt = async (x, y, ms) => { await glide(x, y, ms); await demo("ripple", x, y); await page.mouse.click(x, y); await sleep(250); };
  const center = async (loc) => { const b = await loc.boundingBox(); return { x: b.x + b.width / 2, y: b.y + b.height / 2 }; };
  const clickLoc = async (loc, ms) => { const p = await center(loc); await clickAt(p.x, p.y, ms); };
  const cap = (t) => demo("caption", t);

  // ---- recording starts ----
  const cdp = await ctx.newCDPSession(page);
  const index = []; let n = 0;
  cdp.on("Page.screencastFrame", async (f) => {
    const file = `f${String(++n).padStart(5, "0")}.jpg`;
    fs.writeFileSync(path.join(OUT, "frames", file), Buffer.from(f.data, "base64"));
    index.push({ file, t: f.metadata.timestamp });
    try { await cdp.send("Page.screencastFrameAck", { sessionId: f.sessionId }); } catch {}
  });
  await demo("card", '<div class="tag">Demo · httpx</div><h1>understand-codebase-by-running</h1><p>Understand a Python codebase by running it, step by step</p>');
  await cdp.send("Page.startScreencast", { format: "jpeg", quality: 88, maxWidth: 1600, maxHeight: 900, everyNthFrame: 1 });
  mark("start"); await sleep(3500); await demo("card", ""); await sleep(300);

  // 1. set a breakpoint
  await cap("Open httpx's client and set a breakpoint where a 401 goes back to the auth flow");
  await clickLoc(httpxRow, 900); await sleep(700);
  await clickLoc(clientRow, 600); await sleep(1500);
  await page.keyboard.press("Control+G"); await sleep(400); await page.keyboard.type("949", { delay: 120 }); await sleep(300); await page.keyboard.press("Enter"); await sleep(1000);
  const line = await page.evaluate(() => { const el = [...document.querySelectorAll(".margin-view-overlays .line-numbers")].find(e => e.textContent.trim() === "949"); const r = el.getBoundingClientRect(); return { x: r.left - 8, y: r.top + r.height / 2 }; });
  const hasBp = () => page.evaluate(() => {
    const ln = [...document.querySelectorAll(".margin-view-overlays .line-numbers")].find(e => e.textContent.trim() === "949");
    const y = ln.getBoundingClientRect().top;
    return [...document.querySelectorAll(".codicon-debug-breakpoint")].some(g => Math.abs(g.getBoundingClientRect().top - y) < 6);
  });
  if (await hasBp()) { await page.mouse.click(line.x, line.y); await sleep(500); }      // remove a leftover breakpoint before the cursor starts moving
  await clickAt(line.x, line.y, 900); await sleep(800);
  if (!(await hasBp())) throw new Error("no breakpoint at line 949");
  await sleep(400);

  // 2. start debugging
  await cap("Pick “Scenario 2: Digest auth” and start debugging");
  await clickLoc(page.locator(".activitybar .codicon-run-view-icon").first(), 800); await sleep(900);
  const sel = page.locator(".start-debug-action-item select").first();
  await clickLoc(sel, 700); await sel.selectOption({ label: "Scenario 2: Digest auth (retried after a 401)" }); await page.keyboard.press("Escape"); await sleep(700);
  await clickLoc(page.locator(".start-debug-action-item .codicon-debug-start").first(), 700);
  await glide(cur.x + 420, cur.y + 380, 500);          // move away so no tooltip shows
  mark("cut_start");
  const webNow = page.frameLocator("iframe.webview").frameLocator("iframe#active-frame");
  await webNow.locator("#here.on").waitFor({ timeout: 90000 });
  await sleep(2500);
  const hidePanel = page.locator(".part.panel [aria-label^='Hide Panel'], .part.panel .codicon-panel-close").first();
  if (await hidePanel.isVisible().catch(() => false)) { await hidePanel.click(); await sleep(500); }
  mark("cut_end");

  // 3. it stops; the diagram opens
  await page.screenshot({ path: path.join(OUT, "after-stop.png") });
  const web = page.frameLocator("iframe.webview").frameLocator("iframe#active-frame");
  await cap("It stops at the breakpoint. The diagram opens beside the code and marks where you are");
  await sleep(1200);
  await glide((await center(web.locator("#here"))).x, (await center(web.locator("#here"))).y, 1000); await sleep(1600);
  const step11 = web.locator("svg text", { hasText: "sync_auth_flow (resumed)" }).first();
  await glide((await center(step11)).x, (await center(step11)).y + 6, 800); await sleep(2200);

  // 4. continue
  await cap("Continue: the second stop moves the diagram to the next hand-off");
  await clickLoc(page.locator(".debug-toolbar [aria-label^='Continue']").first(), 900);
  await glide(cur.x - 260, cur.y + 300, 500);          // move away so no tooltip shows
  await sleep(2700);
  const counter = await web.locator("#counter").innerText(); console.log("after continue:", counter);
  await sleep(1200);

  // 5. click a step to open its source
  await cap("Click any step to jump to its source");
  await clickLoc(web.locator("svg text", { hasText: "handle_request" }).first(), 900); await sleep(2800);

  // 6. timeline
  await cap("Switch to the timeline to see the whole run");
  await clickLoc(web.locator("#mode button[data-m=time]"), 900); await sleep(3200);
  await cap("");

  // closing card
  await page.locator(".debug-toolbar [aria-label^='Stop']").first().click().catch(() => {});
  await demo("card", '<h1>understand-codebase-by-running</h1><p>Runtime sequence diagrams, debugger tours, and a VS Code panel that follows your breakpoints</p><p style="font-size:22px;color:#b3532f">github.com/yu-ken0207/understand-codebase-by-running</p>');
  await sleep(3500); mark("end");
  await cdp.send("Page.stopScreencast"); await sleep(500);
  fs.writeFileSync(path.join(OUT, "index.json"), JSON.stringify({ frames: index, marks }, null, 1));
  console.log("frames", index.length);
  await ctx.close();
})().catch((e) => { console.error(e); process.exit(1); });
