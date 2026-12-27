#!/usr/bin/env python3
"""Musical accents and loudness of a track. usage: accents.py TRACK [MIN_STRENGTH]   (needs numpy, ffmpeg)"""
import subprocess, sys
import numpy as np

SR, HOP, N = 22050, 110, 1024
floor = float(sys.argv[2]) if len(sys.argv) > 2 else 1.5
raw = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', sys.argv[1], '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'],
                     capture_output=True, check=True).stdout
x = np.frombuffer(raw, np.float32)
win = np.lib.stride_tricks.sliding_window_view(x, N)[::HOP] * np.hanning(N)
spec = np.log1p(20 * np.abs(np.fft.rfft(win, axis=1)))
flux = np.convolve(np.maximum(0, np.diff(spec, axis=0, prepend=spec[:1])).sum(1), np.ones(7) / 7, 'same')
t = np.arange(len(flux)) * HOP / SR + N / 2 / SR
w, i = int(1.5 * SR / HOP), np.arange(len(flux))
c = np.r_[0, np.cumsum(flux)]
lo, hi = np.maximum(i - w, 0), np.minimum(i + w, len(flux))
mean = (c[hi] - c[lo]) / (hi - lo)
z = (flux - mean) / (mean + 0.05 * flux.max())
print('duration %.2f' % (len(x) / SR))
print('loudness dB/2s', *('%d' % (10 * np.log10(np.mean(x[k:k + 2 * SR] ** 2) + 1e-9)) for k in range(0, len(x), 2 * SR)))
for k in range(20, len(z) - 20):
    if z[k] > floor and z[k] == z[k - 20:k + 20].max():
        print('%.2f %.1f' % (t[k], z[k]))
