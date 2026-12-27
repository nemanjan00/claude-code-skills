#!/usr/bin/env python3
"""Bake slope/offset/power/saturation followed by a .cube LUT into one cube (needs numpy).

usage: bake_lut.py IN.cube OUT.cube --slope 1.02 1.02 1.02 --offset -.01 -.01 -.01 --power 1 1 1 --sat 1.15 [--wb KELVIN]
--wb: white balance the camera recorded; adds a partial shift toward --target (default 5600 K).
"""
import argparse
import numpy as np

a = argparse.ArgumentParser(description=__doc__)
a.add_argument('src'); a.add_argument('dst')
for name, default in (('slope', 1.0), ('offset', 0.0), ('power', 1.0)):
    a.add_argument('--' + name, nargs=3, type=float, default=[default] * 3)
a.add_argument('--sat', type=float, default=1.0); a.add_argument('--wb', type=float); a.add_argument('--target', type=float, default=5600)
a.add_argument('--size', type=int, default=33)
o = a.parse_args()

rows = [l.split() for l in open(o.src) if l.strip() and (l.lstrip()[0].isdigit() or l.lstrip()[0] in '-.')]
lut = np.array(rows, float); n = round(len(lut) ** (1 / 3)); lut = lut.reshape(n, n, n, 3)
offset = np.array(o.offset)
if o.wb:  # 0.00034 log units per mired, 70 % strength: tuned by eye on D-Log M
    d = np.clip(1e6 / o.wb - 1e6 / o.target, -40, 60) * 0.00034 * 0.7
    offset = offset + [d, 0, -d]

ax = np.linspace(0, 1, o.size)
b, g, r = np.meshgrid(ax, ax, ax, indexing='ij')
v = np.clip(np.stack([r, g, b], -1) * o.slope + offset, 0, 1) ** np.array(o.power)
y = (v @ [0.2126, 0.7152, 0.0722])[..., None]
v = np.clip(y + (v - y) * o.sat, 0, 1)
p = v * (n - 1); i = np.minimum(p.astype(int), n - 2); f = p - i
out = np.zeros_like(v)
for dr in (0, 1):
    for dg in (0, 1):
        for db in (0, 1):
            w = np.prod(np.where([dr, dg, db], f, 1 - f), -1)[..., None]
            out += w * lut[i[..., 2] + db, i[..., 1] + dg, i[..., 0] + dr]
np.savetxt(o.dst, out.reshape(-1, 3), fmt='%.6f', header='LUT_3D_SIZE %d' % o.size, comments='')
