"""Tiny WAV/Y4M helpers for the tests and benchmarks (Python standard library only)."""
import array
import math
import random
import struct

FORMATS = {  # name: (format tag, bits)
    "u8": (1, 8), "s16": (1, 16), "s24": (1, 24), "s32": (1, 32), "f32": (3, 32), "f64": (3, 64),
}


def encode(fmt, samples):
    """Little-endian bytes of interleaved `samples` (ints, or floats for f32/f64)."""
    if fmt == "u8":
        return bytes(samples)
    if fmt == "s16":
        return array.array("h", samples).tobytes()
    if fmt == "s32":
        return array.array("i", samples).tobytes()
    if fmt == "s24":
        out = bytearray()
        for v in samples:
            out += (v & 0xFFFFFF).to_bytes(3, "little")
        return bytes(out)
    if fmt == "f32":
        return array.array("f", samples).tobytes()
    return array.array("d", samples).tobytes()


def write_wav(path, fmt, ch, rate, samples):
    tag, bits = FORMATS[fmt]
    raw = encode(fmt, samples)
    align = ch * bits // 8
    hdr = b"RIFF" + struct.pack("<I", 36 + len(raw)) + b"WAVEfmt " + struct.pack(
        "<IHHIIHH", 16, tag, ch, rate, rate * align, align, bits) + b"data" + struct.pack("<I", len(raw))
    with open(path, "wb") as f:
        f.write(hdr + raw)


def read_wav(path):
    """(tag, bits, channels, rate, data bytes)."""
    b = open(path, "rb").read()
    if b[:4] != b"RIFF" or b[8:12] != b"WAVE":
        raise ValueError(f"{path}: not a WAV file")
    at, fmt = 12, None
    while at + 8 <= len(b):
        cid = b[at:at + 4]
        size = struct.unpack("<I", b[at + 4:at + 8])[0]
        body = b[at + 8:at + 8 + size]
        if cid == b"fmt ":
            tag, ch, rate, _, _, bits = struct.unpack("<HHIIHH", body[:16])
            if tag == 0xFFFE:
                tag = struct.unpack("<H", body[24:26])[0]
            fmt = (tag, bits, ch, rate)
        elif cid == b"data":
            if size in (0, 0xFFFFFFFF):
                body = b[at + 8:]
            return fmt + (body,)
        at += 8 + size + (size & 1)
    raise ValueError(f"{path}: no data chunk")


def decode(tag, bits, data):
    if tag == 3:
        return list(array.array("f" if bits == 32 else "d", data))
    if bits == 8:
        return list(data)
    if bits == 16:
        return list(array.array("h", data))
    if bits == 32:
        return list(array.array("i", data))
    out = []
    for k in range(0, len(data) - 2, 3):
        v = data[k] | (data[k + 1] << 8) | (data[k + 2] << 16)
        out.append(v - (1 << 24) if v >= 1 << 23 else v)
    return out


def noise(fmt, n, seed, scale=0.45):
    """Random samples with the format's extremes sprinkled in."""
    r = random.Random(seed)
    if fmt in ("f32", "f64"):
        xs = [r.gauss(0.0, scale) for _ in range(n)]
        for k, v in enumerate([1.0, -1.0, 1.5, -1.5, 0.5, -0.5, 0.999999, -0.999999, 1e-9, 0.0, -0.0, 3.0517578125e-05, -1.52587890625e-05]):
            if k * 7 < n:
                xs[k * 7] = v
        if fmt == "f32":
            xs = list(array.array("f", xs))
        return xs
    lo, hi = {"u8": (0, 255), "s16": (-32768, 32767), "s24": (-8388608, 8388607), "s32": (-2147483648, 2147483647)}[fmt]
    xs = [r.randint(lo, hi) for _ in range(n)]
    for k, v in enumerate([lo, hi, 0, lo + 1, hi - 1]):
        if k * 5 < n:
            xs[k * 5] = v
    return xs


def sine(n, ch, rate, freq=997.0, amp=0.5):
    xs = []
    for i in range(n):
        for c in range(ch):
            xs.append(amp * math.sin(2 * math.pi * freq * (c + 1) * i / rate))
    return xs


def snr_db(ref, got):
    """Signal-to-difference ratio in dB."""
    num = sum(x * x for x in ref)
    den = sum((x - y) ** 2 for x, y in zip(ref, got))
    if den == 0:
        return math.inf
    return 10 * math.log10(num / den) if num > 0 else -math.inf


def write_y4m(path, w, h, frames, seed, tag="420jpeg"):
    r = random.Random(seed)
    cw, chh = ((w + 1) // 2, (h + 1) // 2) if tag.startswith("420") else ((w + 1) // 2, h) if tag == "422" else (w, h)
    planes = 1 if tag == "mono" else 3
    with open(path, "wb") as f:
        f.write(f"YUV4MPEG2 W{w} H{h} F25:1 Ip A1:1 C{tag}\n".encode())
        for _ in range(frames):
            f.write(b"FRAME\n")
            f.write(bytes(r.randrange(256) for _ in range(w * h)))
            for _ in range(planes - 1):
                f.write(bytes(r.randrange(256) for _ in range(cw * chh)))


def read_y4m(path):
    """(header tokens, list of frame bytes)."""
    b = open(path, "rb").read()
    nl = b.index(b"\n")
    toks = b[:nl].decode().split()
    w = int([t for t in toks if t[0] == "W"][0][1:])
    h = int([t for t in toks if t[0] == "H"][0][1:])
    c = ([t[1:] for t in toks if t[0] == "C"] or ["420jpeg"])[0]
    cw, chh = ((w + 1) // 2, (h + 1) // 2) if c.startswith("420") else ((w + 1) // 2, h) if c == "422" else (w, h)
    fb = w * h + (0 if c == "mono" else 2 * cw * chh)
    frames, at = [], nl + 1
    while at < len(b):
        e = b.index(b"\n", at)
        frames.append(b[e + 1:e + 1 + fb])
        at = e + 1 + fb
    return toks, frames
