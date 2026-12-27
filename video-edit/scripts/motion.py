#!/usr/bin/env python3
"""Find abrupt camera swings and near-hovers in a cut (needs numpy, opencv, ffmpeg).

usage: motion.py VIDEO [CUTS]     CUTS: comma separated cut times in seconds
Run it on the low-res draft. Limits were tuned on FPV footage; open water reads slower than it is.
"""
import subprocess, sys
import cv2
import numpy as np

W, H, FPS = 320, 180, 15
SWING, ROLL, SLOW = 0.6, 60, 0.08   # screen widths/s, degrees/s, screen widths/s

raw = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', sys.argv[1], '-vf', f'fps={FPS},scale={W}:{H},format=gray',
                      '-f', 'rawvideo', '-'], capture_output=True, check=True).stdout
F = np.frombuffer(raw, np.uint8).reshape(-1, H, W)
t = np.arange(len(F)) / FPS
cuts = [0.0] + sorted(float(c) for c in sys.argv[2].split(',') if c) if len(sys.argv) > 2 else [0.0]
cuts = sorted(set(cuts))
pan, roll, speed = np.zeros(len(F)), np.zeros(len(F)), np.full(len(F), np.nan)
for i in range(1, len(F)):
    p = cv2.goodFeaturesToTrack(F[i - 1], 160, .01, 6)
    if p is not None and len(p) >= 12:
        q, ok, _ = cv2.calcOpticalFlowPyrLK(F[i - 1], F[i], p, None, winSize=(21, 21), maxLevel=4)
        ok = ok[:, 0] == 1
        m = cv2.estimateAffinePartial2D(p[ok], q[ok], ransacReprojThreshold=2)[0] if ok.sum() >= 10 else None
        if m is not None:
            pan[i] = (m @ [W / 2, H / 2, 1])[0] / W * FPS - FPS / 2
            roll[i] = np.degrees(np.arctan2(m[1, 0], m[0, 0])) * FPS
    if i % 5 == 0:
        f = cv2.calcOpticalFlowFarneback(cv2.resize(F[i - 1], (240, 135)), cv2.resize(F[i], (240, 135)), None, .5, 3, 15, 2, 5, 1.2, 0)
        speed[i] = np.percentile(np.hypot(*f[60:].reshape(-1, 2).T), 75) * FPS / 240
for c in cuts[1:]:
    near = abs(t - c) < .27
    pan[near] = roll[near] = 0
    speed[near] = np.nan
k = np.ones(3) / 3
score = np.maximum(abs(np.convolve(pan, k, 'same')) / SWING, abs(np.convolve(roll, k, 'same')) / ROLL)
clock = lambda s: '%d:%04.1f' % (s // 60, s % 60)
i = 0
while i < len(score):
    if score[i] > 1:
        j = i
        while j < len(score) and score[j:j + 8].max() > 1:
            j += 1
        print('swing %s  x%.1f' % (clock(t[i + int(score[i:j].argmax())]), score[i:j].max()))
        i = j
    i += 1
for a, b in zip(cuts, cuts[1:] + [t[-1]]):
    idx = [(t[n], speed[n]) for n in range(len(F)) if a <= t[n] < b and not np.isnan(speed[n])]
    if len(idx) < 9:
        continue
    v = np.convolve([s for _, s in idx], np.ones(9) / 9, 'valid')
    if v.min() < SLOW:
        print('slow  %s  %.2f (3 s average, shot from %s)' % (clock(idx[int(v.argmin())][0]), v.min(), clock(a)))
