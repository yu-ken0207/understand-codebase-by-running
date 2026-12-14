"""understand-codebase-by-running: build and verify a runnable debugger tour from tour.json.

    python tour.py build <project>/learn/tour.json   # write learn/README.md and .vscode/launch.json
    python tour.py check <project>/learn/tour.json   # run every scenario, confirm each stop is actually hit
    python tour.py diagram <project>/learn/tour.json # draw each scenario's actual calls as a sequence diagram
    python tour.py diff  <project>/learn/tour.json --base main      # which changed lines (vs main) the scenarios run
    python tour.py diff  <project>/learn/tour.json --commit abc123  # same, for lines a past commit wrote (git blame)

Each stop names a file and a `match` text instead of a line number; the line is
resolved at build/check time, so the tour survives upstream edits. A match must
appear exactly once in the file (add "nth": 2 etc. to pick among repeats).
"""
from __future__ import annotations

import argparse
import ast
import dis
import json
import re
import shutil
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def norm(p) -> str:
    """比對用的路徑：完整路徑，Windows 上不分大小寫。"""
    return os.path.normcase(os.path.realpath(str(p)))


def slash(p) -> str:
    """顯示和資料用的路徑一律用 /。"""
    return str(p).replace(os.sep, "/")


MSG = {
    "zh-TW": {
        "no_file": "找不到檔案：{file}", "no_match": "{file} 裡找不到：{match!r}",
        "many": "{file} 裡 {match!r} 出現 {n} 次（第 {lines} 行），請加 nth",
        "run_failed": "  執行失敗，沒有產生紀錄：", "missed": "沒停到", "order": "有停到，但比上一站早（順序要調）", "ok": "OK",
        "line": "  {i:>2}. {mark:<6} {file}:{line}  經過 {n} 次  {match}", "exit": "  程式結束：{status}",
        "all_ok": "\n全部通過", "problems": "\n有問題，見上面", "wrote": "寫入 {path}", "sc_failed": "{name} 執行失敗：",
        "slice": "寫入 {out}（參與者 {p}、步數 {n}）", "full": "寫入 {out}（參與者 {p}、執行緒 {t}）",
        "player": "寫入 {out}（{s} 關、細節共 {n} 步、{kb} KB）", "need_one": "diff 要給 --base 或 --commit 其中一個",
        "worktree": "工作目錄 vs {base}",
        "d_title": "# 修改涵蓋：{title}",
        "d_about": "只算函式本體裡、可以執行的行（註解、空行、def 標頭、模組層級的行不算）。「沒跑到」代表導覽的劇本沒有執行這些修改，審查時要另外確認，或請作者補劇本／測試。",
        "d_kept": "（那個 commit 在這個檔加了 {added} 行，現在還留 {kept} 行，其餘被後來的 commit 改寫）",
        "d_file": "## {file}：{got}/{total} 行跑到{extra}", "d_load": "（另有 {n} 行是載入時就執行的定義，不算）",
        "d_all": "全部跑到", "d_none": "完全沒跑到", "d_some": "{n} 行沒跑到", "d_func": "- `{func}`（{n} 行）：{state}",
        "d_tests": "## 這次修改附的測試（不算進涵蓋，審查時拿來對照沒跑到的地方）", "d_helpers": "（輔助程式，沒有新測試函式）", "d_sep": "、",
        "d_note": "注意：這是「行」有沒有被執行，不是「每種結果都試過」。一行跑到了，裡面的條件可能永遠只走同一邊（例如判斷停滯的那行每拍都執行，但劇本裡從來沒停滯過）。",
        "d_total": "**總計：{got}/{total} 行跑到**", "d_missing": "（{n} 行沒跑到）", "colon": "：",
    },
    "en": {
        "no_file": "file not found: {file}", "no_match": "not found in {file}: {match!r}",
        "many": "{match!r} appears {n} times in {file} (lines {lines}); add nth",
        "run_failed": "  the run failed and left no record:", "missed": "MISSED", "order": "hit, but before the previous stop (reorder)", "ok": "OK",
        "line": "  {i:>2}. {mark:<6} {file}:{line}  hit {n}x  {match}", "exit": "  program exit: {status}",
        "all_ok": "\nall stops reached", "problems": "\nproblems above", "wrote": "wrote {path}", "sc_failed": "{name} failed:",
        "slice": "wrote {out} ({p} participants, {n} steps)", "full": "wrote {out} ({p} participants, {t} threads)",
        "player": "wrote {out} ({s} scenarios, {n} detail steps, {kb} KB)", "need_one": "diff needs either --base or --commit",
        "worktree": "working tree vs {base}",
        "d_title": "# Change coverage: {title}",
        "d_about": "Counts executable lines inside function bodies only (comments, blank lines, def headers and module-level lines are left out). A line that was not reached means the tour's scenarios never executed that change; check it another way, or ask for a scenario or test.",
        "d_kept": " (that commit added {added} lines to this file; {kept} are still there, the rest were rewritten later)",
        "d_file": "## {file}: {got} of {total} changed lines reached{extra}", "d_load": "({n} more lines run at import time as definitions; not counted)",
        "d_all": "all reached", "d_none": "none reached", "d_some": "{n} not reached", "d_func": "- `{func}` ({n} changed): {state}",
        "d_tests": "## Tests added by this change (not counted; use them to check what the tour did not reach)", "d_helpers": "(helpers, no new test functions)", "d_sep": ", ",
        "d_note": "Note: this is whether each line ran, not whether every outcome was tried. A line can run while its condition always goes the same way (for example, a stall check that runs every tick in a scenario that never stalls).",
        "d_total": "**Total: {got} of {total} changed lines reached**", "d_missing": " ({n} not reached)", "colon": ": ",
    },
}
LANG = "zh-TW"


