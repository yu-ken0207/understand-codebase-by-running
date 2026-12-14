"""Run a script and record which of the requested lines execute, in order.

Usage (spawned by tour.py, with the project's own Python):
    python _trace_runner.py <targets.json> <result.json> <script> [args...]

targets.json: {"<abs file>": [line, ...], ...,
               "__calls__": {"roots": ["<abs dir>", ...], "skip": ["<abs dir>", ...]}}   # 選填：記呼叫順序
result.json:  {"hits": [[file, line], ...]  # first hit of each target, in order
               "counts": {"file:line": n}, "exit": "ok" | "<exception repr>"}
"""
from __future__ import annotations

import dis
import json
import os
import runpy
import sys
import threading
import time


def norm(p):
    """比對用的路徑：完整路徑，Windows 上不分大小寫。"""
    return os.path.normcase(os.path.realpath(p))


_QUAL = {}


def qualname(frame):
    """函式的完整名稱（Class.method）。Python 3.11 起有 co_qualname；更舊的版本從 self／cls 找出真正定義這個方法的類別。"""
    code = frame.f_code
    q = getattr(code, "co_qualname", None)
    if q:
        return q
    if code in _QUAL:
        return _QUAL[code]
    name = code.co_name
    owner = None
    try:
        loc = frame.f_locals
        obj = loc.get("self", loc.get("cls"))
    except Exception:  # noqa: BLE001
        obj = None
    if obj is not None:
        cls = obj if isinstance(obj, type) else type(obj)
        for c in getattr(cls, "__mro__", ()):
            f = c.__dict__.get(name)
            for cand in (f, getattr(f, "__func__", None), getattr(f, "fget", None), getattr(f, "fset", None)):
                if getattr(cand, "__code__", None) is code:
                    owner = c
                    break
            if owner is not None:
                break
    if owner is not None:
        q = f"{owner.__qualname__}.{name}"
    else:
        back = frame.f_back                 # 巢狀函式：定義它的外層函式通常就是呼叫它的那層
        q = f"{qualname(back)}.<locals>.{name}" if back is not None and code in back.f_code.co_consts else name
    _QUAL[code] = q
    return q


