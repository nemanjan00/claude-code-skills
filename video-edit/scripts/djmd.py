#!/usr/bin/env python3
"""Read DJI per-frame telemetry (djmd track, seen with dvtm_O4P.proto).

usage: djmd.py CLIP.MP4 [START END] [--step N]   (seconds; CSV on stdout)
Field numbers were found by inspection: check them on other cameras.
"""
import argparse, math, os, struct, subprocess, sys


def varint(b, i):
    r = s = 0
    while True:
        c = b[i]; i += 1
        r |= (c & 127) << s; s += 7
        if c < 128:
            return r, i


def parse(b):
    out, i = [], 0
    while i < len(b):
        k, i = varint(b, i)
        f, w = k >> 3, k & 7
        if w == 0:
            v, i = varint(b, i)
        elif w == 5:
            v = struct.unpack('<f', b[i:i + 4])[0]; i += 4
        elif w == 1:
            v = struct.unpack('<d', b[i:i + 8])[0]; i += 8
        elif w == 2:
            n, i = varint(b, i)
            v = b[i:i + n]; i += n
        else:
            raise ValueError('wire type %d' % w)
        out.append((f, v))
    return out


def get(msg, *path):
    for key in path:
        msg = next(v for f, v in parse(msg) if f == key)
    return msg


def scalar(cam, field):
    try:
        return parse(get(cam, field))[0][1]
    except (StopIteration, IndexError):
        return ''


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument('clip'); a.add_argument('start', nargs='?', type=float); a.add_argument('end', nargs='?', type=float)
    a.add_argument('--step', type=int, default=3)
    o = a.parse_args()
    streams = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=index,codec_tag_string', '-of', 'csv=p=0', o.clip],
                             capture_output=True, text=True, check=True).stdout.split()
    idx = next((s.split(',')[0] for s in streams if 'djmd' in s), None)
    if idx is None:
        sys.exit('no djmd track')
    cmd = ['ffprobe', '-v', 'error', '-select_streams', idx, '-show_entries', 'packet=pts_time,pos,size', '-of', 'csv=p=0']
    if o.start is not None and o.end is not None:
        cmd += ['-read_intervals', '%g%%%g' % (o.start, o.end)]
    packets = subprocess.run(cmd + [o.clip], capture_output=True, text=True, check=True).stdout.split()
    print('time,iso,shutter,white_balance_k,turn_deg_s')
    fd, last = os.open(o.clip, os.O_RDONLY), None
    for line in packets[::o.step]:
        t, size, pos = line.strip(',').split(',')[:3]
        t = float(t)
        try:
            frame = get(os.pread(fd, int(size), int(pos)), 3)
            cam = get(frame, 2)
            q = [v for _, v in parse(get(frame, 3, 2, 3))]
        except (StopIteration, ValueError, IndexError, struct.error):
            continue
        if len(q) != 4:
            continue
        rate = ''
        if last and t > last[0]:
            dot = min(1.0, abs(sum(x * y for x, y in zip(q, last[1]))))
            rate = '%.1f' % (math.degrees(2 * math.acos(dot)) / (t - last[0]))
        last = (t, q)
        print('%.3f,%s,%s,%s,%s' % (t, scalar(cam, 2), scalar(cam, 3), scalar(cam, 6), rate))


if __name__ == '__main__':
    main()
