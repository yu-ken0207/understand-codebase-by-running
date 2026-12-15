// Record the short animation at the top of the README: first the problem (reading code you did not write means jumping
// from file to file and still not knowing what runs), then the answer (run it: check the tour, step through it, the
// diagram follows the debugger). Same setup as record.js; demo/cut.py and demo/gif.sh turn the frames into a GIF.
// usage: node demo/promo.js <outdir>
// The workspace terminal should start bash without the user's rc files and with PS1="$ " (see demo/README.md), and
// `ucbr` must be on the PATH of openvscode-server.
const { sleep, open, capture } = require("./lib");
const OUT = process.argv[2]; if (!OUT) { console.error("usage: node demo/promo.js <outdir>"); process.exit(1); }
const URL = process.env.UCBR_VSCODE_URL || `http://127.0.0.1:3010/?folder=${process.env.UCBR_WORKSPACE || ""}`;

(async () => {
  const h = await open(URL);
  const { page, ctx, cmd, demo, glide, clickAt, center, clickLoc, cap } = h;
  await cmd("Debug: Remove All Breakpoints"); await cmd("View: Close All Editors"); await cmd("Terminal: Kill All Terminals");
  for (let k = 0; k < 2; k++) {
    const hp = page.locator(".part.panel [aria-label^='Hide Panel'], .part.panel .codicon-panel-close").first();
    if (await hp.isVisible().catch(() => false)) { await hp.click(); await sleep(500); }
  }
  const auxClose = page.locator(".part.auxiliarybar [aria-label^='Hide Secondary Side Bar']").first();
  if (await auxClose.isVisible().catch(() => false)) { await auxClose.click(); await sleep(500); }
  await page.locator(".activitybar .codicon-explorer-view-icon").first().click(); await sleep(600);
  // open httpx/_client.py at Client.send
  await page.keyboard.press("Control+P"); await sleep(500); await page.keyboard.type("httpx/_client.py"); await sleep(900); await page.keyboard.press("Enter"); await sleep(1500);
  await page.keyboard.press("Control+G"); await sleep(300); await page.keyboard.type("914"); await page.keyboard.press("Enter"); await sleep(300);
  await page.keyboard.press("Escape"); await sleep(800);

  // Where `word` is drawn on editor line `line` (which must be on screen).
  const wordAt = (line, word) => page.evaluate(([line, word]) => {
    const ed = document.querySelector(".editor-group-container.active .monaco-editor");
    const ln = [...ed.querySelectorAll(".margin-view-overlays .line-numbers")].find(e => e.textContent.trim() === String(line));
    if (!ln) return null;
    const top = ln.getBoundingClientRect().top;
    const row = [...ed.querySelectorAll(".view-lines .view-line")].find(e => Math.abs(e.getBoundingClientRect().top - top) < 3);
    const walk = document.createTreeWalker(row, NodeFilter.SHOW_TEXT);
    for (let n; (n = walk.nextNode());) {
      const k = n.textContent.indexOf(word);
      if (k >= 0) { const r = document.createRange(); r.setStart(n, k); r.setEnd(n, k + word.length); const b = r.getBoundingClientRect(); return { x: b.left + b.width / 2, y: b.top + b.height / 2 }; }
    }
    return null;
  }, [line, word]);
  // Scroll so that editor line `line` sits near the top, as you would to read the function you just jumped to.
  const toTop = async (line) => {
    const dy = await page.evaluate((line) => {
      const ed = document.querySelector(".editor-group-container.active .monaco-editor");
      const ln = [...ed.querySelectorAll(".margin-view-overlays .line-numbers")].find(e => e.textContent.trim() === String(line));
      return ln ? Math.round((ln.getBoundingClientRect().top - ed.getBoundingClientRect().top) / ln.getBoundingClientRect().height) - 2 : 0;
    }, line);
    for (let k = 0; k < dy; k++) { await page.keyboard.press("Control+ArrowDown"); await sleep(18); }   // scroll one line at a time
    await sleep(400);
  };
  // Ctrl+click a name to go to its definition, the way you read code by hand.
  const follow = async (line, word, def, ms = 450) => {
    const p = await wordAt(line, word); if (!p) throw new Error(`${word} not on screen at line ${line}`);
    await glide(p.x, p.y, ms); await page.keyboard.down("Control"); await demo("ripple", p.x, p.y);
    await page.mouse.click(p.x, p.y); await page.keyboard.up("Control"); await sleep(350);
    if (def) await toTop(def);
  };

  // ---- recording starts ----
  const rec = await capture(h, OUT); const mark = rec.mark;
  await rec.start(); mark("start");

  // 1. the problem
  await cap("Code you didn't write, maybe code an AI wrote for you. Reading it means jumping from file to file…");
  await sleep(400);
  await follow(914, "_send_handling_auth", 930);
  await follow(942, "_send_handling_redirects", 964);
  await follow(979, "_send_single_request", 1001);
  await follow(1014, "handle_request");
  await toTop(45);      // the docstring is long; bring its `raise NotImplementedError` up
  const raise = await wordAt(57, "NotImplementedError");
  if (raise) await glide(raise.x, raise.y, 600);
  await cap("…and you still don't know which code actually runs, or in what order.");
  await sleep(2000);

  // 2. run it instead
  await cap("So run it instead. One command checks that every breakpoint of the tour is reached.");
  await page.keyboard.press("Control+`"); await sleep(1000);
  await page.keyboard.type("ucbr check learn/tour.json", { delay: 25 }); await sleep(200); await page.keyboard.press("Enter");
  await sleep(1600);
  await clickLoc(page.locator(".part.panel [aria-label^='Hide Panel'], .part.panel .codicon-panel-close").first(), 400); await sleep(200);

  // 3. step through it
  await cap("Set a breakpoint, pick a scenario, press F5");
  await page.locator(".tabs-container .tab", { hasText: "_client.py" }).first().click(); await sleep(400);
  await page.keyboard.press("Control+G"); await sleep(200); await page.keyboard.type("949"); await page.keyboard.press("Enter"); await sleep(500);
  const gutter = await page.evaluate(() => { const el = [...document.querySelectorAll(".editor-group-container.active .margin-view-overlays .line-numbers")].find(e => e.textContent.trim() === "949"); const r = el.getBoundingClientRect(); return { x: r.left - 8, y: r.top + r.height / 2 }; });
  await glide(gutter.x, gutter.y, 450); await demo("ripple", gutter.x, gutter.y); await page.keyboard.press("F9"); await sleep(400);   // F9 on the cursor line
  const hasBp = () => page.locator(".editor-group-container.active .codicon-debug-breakpoint").count();
  if (!(await hasBp())) { await page.mouse.click(gutter.x, gutter.y); await sleep(400); }   // F9 sometimes lands in the closing panel
  if (!(await hasBp())) { await page.screenshot({ path: OUT + "/no-breakpoint.png" }); throw new Error("no breakpoint at line 949"); }
  await clickLoc(page.locator(".activitybar .codicon-run-view-icon").first(), 400); await sleep(300);
  const sel = page.locator(".start-debug-action-item select").first();
  await clickLoc(sel, 350); await sel.selectOption({ label: "Scenario 2: Digest auth (retried after a 401)" }); await page.keyboard.press("Escape"); await sleep(300);
  await clickLoc(page.locator(".start-debug-action-item .codicon-debug-start").first(), 350);
  await glide(h.cur.x + 420, h.cur.y + 380, 400);       // move away so no tooltip shows
  mark("cut_start");
  const web = page.frameLocator("iframe.webview").frameLocator("iframe#active-frame");
  await web.locator("#here.on").waitFor({ timeout: 90000 });
  await sleep(1500);
  const hidePanel = page.locator(".part.panel [aria-label^='Hide Panel'], .part.panel .codicon-panel-close").first();
  if (await hidePanel.isVisible().catch(() => false)) { await hidePanel.click(); await sleep(400); }
  mark("cut_end");

  await cap("It stops, and a diagram of the real run opens beside the code: you are here");
  const here = await center(web.locator("#here")); await glide(here.x, here.y, 600); await sleep(1700);
  await cap("Continue, and the diagram follows your debugger");
  await clickLoc(page.locator(".debug-toolbar [aria-label^='Continue']").first(), 700);
  await glide(h.cur.x - 260, h.cur.y + 300, 400);
  await sleep(1800);
  await cap("");

  // 4. how to get it
  await page.locator(".debug-toolbar [aria-label^='Stop']").first().click().catch(() => {});
  await demo("card", '<h1>understand-codebase-by-running</h1><p>Understand a Python codebase by running it, step by step</p>' +
    '<p style="font:500 24px/1.6 ui-monospace,Menlo,Consolas,monospace;color:#1f1d1a">pip install understand-codebase-by-running</p>' +
    '<p style="font-size:22px;color:#b3532f">VS Code extension: Understand Codebase by Running</p>');
  await sleep(2500); mark("end");
  await rec.stop();
  await ctx.close();
})().catch((e) => { console.error(e); process.exit(1); });