def msg(key: str, **kw) -> str:
    return MSG[LANG][key].format(**kw)


def load(tour_path: Path):
    tour = json.loads(tour_path.read_text(encoding="utf-8"))
    root = (tour_path.parent / tour.get("root", "..")).resolve()
    return tour, root


def resolve_line(root: Path, stop: dict) -> int:
    path = root / stop["file"]
    if not path.is_file():
        raise SystemExit(msg("no_file", file=stop["file"]))
    lines = path.read_text(encoding="utf-8").splitlines()
    found = [i + 1 for i, text in enumerate(lines) if stop["match"] in text]
    nth = stop.get("nth")
    if not found:
        raise SystemExit(msg("no_match", file=stop["file"], match=stop["match"]))
    if nth is None and len(found) > 1:
        raise SystemExit(msg("many", file=stop["file"], match=stop["match"], n=len(found), lines=found))
    return found[(nth or 1) - 1]


def resolved_stops(tour, root):
    out = []
    for stop in tour["stops"]:
        out.append({**stop, "line": resolve_line(root, stop)})
    return out


PYTHON_OVERRIDE = None


def venv_python(tour, root: Path) -> str:
    """tour.json 的 python（相對於專案）；沒寫或找不到時，Windows 的 venv 在 .venv/Scripts/python.exe。"""
    py = tour.get("python", ".venv/bin/python")
    if os.path.isabs(py) or (root / py).exists() or not py.startswith(".venv/"):
        return py
    win = ".venv/Scripts/python.exe"
    return win if (root / win).exists() else py


def python_for(tour, root: Path) -> str:
    if PYTHON_OVERRIDE:
        return PYTHON_OVERRIDE
    py = venv_python(tour, root)
    if os.path.isabs(py):
        return py
    if "/" not in py and "\\" not in py:   # 指令名（python3、py）：照 PATH 找
        found = shutil.which(py)
        if not found and py in ("python", "python3"):   # Windows 常沒有 python3 這個指令：用正在跑的這個
            return sys.executable
        return found or py
    return str(root / py)


# ---------- build ----------

