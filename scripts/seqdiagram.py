"""把劇本實際執行的呼叫紀錄畫成循序圖（SVG、Mermaid、Markdown 表格）。

參與者 = 檔案（模組）＋類別，可用 groups 收成較大的方塊；只畫跨參與者的呼叫；同一條執行緒裡重複的片段收成「×N」；
每條執行緒一個顏色；例外畫紅色虛線。可以只取一段（某幾條執行緒、從某個呼叫到某個呼叫、最多 N 步），
給對話裡回答單一問題用：箭頭有編號，表格的編號跟圖一樣。
"""
from __future__ import annotations

import html
import os
from dataclasses import dataclass, field

TEXT = {
    "zh-TW": {"resumed": "（繼續）", "stub": "（替身）", "raises": "丟出 ", "thread": "執行緒：", "start": "（執行緒起點）",
              "more_svg": "…後面還有 {n} 步沒畫（超過上限）", "head": ["#", "執行緒", "從", "到", "做什麼"],
              "start_cell": "（執行緒起點）", "loop": "（重複 ×{n}）", "more_table": "後面還有 {n} 步沒列出（超過上限）。"},
    "en": {"resumed": " (resumed)", "stub": " (stand-in)", "raises": "raises ", "thread": "Thread: ", "start": " (thread starts)",
           "more_svg": "…{n} more steps not drawn (over the limit)", "head": ["#", "Thread", "From", "To", "Call"],
           "start_cell": "(thread starts)", "loop": " (×{n})", "more_table": "{n} more steps not listed (over the limit)."},
}
LANG = "zh-TW"


def set_lang(lang: str) -> None:
    global LANG
    LANG = lang if lang in TEXT else "zh-TW"


def tx(key: str) -> str:
    return TEXT[LANG][key]


PALETTE = ["#2563eb", "#d97706", "#059669", "#db2777", "#7c3aed", "#0891b2", "#65a30d", "#dc2626"]


@dataclass
class Msg:
    thread: str
    src: str | None
    dst: str
    name: str
    i: int
    raised: bool = False        # True = 例外從 src 丟回 dst（虛線）
    no: int = 0                 # 圖上的編號
    t: float = 0.0              # 劇本開始後幾秒
    where: tuple = ()           # (檔案絕對路徑, qualname)：被呼叫的函式（例外時是接到的那層）
    caller: tuple = ()          # (檔案絕對路徑, qualname)：發出這個呼叫的函式
    resumed: bool = False       # 一般產生器被 next()／send() 叫醒（畫成「繼續」）


@dataclass
class Loop:
    thread: str
    body: list
    times: int
    i: int
    t_end: float = 0.0


@dataclass
class Diagram:
    participants: list[str]
    stub: set[str]
    items: list
    threads: dict[str, str] = field(default_factory=dict)    # 顯示名 → 顏色
    truncated: int = 0                                        # 超過 max 沒畫的步數


def participant(root: str, filename: str, qualname: str, stub_dirs: tuple[str, ...]) -> tuple[str, str, bool]:
    rel = os.path.relpath(filename, root).replace(os.sep, "/")
    mod = rel[:-3] if rel.endswith(".py") else rel
    parts = [q for q in qualname.split(".") if q != "<locals>"]
    cls = parts[0] if len(parts) > 1 and parts[0].lstrip("_")[:1].isupper() else ""
    name = parts[-1]                                            # 內層函式用自己的名字（runner、wrapper…）
    short = mod.split("/", 1)[1] if mod.count("/") >= 1 and not mod.startswith(("learn/", "tests/")) else mod
    who = f"{short}.{cls}" if cls else short
    return who, name, rel.startswith(stub_dirs)


def _group(who: str, groups: dict[str, str]) -> str:
    for prefix, label in groups.items():
        if who == prefix or who.startswith(prefix):
            return label
    return who


def thread_label(name: str, labels: dict[str, str]) -> str:
    for prefix, label in labels.items():
        if name.startswith(prefix):
            return label
    return name


