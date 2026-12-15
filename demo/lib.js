// Shared by record.js (the full demo) and promo.js (the short README animation): the drawn cursor, click ripples,
// captions and title cards, the browser launch, and frame capture with time marks for demo/cut.py.
const fs = require("fs"), path = require("path");
let pw;
try { pw = require(process.env.PLAYWRIGHT_CORE || "playwright-core"); } catch (e) { console.error("playwright-core not found: npm i playwright-core, or set PLAYWRIGHT_CORE"); process.exit(1); }
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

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

// Opens VS Code in a headless browser and returns helpers that draw the cursor while really moving and clicking.
async function open(url) {
  const profile = process.env.UCBR_PROFILE || path.resolve(".demo-profile");
  const ctx = await pw.chromium.launchPersistentContext(profile, {
    ...(process.env.UCBR_CHROME ? { executablePath: process.env.UCBR_CHROME } : {}),
    headless: true, viewport: { width: 1600, height: 900 }, colorScheme: "dark" });
  await ctx.addInitScript(OVERLAY);
  const page = ctx.pages()[0] || await ctx.newPage();
  await page.goto(url); await sleep(6000);
  // first run with a new profile: trust the folder, stop showing the welcome page
  const trust = page.getByRole("button", { name: "Yes, I trust the authors" });
  if (await trust.isVisible().catch(() => false)) { await trust.click(); await sleep(1500); }
  const welcome = page.getByText("Show welcome page on startup");
  if (await welcome.isVisible().catch(() => false)) { await welcome.click(); await sleep(500); }
  const h = { ctx, page, cur: { x: 800, y: 450 } };
  h.cmd = async (name) => { await page.keyboard.press("F1"); await sleep(400); await page.keyboard.type(name); await sleep(700); await page.keyboard.press("Enter"); await sleep(700); };
  h.demo = (fn, ...args) => page.evaluate(([f, a]) => window.__demo[f](...a), [fn, args]);
  h.glide = async (x, y, ms = 700) => { await h.demo("glide", x, y, ms); await page.mouse.move(x, y, { steps: 12 }); await sleep(ms + 80); h.cur = { x, y }; };
  h.clickAt = async (x, y, ms) => { await h.glide(x, y, ms); await h.demo("ripple", x, y); await page.mouse.click(x, y); await sleep(250); };
  h.center = async (loc) => { const b = await loc.boundingBox(); return { x: b.x + b.width / 2, y: b.y + b.height / 2 }; };
  h.clickLoc = async (loc, ms) => { const p = await h.center(loc); await h.clickAt(p.x, p.y, ms); };
  h.cap = (t) => h.demo("caption", t);
  return h;
}

// Saves screencast frames to <out>/frames and, on stop(), their times plus the marks to <out>/index.json.
async function capture(h, out) {
  fs.mkdirSync(path.join(out, "frames"), { recursive: true });
  const cdp = await h.ctx.newCDPSession(h.page);
  const index = [], marks = []; let n = 0;
  cdp.on("Page.screencastFrame", async (f) => {
    const file = `f${String(++n).padStart(5, "0")}.jpg`;
    fs.writeFileSync(path.join(out, "frames", file), Buffer.from(f.data, "base64"));
    index.push({ file, t: f.metadata.timestamp });
    try { await cdp.send("Page.screencastFrameAck", { sessionId: f.sessionId }); } catch {}
  });
  return {
    mark(name) { marks.push({ name, t: Date.now() / 1000 }); console.log("mark", name); },
    start: () => cdp.send("Page.startScreencast", { format: "jpeg", quality: 88, maxWidth: 1600, maxHeight: 900, everyNthFrame: 1 }),
    async stop() {
      await cdp.send("Page.stopScreencast"); await sleep(500);
      fs.writeFileSync(path.join(out, "index.json"), JSON.stringify({ frames: index, marks }, null, 1));
      console.log("frames", index.length);
    },
  };
}

module.exports = { sleep, open, capture };