def build_launch(tour, root: Path):
    vscode = root / ".vscode"
    vscode.mkdir(exist_ok=True)
    launch_path = vscode / "launch.json"
    launch = json.loads(launch_path.read_text(encoding="utf-8")) if launch_path.exists() else {"version": "0.2.0", "configurations": []}
    ours = []
    for sc in tour["scenarios"]:
        ours.append(
            {
                "name": sc["name"],
                "type": "debugpy",
                "request": "launch",
                "program": "${workspaceFolder}/" + sc["script"],
                "python": "${workspaceFolder}/" + venv_python(tour, root),
                "console": sc.get("debug_console", tour.get("debug_console", "integratedTerminal")),
                "justMyCode": sc.get("justMyCode", True),
                "env": sc.get("env", {}),
            }
        )
    names = {c["name"] for c in ours}
    keep = [c for c in launch.get("configurations", []) if c.get("name") not in names]
    launch["configurations"] = ours + keep
    launch_path.write_text(json.dumps(launch, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return launch_path


README_TEXT = {
    "zh-TW": {
        "before": "## 開始前", "open": "1. VS Code 開啟資料夾 `{root}`",
        "how": "2. 先在下面列的位置下中斷點，再到「執行與偵錯」選一個設定開始偵錯", "sep": "：",
        "keys": ["說明裡的動作名稱，在各編輯器的按鍵：", "", "| 動作 | 意思 | VS Code | PyCharm |", "|---|---|---|---|",
                 "| 繼續 | 跑到下一個中斷點 | F5 | F9 |", "| 跳過 | 執行這一行，不進入裡面呼叫的函式 | F10 | F8 |",
                 "| 進入 | 進入這一行呼叫的函式 | F11 | F7 |"],
        "stops": "## {name}：照順序會停在這些地方", "head": "| # | 位置 | 停下來看什麼 | 下一步 |",
        "diagrams": "## 實際執行的循序圖",
        "diagrams_about": "由 `tour.py diagram` 實際跑劇本記下來的呼叫畫成（不是讀程式碼推測的）：只畫跨元件的呼叫，重複的片段收成「×N」，"
                          "每條執行緒一個顏色，虛線框是替身。不同執行緒是同時在跑的，圖上依各自開始的時間排。",
        "mermaid": "Mermaid 版：", "console": "## 偵錯主控台可以輸入", "exercises": "## 看懂之後自己試",
        "footer": "中斷點位置由 `tour.json` 產生，並用 `tour.py check` 實際跑過確認每一個都會停到。",
    },
    "en": {
        "before": "## Before you start", "open": "1. Open the folder `{root}` in your editor",
        "how": "2. Set breakpoints at the places listed below, then pick a scenario under Run and Debug and start debugging", "sep": ": ",
        "keys": ["The steps below name debugger actions; the keys in common editors:", "", "| Action | Meaning | VS Code | PyCharm |",
                 "|---|---|---|---|", "| Continue | Run to the next breakpoint | F5 | F9 |",
                 "| Step over | Run this line without entering the functions it calls | F10 | F8 |",
                 "| Step into | Enter the function this line calls | F11 | F7 |"],
        "stops": "## {name}: where it stops, in order", "head": "| # | Where | What to look at | Next |",
        "diagrams": "## Runtime sequence diagrams",
        "diagrams_about": "Drawn by `tour.py diagram` from the calls the scenarios actually made (not guessed from the source): only calls "
                          "between components are shown, repeats are folded into ×N, one color per thread, stand-ins have dashed boxes. "
                          "Threads run at the same time; the diagram orders them by when each started.",
        "mermaid": "Mermaid: ", "console": "## Things to evaluate in the debug console", "exercises": "## Try it yourself",
        "footer": "Breakpoint lines come from `tour.json`; `tour.py check` runs every scenario to confirm each one is reached.",
    },
}


def lang_of(tour) -> str:
    return tour.get("lang") if tour.get("lang") in README_TEXT else "zh-TW"


def build_readme(tour, root: Path, stops):
    R = README_TEXT[lang_of(tour)]
    path = root / tour.get("readme", "learn/README.md")
    L = [f"# {tour['title']}", ""]
    if tour.get("intro"):
        L += [tour["intro"], ""]
    L += [R["before"], "", R["open"].format(root=root), R["how"], ""]
    for sc in tour["scenarios"]:
        L.append(f"- **{sc['name']}**{R['sep']}{sc.get('about', '')}")
    L += [""] + R["keys"] + [""]
    for sc in tour["scenarios"]:
        mine = [s for s in stops if s["scenario"] == sc["id"]]
        if not mine:
            continue
        L += [R["stops"].format(name=sc["name"]), "", R["head"], "|---|---|---|---|"]
        for i, s in enumerate(mine, 1):
            rel = slash(os.path.relpath(root / s["file"], path.parent))
            loc = f"[{s['file']}:{s['line']}]({rel}#L{s['line']})<br>`{s['match'].strip()}`"
            L.append(f"| {i} | {loc} | {s['look']} | {s.get('next', '')} |")
        L.append("")
    ddir = root / tour.get("diagram", {}).get("dir", "learn/diagrams")
    svgs = [(sc, ddir / f"{sc['id']}.svg") for sc in tour["scenarios"] if (ddir / f"{sc['id']}.svg").exists()]
    if svgs:
        L += [R["diagrams"], "", R["diagrams_about"], ""]
        for sc, svg in svgs:
            rel = slash(os.path.relpath(svg, path.parent))
            mmd = slash(os.path.relpath(svg.with_suffix(".mmd"), path.parent))
            L += [f"### {sc['name']}", "", f"![{sc['name']}]({rel})", "", f"{R['mermaid']}[{mmd}]({mmd})", ""]
    if tour.get("console"):
        L += [R["console"], "", "```python"]
        L += [f"{c['expr']:<44}# {c['why']}" for c in tour["console"]]
        L += ["```", ""]
    if tour.get("exercises"):
        L += [R["exercises"], ""] + [f"- {e}" for e in tour["exercises"]] + [""]
    L += ["---", R["footer"], ""]
    path.write_text("\n".join(L), encoding="utf-8")
    return path


# ---------- check ----------

def run_scenario(tour, root, sc, stops, calls=False):
    targets: dict = {}
    for s in stops:
        targets.setdefault(norm(root / s["file"]), []).append(s["line"])
    with tempfile.TemporaryDirectory() as tmp:
        tpath, rpath = Path(tmp) / "targets.json", Path(tmp) / "result.json"
        if calls:
            d = tour.get("diagram", {})
            targets["__calls__"] = {"roots": [str(root)], "skip": [str(root / s) for s in d.get("skip_dirs", [".venv", "venv"])]}
        tpath.write_text(json.dumps(targets), encoding="utf-8")
        env = os.environ | sc.get("env", {})
        proc = subprocess.run(
            [python_for(tour, root), str(HERE / "_trace_runner.py"), str(tpath), str(rpath), str(root / sc["script"])],
            cwd=root, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=sc.get("timeout", 600),
        )
        if not rpath.exists():
            return None, proc
        return json.loads(rpath.read_text(encoding="utf-8")), proc


def check(tour, root, stops, only=None):
    ok_all = True
    for sc in tour["scenarios"]:
        if only and sc["id"] not in only:
            continue
        mine = [s for s in stops if s["scenario"] == sc["id"]]
        print(f"\n== {sc['name']} ({sc['script']})")
        result, proc = run_scenario(tour, root, sc, mine)
        if result is None:
            print(msg("run_failed") + "\n" + proc.stderr[-2000:])
            ok_all = False
            continue
        order = {(norm(f), ln): i for i, (f, ln) in enumerate(result["hits"])}
        last = -1
        for i, s in enumerate(mine, 1):
            key = (norm(root / s["file"]), s["line"])
            n = result["counts"].get(f"{key[0]}:{key[1]}", 0)
            if n == 0:
                mark, ok_all = msg("missed"), False
            elif order[key] < last:
                mark = msg("order")
                ok_all = False
            else:
                mark = msg("ok")
            last = max(last, order.get(key, last))
            print(msg("line", i=i, mark=mark, file=s["file"], line=s["line"], n=n, match=s["match"].strip()[:50]))
        print(msg("exit", status=result["exit"]))
        if result["exit"] != "ok" and not sc.get("expect_error"):
            ok_all = False
            print(proc.stderr[-1500:])
    print(msg("all_ok") if ok_all else msg("problems"))
    return ok_all


# ---------- diff：這次修改有哪些行被劇本跑到 ----------

def git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8",
                          errors="replace", check=True).stdout


def _is_test(f: str) -> bool:
    name = os.path.basename(f)
    return f.startswith("tests/") or "/tests/" in f or name.startswith("test_") or name.endswith("_test.py")


def changed_lines_base(root: Path, base: str) -> dict[str, set[int]]:
    """工作目錄跟 base 比，新增或修改的行（新檔的行號）。"""
    out: dict[str, set[int]] = {}
    cur = None
    for line in git(root, "diff", "-U0", base, "--", "*.py").splitlines():
        if line.startswith("+++ "):
            cur = None if line.endswith("/dev/null") else line[6:]
        elif line.startswith("@@") and cur:
            m = re.search(r"\+(\d+)(?:,(\d+))?", line)
            start, n = int(m.group(1)), int(m.group(2) or 1)
            out.setdefault(cur, set()).update(range(start, start + n))
    return out


def changed_lines_commit(root: Path, commit: str) -> tuple[dict[str, set[int]], dict[str, int]]:
    """某個過去的 commit 寫的行，現在還留在工作目錄的哪裡（git blame，忽略空白、追蹤搬移）。
    回傳 (留下的行, 每個檔那個 commit 原本加了幾行)。"""
    sha = git(root, "rev-parse", commit).strip()
    files = [f for f in git(root, "show", "--name-only", "--format=", sha).split() if f.endswith(".py")]
    added: dict[str, int] = {}
    for line in git(root, "show", "--numstat", "--format=", sha).splitlines():
        a, _, f = line.split("\t")
        if f.endswith(".py") and a.isdigit():
            added[f] = int(a)
    out: dict[str, set[int]] = {}
    for f in files:
        if not (root / f).is_file():
            continue
        for line in git(root, "blame", "-w", "-M", "-C", "--line-porcelain", "--", f).splitlines():
            m = re.match(r"^([0-9a-f]{40}) \d+ (\d+)", line)
            if m and m.group(1) == sha:
                out.setdefault(f, set()).add(int(m.group(2)))
    return out, added


def classify(path: Path) -> tuple[dict[int, str], set[int]]:
    """函式本體裡的行 → 所屬函式名；另外回傳「載入時就執行」的行（模組、class 層、def 標頭、裝飾器）。
    只有函式本體的行拿來算有沒有跑到：def 那行在 import 時就會經過，算進去會讓沒被呼叫的函式看起來有跑到。"""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    body_owner: dict[int, str] = {}

    def walk(node, prefix=""):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                name = f"{prefix}{child.name}"
                first = child.body[0]
                if isinstance(first, ast.Expr) and isinstance(getattr(first, "value", None), ast.Constant) \
                        and isinstance(first.value.value, str) and len(child.body) > 1:
                    first = child.body[1]          # 跳過 docstring
                for ln in range(first.lineno, child.end_lineno + 1):
                    body_owner[ln] = name           # 內層函式會覆寫成較深的名字
                walk(child, name + ".")
            elif isinstance(child, ast.ClassDef):
                walk(child, f"{prefix}{child.name}.")
            else:
                walk(child, prefix)

    walk(tree)
    code = compile(path.read_text(encoding="utf-8"), str(path), "exec")
    executable: set[int] = set()
    stack = [code]
    while stack:
        c = stack.pop()
        executable.update(ln for _, ln in dis.findlinestarts(c) if ln)
        stack.extend(k for k in c.co_consts if hasattr(k, "co_code"))
    load_time = {ln for ln in executable if ln not in body_owner}
    return {ln: owner for ln, owner in body_owner.items() if ln in executable}, load_time


def _ranges(lines: list[int]) -> list[tuple[int, int]]:
    out: list[tuple[int, int]] = []
    for ln in sorted(lines):
        if out and ln == out[-1][1] + 1:
            out[-1] = (out[-1][0], ln)
        else:
            out.append((ln, ln))
    return out


def diff_report(tour, root: Path, changed: dict[str, set[int]], title: str, md_path: Path | None,
                added: dict[str, int] | None = None) -> bool:
    plan: dict[str, dict] = {}
    tests: dict[str, list[str]] = {}
    for f, lines in sorted(changed.items()):
        path = root / f
        if not path.is_file():
            continue
        if _is_test(f):
            owner, _ = classify(path)
            tests[f] = sorted({owner[ln] for ln in lines if ln in owner and owner[ln].split(".")[-1].startswith("test")})
            continue
        owner, load_time = classify(path)
        body = {ln for ln in lines if ln in owner}
        plan[f] = {"body": body, "owner": owner, "load": {ln for ln in lines if ln in load_time},
                   "text": path.read_text(encoding="utf-8").splitlines()}
    targets: dict[str, list[int]] = {}
    for f, info in plan.items():
        if info["body"]:
            targets[norm(root / f)] = sorted(info["body"])
    hit: dict[str, set[int]] = {}
    for sc in tour["scenarios"]:
        stops = [{"file": os.path.relpath(f, norm(root)), "line": ln} for f, lines in targets.items() for ln in lines]
        result, proc = run_scenario(tour, root, sc, stops)
        if result is None:
            print(msg("sc_failed", name=sc["name"]) + "\n" + proc.stderr[-1500:])
            return False
        for key, n in result["counts"].items():
            f, ln = key.rsplit(":", 1)
            hit.setdefault(slash(os.path.relpath(f, norm(root))), set()).add(int(ln))

    L = [msg("d_title", title=title), "", msg("d_about"), ""]
    total = total_hit = 0
    for f, info in plan.items():
        body, got = info["body"], hit.get(f, set()) & info["body"]
        total += len(body)
        total_hit += len(got)
        kept = len(changed.get(f, ()))
        extra = (msg("d_kept", added=added[f], kept=kept)
                 if added and f in added and added[f] > kept else "")
        L.append(msg("d_file", file=f, got=len(got), total=len(body), extra=extra))
        if info["load"]:
            L.append(msg("d_load", n=len(info["load"])))
        L.append("")
        by_func: dict[str, list[int]] = {}
        for ln in body:
            by_func.setdefault(info["owner"][ln], []).append(ln)
        for func, lines in sorted(by_func.items(), key=lambda kv: min(kv[1])):
            miss = [ln for ln in lines if ln not in got]
            state = msg("d_all") if not miss else (msg("d_none") if len(miss) == len(lines) else msg("d_some", n=len(miss)))
            L.append(msg("d_func", func=func, n=len(lines), state=state))
            for a, b in _ranges(miss):
                code = info["text"][a - 1].strip()
                where = f"{a}" if a == b else f"{a}-{b}"
                base = md_path.resolve().parent if md_path and root in md_path.resolve().parents else root
                L.append(f"  - [{where}]({slash(os.path.relpath(root / f, base))}#L{a})　`{code[:90]}`")
        L.append("")
    if tests:
        L += [msg("d_tests"), ""]
        for f, names in tests.items():
            L.append(f"- {f}" + msg("colon") + (msg("d_sep").join(f"`{n.split('.')[-1]}`" for n in names) if names else msg("d_helpers")))
        L.append("")
    L += [msg("d_note"), ""]
    L.insert(4, msg("d_total", got=total_hit, total=total) + (msg("d_missing", n=total - total_hit) if total > total_hit else "") + "\n")
    text = "\n".join(L)
    print(text)
    if md_path:
        md_path.parent.mkdir(parents=True, exist_ok=True)
        md_path.write_text(text + "\n", encoding="utf-8")
        print(msg("wrote", path=md_path))
    return True


# ---------- diagram：執行期循序圖 ----------

def diagrams(tour, root: Path, a=None):
    """沒給切片參數：每一關畫完整的圖（給 README）。給了 --scenario 等參數：只畫一段，印出對照表格（給對話用）。"""
    sys.path.insert(0, str(HERE))
    import seqdiagram

    seqdiagram.set_lang(lang_of(tour))
    cfg = tour.get("diagram", {})
    out_dir = root / cfg.get("dir", "learn/diagrams")
    out_dir.mkdir(parents=True, exist_ok=True)
    sliced = a is not None and any([a.scenario, a.after, a.until, a.threads, a.overview, a.max, a.hide])
    scenarios = [sc for sc in tour["scenarios"] if not (a and a.scenario) or sc["id"] == a.scenario]
    for sc in scenarios:
        cache = out_dir / f"{sc['id']}.calls.json"
        if cache.exists() and not (a and a.refresh):
            calls = json.loads(cache.read_text(encoding="utf-8"))
        else:
            result, proc = run_scenario(tour, root, sc, [], calls=True)
            if result is None:
                print(msg("sc_failed", name=sc["name"]) + "\n" + proc.stderr[-1500:])
                continue
            calls = result["calls"]
            cache.write_text(json.dumps(calls), encoding="utf-8")
        d = seqdiagram.build(
            str(root), calls, hide=cfg.get("hide", []) + ([h.strip() for h in a.hide.split(",")] if (a and a.hide) else []), stub_dirs=tuple(cfg.get("stub_dirs", ["learn/", "tests/"])),
            thread_labels=cfg.get("threads", {}), start_after=cfg.get("start_after", ""), start_at=cfg.get("start_at", ""),
            groups=cfg.get("groups", {}) if (a and a.overview) else {},
            hide_groups=cfg.get("overview_hide", []) if (a and a.overview) else [],
            threads_only=[t.strip() for t in a.threads.split(",")] if (a and a.threads) else None,
            after=(a.after or "") if a else "", until=(a.until or "") if a else "",
            max_msgs=(a.max or (15 if sliced else 0)) if a else 0)
        if sliced:
            title = a.title or sc["name"]
            out = a.out or (out_dir / f"{sc['id']}-slice.svg")
            Path(out).write_text(seqdiagram.to_svg(d, title), encoding="utf-8")
            print(msg("slice", out=out, p=len(d.participants), n=sum(1 for it in d.items for _ in (seqdiagram._flat(it) if isinstance(it, seqdiagram.Loop) else [it]))) + "\n")
            print(seqdiagram.to_table(d))
        else:
            title = sc["name"] + ("：實際執行的呼叫" if lang_of(tour) == "zh-TW" else ": the calls it actually made")
            (out_dir / f"{sc['id']}.svg").write_text(seqdiagram.to_svg(d, title), encoding="utf-8")
            (out_dir / f"{sc['id']}.mmd").write_text(seqdiagram.to_mermaid(d), encoding="utf-8")
            print(msg("full", out=out_dir / (sc["id"] + ".svg"), p=len(d.participants), t=len(d.threads)))


def load_calls(tour, root: Path, sc, refresh: bool = False):
    """劇本的執行紀錄（有快取；舊快取沒有時間就重跑）。"""
    out_dir = root / tour.get("diagram", {}).get("dir", "learn/diagrams")
    out_dir.mkdir(parents=True, exist_ok=True)
    cache = out_dir / f"{sc['id']}.calls.json"
    if cache.exists() and not refresh:
        calls = json.loads(cache.read_text(encoding="utf-8"))
        if not calls or len(calls[0]) >= 5:
            return calls
    result, proc = run_scenario(tour, root, sc, [], calls=True)
    if result is None:
        raise SystemExit(msg("sc_failed", name=sc["name"]) + "\n" + proc.stderr[-1500:])
    cache.write_text(json.dumps(result["calls"]), encoding="utf-8")
    return result["calls"]


def player(tour, root: Path, a):
    """互動網頁：每一關一個分頁，總覽／細節、循序／時間軸、逐步播放、每步說明與導覽站。"""
    sys.path.insert(0, str(HERE))
    import seqdiagram

    seqdiagram.set_lang(lang_of(tour))
    cfg = tour.get("diagram", {})
    groups, notes = cfg.get("groups", {}), cfg.get("notes", {})
    stops = resolved_stops(tour, root)
    scen_out = []
    for sc in tour["scenarios"]:
        calls = load_calls(tour, root, sc, a.refresh)
        my_stops = []
        for st in [s for s in stops if s["scenario"] == sc["id"]]:
            owner, _ = classify(root / st["file"])
            my_stops.append({"abs": norm(root / st["file"]), "func": owner.get(st["line"], "")})
        common = dict(hide=cfg.get("hide", []), stub_dirs=tuple(cfg.get("stub_dirs", ["learn/", "tests/"])),
                      thread_labels=cfg.get("threads", {}), start_after=cfg.get("start_after", ""),
                      start_at=cfg.get("start_at", ""))
        detail = seqdiagram.build(str(root), calls, **common)
        entry = {"id": sc["id"], "name": sc["name"], "script": sc["script"], "about": sc.get("about", ""),
                 "detail": seqdiagram.to_data(detail, str(root), notes, my_stops, groups)}
        if groups:
            ov = seqdiagram.build(str(root), calls, groups=groups, hide_groups=cfg.get("overview_hide", []), **common)
            entry["overview"] = seqdiagram.to_data(ov, str(root), notes, my_stops, groups)
        scen_out.append(entry)
    data = {"title": tour["title"], "lang": lang_of(tour), "scenarios": scen_out, "threadLabels": cfg.get("threads", {})}
    page = (HERE / "player.html").read_text(encoding="utf-8")
    page = page.replace("/*TITLE*/", tour["title"]).replace(
        "/*DATA*/", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
    out = a.out or (root / cfg.get("dir", "learn/diagrams") / "player.html")
    Path(out).write_text(page, encoding="utf-8")
    n = sum(len(e["detail"]["steps"]) for e in scen_out)
    print(msg("player", out=out, s=len(scen_out), n=n, kb=len(page) // 1024))


def main():
    for stream in (sys.stdout, sys.stderr):   # Windows 主控台常是 cp950：印不出的字改成替代字，不中斷
        stream.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["build", "check", "diff", "diagram", "player"])
    ap.add_argument("tour", type=Path)
    ap.add_argument("--only", nargs="*", help="only these scenario ids")
    ap.add_argument("--python", help="run the scenarios with this Python instead of the one in tour.json")
    ap.add_argument("--base", help="diff: compare the working tree with this revision (for a PR: main or the merge-base)")
    ap.add_argument("--commit", help="diff: the lines a past commit wrote, found in the current code with git blame")
    ap.add_argument("--md", type=Path, help="diff: also save the report as Markdown")
    ap.add_argument("--scenario", help="diagram: only this scenario (any slice option also prints the step table)")
    ap.add_argument("--overview", action="store_true", help="diagram: fold participants into diagram.groups from tour.json")
    ap.add_argument("--threads", help="diagram: only these threads (display names, comma separated)")
    ap.add_argument("--after", help="diagram: start at the first call with this name (name#2 for the second)")
    ap.add_argument("--until", help="diagram: stop after the first call with this name")
    ap.add_argument("--hide", help="diagram: extra functions or participants to leave out (comma separated)")
    ap.add_argument("--max", type=int, help="diagram: at most this many steps (slices default to 15)")
    ap.add_argument("--title", help="diagram: title")
    ap.add_argument("--out", type=Path, help="diagram: where to save a slice (default learn/diagrams/<id>-slice.svg)")
    ap.add_argument("--refresh", action="store_true", help="diagram/player: run the scenarios again instead of using cached calls")
    a = ap.parse_args()
    tour, root = load(a.tour.resolve())
    global LANG, PYTHON_OVERRIDE
    LANG = lang_of(tour)
    PYTHON_OVERRIDE = a.python
    if a.cmd == "diff":
        if bool(a.base) == bool(a.commit):
            raise SystemExit(msg("need_one"))
        if a.base:
            ok = diff_report(tour, root, changed_lines_base(root, a.base), msg("worktree", base=a.base), a.md)
        else:
            changed, added = changed_lines_commit(root, a.commit)
            subject = git(root, "log", "-1", "--format=%h %s", a.commit).strip()
            ok = diff_report(tour, root, changed, f"commit {subject}", a.md, added)
        sys.exit(0 if ok else 1)
    if a.cmd == "diagram":
        diagrams(tour, root, a)
        return
    if a.cmd == "player":
        player(tour, root, a)
        return
    stops = resolved_stops(tour, root)
    if a.cmd == "build":
        print(msg("wrote", path=build_launch(tour, root)))
        print(msg("wrote", path=build_readme(tour, root, stops)))
    else:
        sys.exit(0 if check(tour, root, stops, a.only) else 1)


if __name__ == "__main__":
    main()
