#!/usr/bin/env python3
"""Cut vertical 1080x1920 Shorts from finished 16:9 films.

usage: shorts.py sheet LIST.json SHEET.png     one frame per shot with the centre crop drawn in
       shorts.py render LIST.json OUT_DIR [N ...]   render all, or only the given numbers

LIST.json: [{"file": "film.mp4", "hook": "Text for the first 3 s",
             "shots": [[start, end, x], ...]}, ...]
Shots are consecutive ranges of the film in seconds. x is the centre of the crop as a
fraction of the width (default 0.5). Finished files are skipped, so a failed batch can
simply be run again. Env: FONT=path, JOBS=2.
"""
import json, os, subprocess, sys, tempfile, textwrap
from concurrent.futures import ThreadPoolExecutor

FONT = os.environ.get("FONT", "/usr/share/fonts/noto/NotoSans-Black.ttf")
JOBS = int(os.environ.get("JOBS", "2"))


def wrap(text, width=16):
    """Fewest lines, evenly filled, never split inside a word."""
    lines = lambda k: textwrap.wrap(text, k, break_long_words=False)
    best = len(lines(width))
    return next(l for l in map(lines, range(4, width + 1)) if len(l) <= best)


def size(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height", "-of", "csv=p=0", path], capture_output=True, text=True).stdout
    return [int(v) for v in out.split()[0].split(",")[:2]]


def render(job):
    n, item, out = job
    target = os.path.join(out, f"{n:03d}.mp4")
    if os.path.exists(target):
        return f"{n} have"
    try:
        w, h = size(item["file"])
    except (IndexError, ValueError):
        return f"{n} FAILED cannot read {item['file']}"
    cw = h * 9 // 16 // 2 * 2
    shots = [(s + [0.5])[:3] for s in item["shots"]]
    start, end = shots[0][0], shots[-1][1]
    pos = [int(max(0, min(w - cw, x * w - cw / 2))) // 2 * 2 for _, _, x in shots]
    expr = "".join(f"if(lt(t,{q - start - .008:.3f}),{p}," for (_, q, _), p in zip(shots[:-1], pos))
    vf = f"crop={cw}:{h}:'{expr}{pos[-1]}{')' * (len(shots) - 1)}':0,scale=1080:1920:flags=lanczos,format=yuv420p"
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        for i, line in enumerate(wrap(item["hook"]) if item.get("hook") else []):
            name = os.path.join(tmp, f"{i}.txt")
            with open(name, "w") as f:
                f.write(line)
            vf += (f",drawtext=fontfile={FONT}:textfile={name}:expansion=none:fontsize=92:fontcolor=white:"
                   f"borderw=8:bordercolor=black:x=(w-tw)/2:y={330 + i * 112}:enable='lt(t,3)'")
        d = end - start
        r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-hwaccel", "cuda", "-ss", f"{start:.3f}",
                            "-t", f"{d:.3f}", "-i", item["file"], "-vf", vf,
                            "-af", f"afade=t=in:d=0.04,afade=t=out:st={d - .5:.3f}:d=0.5",
                            "-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", "20", "-b:v", "18M",
                            "-maxrate", "30M", "-bufsize", "36M", "-c:a", "aac", "-b:a", "256k",
                            "-movflags", "+faststart", "-f", "mp4", target + ".part"], capture_output=True, text=True)
    if r.returncode:
        return f"{n} FAILED {r.stderr[:200]}"
    os.rename(target + ".part", target)
    return f"{n} ok"


def sheet(items, target):
    jobs = [(f"{n}.{k}", i["file"], (s[0] + s[1]) / 2) for n, i in enumerate(items) for k, s in enumerate(i["shots"])]
    with tempfile.TemporaryDirectory() as tmp:
        def grab(a):
            k, (label, path, t) = a
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", path, "-frames:v", "1",
                            "-vf", "scale=320:180,drawbox=x=109:y=0:w=101:h=180:color=yellow@0.8:t=1,"
                            f"drawtext=text='{label}':fontsize=20:fontcolor=yellow:box=1:boxcolor=black",
                            "-pix_fmt", "yuvj420p", f"{tmp}/{k:04d}.jpg"])
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(grab, enumerate(jobs)))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{tmp}/%04d.jpg", "-vf", f"tile=9x{-(-len(jobs) // 9)}",
                        "-frames:v", "1", "-update", "1", target])


if len(sys.argv) < 4 or sys.argv[1] not in ("sheet", "render"):
    sys.exit(__doc__)
data = json.load(open(sys.argv[2]))
if sys.argv[1] == "sheet":
    sheet(data, sys.argv[3])
else:
    os.makedirs(sys.argv[3], exist_ok=True)
    todo = [int(a) for a in sys.argv[4:]] or range(len(data))
    with ThreadPoolExecutor(JOBS) as pool:
        results = [print(r, flush=True) or r for r in pool.map(render, [(n, data[n], sys.argv[3]) for n in todo])]
    bad = [r.split()[0] for r in results if "FAILED" in r]
    print(f"{len(results) - len(bad)} fine, failed: {bad or 'none'}")