def main():
    targets_path, result_path, script = sys.argv[1], sys.argv[2], sys.argv[3]
    with open(targets_path, encoding="utf-8") as fh:
        raw = json.load(fh)
    calls_cfg = raw.pop("__calls__", None)
    targets = {norm(f): set(lines) for f, lines in raw.items()}
    hits, counts = [], {}
    t0 = time.perf_counter()
    calls: list = []                      # [thread, caller(file, qualname), callee(file, qualname)]
    roots = tuple(norm(r) + os.sep for r in (calls_cfg or {}).get("roots", []))
    skips = tuple(norm(r) + os.sep for r in (calls_cfg or {}).get("skip", []))
    in_scope: dict[str, bool] = {}

    def scoped(filename: str) -> bool:
        v = in_scope.get(filename)
        if v is None and not os.path.isabs(filename):     # <frozen ...>、<string> 不是專案的檔
            v = in_scope[filename] = False
        if v is None:
            f = norm(filename)
            v = in_scope[filename] = bool(roots) and f.startswith(roots) and not f.startswith(skips)
        return v

    main_file = norm(script)

    def importing(frame) -> bool:
        """這個呼叫發生在載入模組的途中（不是劇本真的在跑）。"""
        f = frame
        while f is not None:
            if f.f_code.co_name == "<module>":
                return norm(f.f_code.co_filename) != main_file   # 到了劇本本身就不是載入中
            f = f.f_back
        return False

    first_resume: dict = {}
    GEN_FLAGS = 0x20 | 0x80 | 0x200        # CO_GENERATOR | CO_COROUTINE | CO_ASYNC_GENERATOR

    def is_first_entry(frame) -> bool:
        """協程第一次進入時停在第一個 RESUME；之後每次 await 回來的 call 事件位置都比它後面。"""
        code = frame.f_code
        off = first_resume.get(code)
        if off is None:
            off = first_resume[code] = next((i.offset for i in dis.get_instructions(code) if i.opname == "RESUME"), -1)
        if off < 0:                          # Python 3.10 以前沒有 RESUME：還沒開始跑的產生器 f_lasti 是 -1
            return frame.f_lasti < 0
        return frame.f_lasti <= off

    def record_call(frame):
        code = frame.f_code
        resumed = bool(code.co_flags & GEN_FLAGS) and not is_first_entry(frame)
        if resumed and not code.co_flags & 0x20:      # 非同步協程每次 await 回來都有 call 事件：不記
            return
        # 一般產生器（例如 httpx 的認證流程）被 next()/send() 叫醒是設計的一部分：記成「繼續」
        if code.co_name.startswith("<") or not scoped(code.co_filename) or importing(frame):
            return
        back = frame.f_back
        while back is not None and (back.f_code.co_name.startswith("<") and back.f_code.co_name != "<module>"
                                    or not scoped(back.f_code.co_filename)):
            back = back.f_back
        caller = None if back is None else [back.f_code.co_filename, qualname(back), back.f_lineno]
        calls.append([threading.current_thread().name, caller, [code.co_filename, qualname(frame)],
                      "resume" if resumed else None, time.perf_counter() - t0])
        if resumed:
            pending_resume[id(frame)] = len(calls) - 1     # 如果接下來是 GeneratorExit（產生器被關掉），這筆不算

    pending_exc: dict[int, str] = {}       # frame id → 正在往外丟的例外類別（還沒在這層被接住）
    pending_resume: dict[int, int] = {}    # frame id → 剛記下的「繼續」在 calls 裡的位置

    def scoped_caller(frame):
        back = frame.f_back
        while back is not None and (back.f_code.co_name.startswith("<") and back.f_code.co_name != "<module>"
                                    or not scoped(back.f_code.co_filename)):
            back = back.f_back
        return back

    def local(frame, event, arg):
        if calls_cfg is not None:
            if event == "exception":
                if arg[0] is GeneratorExit and id(frame) in pending_resume:          # 被關掉，不是被叫醒做事
                    calls[pending_resume.pop(id(frame))] = None
                if arg[0] not in (StopIteration, StopAsyncIteration, GeneratorExit):   # 協程、產生器正常結束
                    pending_exc[id(frame)] = arg[0].__name__
            elif event == "line":
                pending_exc.pop(id(frame), None)          # 有下一行 = 在這層被接住了
                pending_resume.pop(id(frame), None)
            elif event == "return":
                exc = pending_exc.pop(id(frame), None)
                code = frame.f_code
                if exc and not code.co_name.startswith("<") and scoped(code.co_filename) and not importing(frame):
                    back = scoped_caller(frame)
                    if back is not None:
                        calls.append([threading.current_thread().name, [code.co_filename, qualname(frame)],
                                      [back.f_code.co_filename, qualname(back)], f"raise:{exc}",
                                      time.perf_counter() - t0])
        if event == "line":
            f = norm(frame.f_code.co_filename)
            if frame.f_lineno in targets.get(f, ()):
                key = f"{f}:{frame.f_lineno}"
                if key not in counts:
                    hits.append([f, frame.f_lineno])
                counts[key] = counts.get(key, 0) + 1
        return local

    def tracer(frame, event, arg):
        if calls_cfg is not None and event == "call":
            record_call(frame)
            if scoped(frame.f_code.co_filename):
                return local
        if norm(frame.f_code.co_filename) in targets:
            return local
        return None

    sys.argv = [script, *sys.argv[4:]]
    sys.path.insert(0, os.path.dirname(os.path.abspath(script)))
    status = "ok"
    sys.settrace(tracer)
    threading.settrace(tracer)
    try:
        runpy.run_path(script, run_name="__main__")
    except SystemExit as e:
        status = "ok" if e.code in (0, None) else f"SystemExit({e.code})"
    except BaseException as e:  # report, don't hide
        status = repr(e)
    finally:
        sys.settrace(None)
        threading.settrace(None)
        with open(result_path, "w", encoding="utf-8") as fh:
            json.dump({"hits": hits, "counts": counts, "exit": status, "calls": [c for c in calls if c is not None]}, fh)


if __name__ == "__main__":
    main()
