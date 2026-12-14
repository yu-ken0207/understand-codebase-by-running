"""Turn the frames saved by record.js into an mp4: lay them out on real time at a fixed frame rate, and keep only the first
second of the cut_start..cut_end window (waiting for the debugger to start).
usage: python3 demo/cut.py <recording dir> <out.mp4> [--fps 30] [--keep 1.0]"""
import argparse
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("rec", type=Path)
ap.add_argument("out", type=Path)
ap.add_argument("--fps", type=int, default=30)
ap.add_argument("--keep", type=float, default=1.0, help="seconds to keep of the waiting part")
ap.add_argument("--ffmpeg", default=shutil.which("ffmpeg") or "ffmpeg")
a = ap.parse_args()

idx = json.loads((a.rec / "index.json").read_text())
frames = sorted(idx["frames"], key=lambda f: f["t"])
marks = {m["name"]: m["t"] for m in idx["marks"]}
t0, t1 = frames[0]["t"], marks.get("end", frames[-1]["t"])
skip = []
if "cut_start" in marks and "cut_end" in marks:
    skip.append((marks["cut_start"] + a.keep, marks["cut_end"]))

# output timeline: real time minus the cut windows
times, t = [], t0
step = 1.0 / a.fps
while t <= t1:
    jumped = False
    for s0, s1 in skip:
        if s0 <= t < s1:
            t = s1; jumped = True
    if not jumped:
        times.append(t)
        t += step

tmp = Path(tempfile.mkdtemp(prefix="cut-"))
j = 0
for k, t in enumerate(times):
    while j + 1 < len(frames) and frames[j + 1]["t"] <= t:
        j += 1
    os.link(a.rec / "frames" / frames[j]["file"], tmp / f"{k:06d}.jpg")
subprocess.run([a.ffmpeg, "-y", "-loglevel", "error", "-framerate", str(a.fps), "-i", str(tmp / "%06d.jpg"),
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "slow", "-movflags", "+faststart", str(a.out)], check=True)
shutil.rmtree(tmp)
print(f"{a.out}: {len(times) / a.fps:.1f} s (recorded {t1 - t0:.1f} s, cut {sum(s1 - s0 for s0, s1 in skip):.1f} s)")
