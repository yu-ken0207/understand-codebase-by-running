// understand-codebase-by-running：偵錯停下來時，把「停在哪裡」送給旁邊的流程圖；在圖上點一步，編輯器跳到那段程式。
const vscode = require("vscode");
const fs = require("fs");
const path = require("path");

let panel = null;          // 流程圖面板
let panelRoot = null;      // 面板對應的工作區資料夾
let lastStop = null;       // 最近一次停下的位置（面板晚開也能補送）
let stopSeq = 0;           // 每次停下一個編號：面板收到同一個編號只處理一次

// 偵錯器給的路徑在遠端連線時可能是 vscode-remote://ssh-remote+…/home/… 這種 URI，取出真正的檔案路徑
function fsPathOf(p) {
  if (!p) return p;
  if (/^[a-z][a-z0-9+.-]*:\/\//i.test(p) || p.startsWith("vscode-remote:")) {
    try { return vscode.Uri.parse(p).path; } catch (e) { return p; }
  }
  return p;
}

function playerFile(folder) {
  const rel = vscode.workspace.getConfiguration("ucbr", folder.uri).get("playerPath");
  const file = path.join(folder.uri.fsPath, rel);
  return fs.existsSync(file) ? file : null;
}

function pickFolder(session) {
  if (session && session.workspaceFolder) return session.workspaceFolder;
  const folders = vscode.workspace.workspaceFolders || [];
  return folders.find(f => playerFile(f)) || folders[0];
}

function openPanel(folder, reveal = true) {
  const file = folder && playerFile(folder);
  if (!file) {
    vscode.window.showWarningMessage(vscode.l10n.t("No diagram found. Run `ucbr player` first to create {0}",
      vscode.workspace.getConfiguration("ucbr").get("playerPath")));
    return null;
  }
  if (panel && panelRoot === folder.uri.fsPath) {
    if (reveal) panel.reveal(vscode.ViewColumn.Beside, true);
    return panel;
  }
  if (panel) panel.dispose();
  panel = vscode.window.createWebviewPanel("ucbr", "Understand Codebase by Running", { viewColumn: vscode.ViewColumn.Beside, preserveFocus: true },
    { enableScripts: true, retainContextWhenHidden: true });
  panelRoot = folder.uri.fsPath;
  panel.webview.html = fs.readFileSync(file, "utf8");
  panel.onDidDispose(() => { panel = null; panelRoot = null; });
  panel.webview.onDidReceiveMessage(async msg => {
    if (msg.type === "ready" && lastStop) panel.webview.postMessage(lastStop);
    if (msg.type === "open" && msg.file) {
      const target = path.isAbsolute(msg.file) ? msg.file : path.join(panelRoot, msg.file);
      if (!fs.existsSync(target)) return;
      const doc = await vscode.workspace.openTextDocument(target);
      const line = Math.max(0, (msg.line || 1) - 1);
      await vscode.window.showTextDocument(doc, { viewColumn: vscode.ViewColumn.One, preserveFocus: true,
        selection: new vscode.Range(line, 0, line, 0) });
    }
  });
  return panel;
}

async function onStopped(session, body) {
  const folder = pickFolder(session);
  if (!folder || !playerFile(folder)) return;
  try {
    const threadId = body.threadId;
    const [st, th] = await Promise.all([
      session.customRequest("stackTrace", { threadId, startFrame: 0, levels: 30 }),
      session.customRequest("threads"),
    ]);
    const thread = ((th && th.threads) || []).find(t => t.id === threadId);
    const frames = ((st && st.stackFrames) || [])
      .filter(f => f.source && f.source.path)
      .map(f => {
        const abs = fsPathOf(f.source.path);
        return { name: f.name, line: f.line, path: abs,
                 rel: path.relative(folder.uri.fsPath, abs).split(path.sep).join("/") };
      });
    const program = session.configuration && session.configuration.program
      ? path.relative(folder.uri.fsPath, session.configuration.program.replace("${workspaceFolder}", folder.uri.fsPath)).split(path.sep).join("/")
      : "";
    lastStop = { type: "stopped", seq: ++stopSeq, reason: body.reason, thread: thread ? thread.name : "", program, frames };
    const openOnStop = vscode.workspace.getConfiguration("ucbr", folder.uri).get("openOnStop");
    if (!panel && openOnStop) openPanel(folder, true);
    if (panel) panel.webview.postMessage(lastStop);
  } catch (e) {
    console.error("[ucbr]", e);
  }
}

function activate(context) {
  context.subscriptions.push(
    vscode.commands.registerCommand("ucbr.show", () => openPanel(pickFolder(vscode.debug.activeDebugSession))),
    vscode.commands.registerCommand("ucbr.reload", () => {
      const folder = pickFolder(vscode.debug.activeDebugSession);
      if (panel) { panel.dispose(); panel = null; }
      openPanel(folder);
    }),
    vscode.debug.registerDebugAdapterTrackerFactory("*", {
      createDebugAdapterTracker(session) {
        return {
          onDidSendMessage(m) {
            if (m.type === "event" && m.event === "stopped") onStopped(session, m.body || {});
            if (m.type === "event" && m.event === "continued" && panel) panel.webview.postMessage({ type: "continued" });
          },
        };
      },
    }),
  );
}

function deactivate() {}

module.exports = { activate, deactivate };
