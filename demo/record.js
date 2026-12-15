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
const { sleep, open, capture } = require("./lib");
const path = require("path");
const OUT = process.argv[2]; if (!OUT) { console.error("usage: node demo/record.js <outdir>"); process.exit(1); }
const URL = process.env.UCBR_VSCODE_URL || `http://127.0.0.1:3010/?folder=${process.env.UCBR_WORKSPACE || ""}`;

(async () => {
  const h = await open(URL);
  const { page, ctx, cmd, demo, glide, clickAt, center, clickLoc, cap } = h;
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

  // ---- recording starts ----
  const rec = await capture(h, OUT); const mark = rec.mark;
  await demo("card", '<div class="tag">Demo · httpx</div><h1>understand-codebase-by-running</h1><p>Understand a Python codebase by running it, step by step</p>');
  await rec.start();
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
  await glide(h.cur.x + 420, h.cur.y + 380, 500);          // move away so no tooltip shows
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
  await glide(h.cur.x - 260, h.cur.y + 300, 500);          // move away so no tooltip shows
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
  await rec.stop();
  await ctx.close();
})().catch((e) => { console.error(e); process.exit(1); });
