#!/usr/bin/env python3
"""Find the onboard original of goggle (DVR) recordings.

usage: find_original.py DVR_DIR ONBOARD_DIR [ONBOARD_DIR ...]

Matches the embedded creation time (within 20 s) and the duration (within 1.5 s).
A duration match alone is listed as weak: it is usually a coincidence.
Also prints the first and last file counter per folder and day, because a counter
without a gap means that camera did not record in between.
"""
import json, os, re, subprocess, sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime


def probe(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=width,height:format=duration:format_tags=creation_time", "-of", "json", path],
        capture_output=True, text=True).stdout
    try:
        d = json.loads(out)
        t = d["format"].get("tags", {}).get("creation_time")
        t = datetime.fromisoformat(t.replace("Z", "+00:00")) if t else None
        return path, d["streams"][0]["width"], float(d["format"]["duration"]), t
    except (ValueError, KeyError, IndexError):
        return None


def scan(folder):
    files = [os.path.join(r, f) for r, _, fs in os.walk(folder) for f in fs
             if f.lower().endswith((".mp4", ".mov"))]
    with ThreadPoolExecutor(4) as pool:
        return [p for p in pool.map(probe, sorted(files)) if p]


if len(sys.argv) < 3:
    sys.exit(__doc__)
dvr = scan(sys.argv[1])
onboard = [p for d in sys.argv[2:] for p in scan(d)]
for path, _, dur, t in dvr:
    near = [o for o in onboard if abs(o[2] - dur) < 1.5]
    sure = [o for o in near if t and o[3] and abs((o[3] - t).total_seconds()) < 20]
    if sure:
        print(f"MATCH {os.path.basename(path)} {dur:.1f}s -> " + ", ".join(o[0] for o in sure))
    else:
        print(f"none  {os.path.basename(path)} {dur:.1f}s {t} (weak, duration only: {len(near)})")
days = defaultdict(list)
for path, *_ in onboard:
    m = re.match(r"DJI_(\d{8})\d{6}_(\d{4})_", os.path.basename(path))
    if m:
        days[os.path.dirname(path), m[1]].append(int(m[2]))
for (folder, day), n in sorted(days.items()):
    print(f"counter {folder} {day}: {min(n):04d}-{max(n):04d}")
