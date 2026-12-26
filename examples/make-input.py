#!/usr/bin/env python3
"""Writes examples/out/tone.wav (3 s, 44.1 kHz stereo 16-bit, two tones) and
examples/out/bars.y4m (10 frames of 320x180 4:2:0 colour bars). Standard library only."""
import math
import os
import struct

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)

rate, secs = 44100, 3
frames = []
for i in range(rate * secs):
    t = i / rate
    env = min(1.0, t * 4) * min(1.0, (secs - t) * 4)
    left = 0.5 * env * math.sin(2 * math.pi * 440 * t)
    right = 0.4 * env * math.sin(2 * math.pi * 660 * t)
    frames.append(struct.pack("<hh", round(left * 32767), round(right * 32767)))
data = b"".join(frames)
with open(os.path.join(OUT, "tone.wav"), "wb") as f:
    f.write(b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVEfmt " +
            struct.pack("<IHHIIHH", 16, 1, 2, rate, rate * 4, 4, 16) + b"data" + struct.pack("<I", len(data)) + data)

w, h = 320, 180
bars = [(235, 128, 128), (210, 16, 146), (170, 166, 16), (145, 54, 34), (106, 202, 222), (81, 90, 240), (41, 240, 110), (16, 128, 128)]
with open(os.path.join(OUT, "bars.y4m"), "wb") as f:
    f.write(f"YUV4MPEG2 W{w} H{h} F25:1 Ip A1:1 C420jpeg\n".encode())
    for n in range(10):
        y = bytes(bars[((x + n * 8) * 8 // w) % 8][0] for x in range(w)) * h
        u = bytes(bars[((2 * x + n * 8) * 8 // w) % 8][1] for x in range(w // 2)) * (h // 2)
        v = bytes(bars[((2 * x + n * 8) * 8 // w) % 8][2] for x in range(w // 2)) * (h // 2)
        f.write(b"FRAME\n" + y + u + v)