def _key(m):
    return (m.src, m.dst, m.name, m.raised, m.resumed) if isinstance(m, Msg) else ("loop", tuple(_key(b) for b in m.body), m.times)


def compress(seq: list, max_len: int = 12) -> list:
    out, i = [], 0
    while i < len(seq):
        best = (1, 1)                                   # (長度, 次數)
        for L in range(1, min(max_len, (len(seq) - i) // 2) + 1):
            block = [_key(m) for m in seq[i:i + L]]
            r = 1
            while seq[i + r * L:i + (r + 1) * L] and [_key(m) for m in seq[i + r * L:i + (r + 1) * L]] == block:
                r += 1
            if r >= 2 and r * L > best[0] * best[1]:
                best = (L, r)
        L, r = best
        if r >= 2:
            last = seq[i + L * r - 1]
            out.append(Loop(seq[i].thread, seq[i:i + L], r, seq[i].i,
                            last.t_end if isinstance(last, Loop) else getattr(last, "t", 0.0)))
            i += L * r
        else:
            out.append(seq[i])
            i += 1
    return out


_PROPS: dict[str, set[str]] = {}


def _properties(path: str) -> set[str]:
    """這個檔案裡被 @property（或 cached_property、.setter）裝飾的方法 qualname。"""
    if path not in _PROPS:
        import ast
        out: set[str] = set()
        try:
            tree = ast.parse(open(path, encoding="utf-8").read())
        except (OSError, SyntaxError, ValueError):
            tree = None

        def walk(node, prefix=""):
            for c in ast.iter_child_nodes(node):
                if isinstance(c, ast.ClassDef):
                    walk(c, f"{prefix}{c.name}.")
                elif isinstance(c, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    for dec in c.decorator_list:
                        text = ast.unparse(dec)
                        if text.endswith(("property", ".setter", ".deleter")):
                            out.add(f"{prefix}{c.name}")
        if tree is not None:
            walk(tree)
        _PROPS[path] = out
    return _PROPS[path]


def _noise(callee, name: str, raised: bool) -> bool:
    """預設不畫：特殊方法（__bool__、__str__…，保留 __init__、__call__）和屬性讀寫。"""
    if raised:
        return False
    if name.startswith("__") and name.endswith("__") and name not in ("__init__", "__call__"):
        return True
    return callee[1] in _properties(callee[0])


def build(root: str, calls: list, *, hide: list[str], stub_dirs: tuple[str, ...], thread_labels: dict[str, str],
          start_after: str = "", groups: dict[str, str] | None = None, threads_only: list[str] | None = None,
          after: str = "", until: str = "", max_msgs: int = 0, start_at: str = "",
          hide_groups: list[str] | None = None, keep_noise: bool = False) -> Diagram:
    groups = groups or {}
    hide_groups = set(hide_groups or [])
    msgs: list[Msg] = []
    stub_votes: dict[str, list[bool]] = {}
    alias: dict[tuple[str, str], str | None] = {}     # (執行緒, 被隱藏的參與者) → 呼叫它的人：隱藏的元件當透明
    started = not (start_after or start_at)
    for i, rec in enumerate(calls):
        thread, caller, callee = rec[:3]
        raised = len(rec) > 3 and rec[3] is not None and str(rec[3]).startswith("raise:")
        t_rec = rec[4] if len(rec) > 4 else float(i)
        if not started:
            fn = callee[1].split(".")[-1]
            if start_at and fn == start_at:
                started = True               # start_at：這個呼叫本身也畫
            else:
                started = bool(start_after) and fn == start_after
                continue
        dst_raw, name, d_stub = participant(root, callee[0], callee[1], stub_dirs)
        if raised:
            name = rec[3][6:]
            raiser = (caller or ["", ""])[1].split(".")[-1]
            if not keep_noise and name in ("KeyError", "IndexError", "AttributeError") \
                    and raiser.startswith("__") and raiser.endswith("__"):
                continue                     # 查字典、索引沒找到被接住：Python 的慣用寫法，不是設計
        resumed = len(rec) > 3 and rec[3] == "resume"
        src_raw = None
        if caller is not None:
            src_raw, _, s_stub = participant(root, caller[0], caller[1], stub_dirs)
        t = thread_label(thread, thread_labels)
        hidden = lambda who, fn="": (any(h == who or h == f"{who}.{fn}" or (fn and h == fn) for h in hide)
                                     or _group(who, groups) in hide_groups)
        src = src_raw
        while src is not None and hidden(src) and (t, src) in alias:
            src = alias[(t, src)]
        if not raised and (hidden(dst_raw, name) or (not keep_noise and _noise(callee, name, raised))):
            if src != dst_raw:
                alias[(t, dst_raw)] = src
            continue
        dst = _group(dst_raw, groups)
        stub_votes.setdefault(dst, []).append(d_stub)
        if src is not None:
            g = _group(src, groups)
            if caller is not None and src == src_raw:
                stub_votes.setdefault(g, []).append(s_stub)
            src = g
        if src == dst and not (src is None):
            continue
        msgs.append(Msg(t, src, dst, name, i, raised, 0, t_rec, tuple(callee), tuple(caller) if caller else (), resumed))

    if threads_only:
        msgs = [m for m in msgs if m.thread in threads_only]
    def nth_index(spec: str):
        """'名字' 或 '名字#2'（第 2 次）→ 在 msgs 裡的位置。"""
        name, _, n = spec.partition("#")
        hits = [k for k, m in enumerate(msgs) if m.name == name]
        n = int(n or 1)
        return hits[n - 1] if len(hits) >= n else None

    if after:
        first = nth_index(after)
        msgs = msgs[first:] if first is not None else []
    if until:
        last = nth_index(until)
        msgs = msgs[:last + 1] if last is not None else msgs

    per_thread: dict[str, list[Msg]] = {}
    for m in msgs:
        per_thread.setdefault(m.thread, []).append(m)
    items = []
    for seq in per_thread.values():
        items += compress(seq)
    items.sort(key=lambda it: it.i)

    # 照畫的順序編號、截斷
    kept, n, truncated = [], 0, 0
    for it in items:
        size = len(list(_flat(it))) if isinstance(it, Loop) else 1
        if max_msgs and n + size > max_msgs:
            truncated += size
            continue
        for m in (_flat(it) if isinstance(it, Loop) else [it]):
            n += 1
            m.no = n
        kept.append(it)

    order: list[str] = []

    def visit(it):
        for m in (_flat(it) if isinstance(it, Loop) else [it]):
            for p in (m.src, m.dst):
                if p and p not in order:
                    order.append(p)
    for it in kept:
        visit(it)
    threads: dict[str, str] = {}
    for it in kept:
        threads.setdefault(it.thread, PALETTE[len(threads) % len(PALETTE)])
    stub = {p for p, votes in stub_votes.items() if votes and all(votes)
            and not any(w in p.lower() for w in ("替身", "劇本", "stand-in", "script"))}            # 分組名稱自己已經寫了，就不再加「（替身）」
    return Diagram(order, stub, kept, threads, truncated)


def _flat(lp: Loop):
    for b in lp.body:
        if isinstance(b, Loop):
            yield from _flat(b)
        else:
            yield b


def label(m: Msg) -> str:
    return (tx("raises") if m.raised else "") + m.name + (tx("resumed") if m.resumed else "")


def _split(p: str) -> tuple[str, str]:
    """顯示用：(大字的名字, 小字的位置)。"""
    if " " in p:                       # 分組名稱（例如 "Request / Response"）不是路徑，不拆
        return p, ""
    if "." in p.split("/")[-1]:
        mod, _, cls = p.rpartition(".")
        return cls, mod
    if "/" in p:
        return p.split("/")[-1], "/".join(p.split("/")[:-1])
    return p, ""


# ---------- 表格（對話裡用；沒有側邊面板時也能單獨看）----------

def to_table(d: Diagram) -> str:
    L = ["| " + " | ".join(tx("head")) + " |", "|---|---|---|---|---|"]

    def name(p):
        return tx("start_cell") if p is None else _split(p)[0] + (tx("stub") if p in d.stub else "")

    for it in d.items:
        loop = it if isinstance(it, Loop) else None
        for m in (_flat(it) if loop else [it]):
            what = (tx("raises") if m.raised else "") + f"`{m.name}`" + (tx("resumed") if m.resumed else "")
            if loop:
                what += tx("loop").format(n=loop.times)
            L.append(f"| {m.no} | {m.thread} | {name(m.src)} | {name(m.dst)} | {what} |")
    if d.truncated:
        L.append("\n" + tx("more_table").format(n=d.truncated))
    return "\n".join(L) + "\n"


# ---------- Mermaid ----------

def to_mermaid(d: Diagram) -> str:
    ids = {p: f"P{i}" for i, p in enumerate(d.participants)}
    L = ["sequenceDiagram"]
    for p in d.participants:
        head, _ = _split(p)
        L.append(f"    participant {ids[p]} as {head}{tx('stub') if p in d.stub else ''}")
    last_thread = None

    def emit(it, indent="    "):
        if isinstance(it, Loop):
            L.append(f"{indent}loop ×{it.times}")
            for b in it.body:
                emit(b, indent + "    ")
            L.append(f"{indent}end")
        else:
            src = ids[it.src] if it.src else ids[it.dst]
            arrow = "--x" if it.raised else "->>"
            L.append(f"{indent}{src}{arrow}{ids[it.dst]}: {it.no}. {label(it)}")

    for it in d.items:
        if it.thread != last_thread:
            first = ids[(next(_flat(it)) if isinstance(it, Loop) else it).dst]
            L.append(f"    Note over {first}: {tx('thread')}{it.thread}")
            last_thread = it.thread
        emit(it)
    return "\n".join(L) + "\n"


# ---------- SVG ----------

def _w(text: str, size: float) -> float:
    """估字寬：中文約 1 個字級、英數約 0.6。"""
    return sum(size if ord(c) > 0x2E80 else size * 0.6 for c in text)


def to_svg(d: Diagram, title: str) -> str:
    F_MSG, F_HEAD, F_SUB, F_TITLE = 14, 15, 11, 17
    ROW, LEFT, BOXH = 32, 24, 54
    heads = {p: _split(p) for p in d.participants}
    col = {p: max(150, _w(heads[p][0], F_HEAD) + 36, _w(heads[p][1], F_SUB) + 24) for p in d.participants}
    x, cur = {}, LEFT
    for p in d.participants:
        x[p] = cur + col[p] / 2
        cur += col[p]
    rows: list[tuple] = []

    def lay(it, depth):
        if isinstance(it, Loop):
            rows.append(("loop_start", depth, it))
            for b in it.body:
                lay(b, depth + 1)
            rows.append(("loop_end", depth, it))
        else:
            rows.append(("msg", depth, it))

    last = None
    for it in d.items:
        if it.thread != last:
            rows.append(("thread", 0, it.thread))
            last = it.thread
        lay(it, 0)
    if d.truncated:
        rows.append(("more", 0, d.truncated))
    TOP = 70 + BOXH + 24
    width = int(max(cur + LEFT, _w(title, F_TITLE) + 2 * LEFT))
    height = TOP + ROW * (len(rows) + 1)
    S = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
         f'font-family="-apple-system, Segoe UI, Noto Sans TC, sans-serif">',
         '<rect width="100%" height="100%" fill="#ffffff"/>',
         f'<text x="{LEFT}" y="30" font-size="{F_TITLE}" font-weight="600" fill="#111827">{html.escape(title)}</text>']
    lx = LEFT
    for t, color in d.threads.items():
        S.append(f'<rect x="{lx}" y="44" width="12" height="12" rx="2" fill="{color}"/>'
                 f'<text x="{lx + 18}" y="55" font-size="13" fill="#374151">{html.escape(t)}</text>')
        lx += 18 + _w(t, 13) + 28
    box_y = 70
    for p in d.participants:
        stub = p in d.stub
        dash = ' stroke-dasharray="5 3"' if stub else ""
        fill, stroke = ("#fef3c7", "#d97706") if stub else ("#f3f4f6", "#9ca3af")
        S.append(f'<line x1="{x[p]}" y1="{box_y + BOXH}" x2="{x[p]}" y2="{height - 8}" stroke="#d1d5db" stroke-dasharray="3 3"/>')
        S.append(f'<rect x="{x[p] - col[p] / 2 + 6}" y="{box_y}" width="{col[p] - 12}" height="{BOXH}" rx="8" '
                 f'fill="{fill}" stroke="{stroke}"{dash}/>')
        head, sub = heads[p]
        sub = sub + (tx("stub") if stub else "")
        S.append(f'<text x="{x[p]}" y="{box_y + (24 if sub else 32)}" text-anchor="middle" fill="#111827" '
                 f'font-size="{F_HEAD}" font-weight="600">{html.escape(head)}</text>')
        if sub:
            S.append(f'<text x="{x[p]}" y="{box_y + 42}" text-anchor="middle" fill="#6b7280" '
                     f'font-size="{F_SUB}">{html.escape(sub)}</text>')
    y = TOP
    loop_stack: list[tuple[float, Loop]] = []
    for kind, depth, payload in rows:
        y += ROW
        if kind == "thread":
            color = d.threads[payload]
            S.append(f'<rect x="4" y="{y - 19}" width="{width - 8}" height="26" fill="{color}" opacity="0.08"/>'
                     f'<text x="{LEFT}" y="{y}" font-size="14" fill="{color}" font-weight="600">{html.escape(tx("thread") + payload)}</text>')
        elif kind == "more":
            S.append(f'<text x="{LEFT}" y="{y}" font-size="13" fill="#6b7280">{html.escape(tx("more_svg").format(n=payload))}</text>')
        elif kind == "loop_start":
            loop_stack.append((y, payload))
        elif kind == "loop_end":
            y0, lp = loop_stack.pop()
            ms = list(_flat(lp))
            xs = [x[m.dst] for m in ms] + [x[m.src] for m in ms if m.src]
            x0, x1 = min(xs) - 60 + depth * 6, max(xs) + 60 - depth * 6
            S.append(f'<rect x="{x0}" y="{y0 - 18}" width="{x1 - x0}" height="{y - y0 + 2}" fill="none" stroke="#6b7280" rx="6"/>'
                     f'<rect x="{x0}" y="{y0 - 18}" width="52" height="20" fill="#6b7280" rx="4"/>'
                     f'<text x="{x0 + 26}" y="{y0 - 3}" text-anchor="middle" fill="#fff" font-size="13">×{lp.times}</text>')
        else:
            m = payload
            color = d.threads[m.thread]
            if m.src is None or m.src == m.dst:
                xd = x[m.dst]
                S.append(f'<circle cx="{xd}" cy="{y - 5}" r="5" fill="{color}"/>'
                         f'<text x="{xd + 10}" y="{y}" font-size="{F_MSG}" fill="{color}">{m.no}. {html.escape(label(m) + tx("start"))}</text>')
                continue
            xs, xd = x[m.src], x[m.dst]
            sign = 1 if xd > xs else -1
            dash = ' stroke-dasharray="6 4"' if m.raised else ""
            text = f"{m.no}. {label(m)}"
            tcolor = "#b91c1c" if m.raised else "#111827"
            S.append(f'<line x1="{xs}" y1="{y - 5}" x2="{xd - 8 * sign}" y2="{y - 5}" stroke="{color}" stroke-width="2"{dash}/>'
                     f'<polygon points="{xd},{y - 5} {xd - 10 * sign},{y - 10} {xd - 10 * sign},{y}" fill="{color}"/>'
                     f'<text x="{(xs + xd) / 2}" y="{y - 11}" text-anchor="middle" font-size="{F_MSG}" fill="{tcolor}">{html.escape(text)}</text>')
    S.append("</svg>")
    return "\n".join(S) + "\n"


# ---------- 給互動網頁的資料 ----------

def _def_lines(path: str) -> dict[str, tuple[int, int]]:
    import ast
    out: dict[str, tuple[int, int]] = {}
    try:
        tree = ast.parse(open(path, encoding="utf-8").read())
    except (OSError, SyntaxError):
        return out

    def walk(node, prefix=""):
        for c in ast.iter_child_nodes(node):
            if isinstance(c, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                q = f"{prefix}{c.name}"
                out[q] = (c.lineno, c.end_lineno or c.lineno)
                walk(c, q + (".<locals>." if not isinstance(c, ast.ClassDef) else "."))
            else:
                walk(c, prefix)
    walk(tree)
    return out


def to_data(d: Diagram, root: str, notes: dict[str, str], stops: list[dict], groups: dict[str, str] | None = None) -> dict:
    """互動網頁用：參與者、執行緒、攤平的步驟（含迴圈資訊、時間、程式位置、說明、導覽站）。"""
    lines_cache: dict[str, dict[str, int]] = {}
    stop_by_func: dict[tuple, list[int]] = {}
    for k, st in enumerate(stops, 1):
        stop_by_func.setdefault((st["abs"], st["func"]), []).append(k)

    def where(m: Msg):
        if not m.where:
            return None
        f, q = m.where
        if f not in lines_cache:
            lines_cache[f] = _def_lines(f)
        line, end = lines_cache[f].get(q, (None, None))
        return {"file": os.path.relpath(f, root).replace(os.sep, "/"), "line": line, "end": end, "qual": q}

    def note(m: Msg):
        qual = (m.where[1].replace(".<locals>", "") if m.where else "")
        sufs = [TEXT[k]["resumed"] for k in TEXT] if m.resumed else [""]
        for base in (qual, f"{m.dst}.{m.name}", f"{_split(m.dst)[0]}.{m.name}", m.name):
            for suf in sufs:
                if base + suf in notes:
                    return notes[base + suf]
        return ""

    steps = []
    loop_id = 0
    for it in d.items:
        if isinstance(it, Loop):
            loop_id += 1
            body = list(_flat(it))
            for k, m in enumerate(body):
                steps.append(_step(m, where(m), note(m), stop_by_func,
                                   {"id": loop_id, "times": it.times, "k": k, "n": len(body), "t_end": round(it.t_end, 4)}, root))
        else:
            steps.append(_step(it, where(it), note(it), stop_by_func, None, root))
    t0 = min((st["t"] for st in steps), default=0.0)       # 從畫的第一步起算，不含載入模組的時間
    for st in steps:
        st["t"] = round(st["t"] - t0, 4)
        if st["loop"]:
            st["loop"]["t_end"] = round(st["loop"]["t_end"] - t0, 4)
    return {
        "participants": [{"id": p, "head": _split(p)[0], "sub": _split(p)[1], "stub": p in d.stub,
                          "group": _group(p, groups or {})} for p in d.participants],
        "threads": [{"name": t, "color": c} for t, c in d.threads.items()],
        "steps": steps,
    }


def _step(m: Msg, where, note, stop_by_func, loop, root: str = ""):
    st = []
    if m.where:
        st = stop_by_func.get((os.path.normcase(os.path.realpath(m.where[0])), m.where[1]), [])
    frm = None
    if m.caller:
        frm = {"file": (os.path.relpath(m.caller[0], root) if root else m.caller[0]).replace(os.sep, "/"), "qual": m.caller[1].replace(".<locals>", ""),
               "line": m.caller[2] if len(m.caller) > 2 else None}
    return {"no": m.no, "thread": m.thread, "src": m.src, "dst": m.dst, "name": m.name, "raised": m.raised, "resumed": m.resumed,
            "t": round(m.t, 4), "i": m.i, "where": where, "from": frm, "note": note, "stops": st, "loop": loop}
