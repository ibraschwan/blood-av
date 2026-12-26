#!/usr/bin/env python3
"""Black-box tests: run ffmpeg and bav with the same arguments and compare the decoded output.

Usage: python3 tests/test_av.py [path/to/bav] [--ffmpeg PATH] [--keep DIR]
Needs ffmpeg (tested against 9.0.2). Standard library only.

Most cases must match ffmpeg sample for sample (bit for bit). Resampling and scaling are
different algorithms by design; those cases must stay above a stated SNR/PSNR floor.
"""
import argparse
import math
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import wavio as w  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("bav", nargs="?", default=os.path.join(os.path.dirname(HERE), "bav"))
ap.add_argument("--ffmpeg", default="ffmpeg")
ap.add_argument("--keep")
args = ap.parse_args()
BAV = os.path.abspath(args.bav)
FF = args.ffmpeg
tmp = args.keep or tempfile.mkdtemp(prefix="bav-test-")
os.makedirs(tmp, exist_ok=True)
fails = []
passed = 0
notes = []


def p(*xs):
    return os.path.join(tmp, *xs)


def run(argv, check=True):
    r = subprocess.run(argv, capture_output=True)
    if check and r.returncode != 0:
        raise RuntimeError(f"{' '.join(argv)} -> {r.returncode}\n{r.stderr.decode(errors='replace')[-800:]}")
    return r


def both(inp, opts, ext, pre=()):
    """Runs ffmpeg and bav; returns the two output paths."""
    a, b = p("ff." + ext), p("bav." + ext)
    run([FF, "-v", "error", "-y", *pre, "-i", inp, *opts, a])
    run([BAV, "-y", *pre, "-i", inp, *opts, b])
    return a, b


def ok(name, cond, detail=""):
    global passed
    if cond:
        passed += 1
    else:
        fails.append(f"{name}: {detail}")


def first_diff(x, y):
    for k, (u, v) in enumerate(zip(x, y)):
        if u != v and not (u != u and v != v):
            return k
    return min(len(x), len(y))


def ulps(a, b):
    import struct as st
    ia = st.unpack("<q", st.pack("<d", a))[0]
    ib = st.unpack("<q", st.pack("<d", b))[0]
    return abs(ia - ib)


def near_wav(name, inp, opts, max_abs):
    """f64 output within `max_abs` of ffmpeg's (libm and fused multiply-add differences)."""
    a, b = both(inp, opts, "wav")
    fa, fb = w.read_wav(a), w.read_wav(b)
    xa, xb = w.decode(*fa[:2], fa[4]), w.decode(*fb[:2], fb[4])
    worst = max((abs(u - v) for u, v in zip(xa, xb)), default=0)
    nd = sum(1 for u, v in zip(xa, xb) if u != v)
    notes.append(f"{name}: {nd} of {len(xa)} samples differ, by at most {worst:.2g}")
    ok(name, len(xa) == len(xb) and worst <= max_abs, f"{nd} differ, worst {worst:.3g}")


def same_wav(name, inp, opts, pre=()):
    a, b = both(inp, opts, "wav", pre)
    fa, fb = w.read_wav(a), w.read_wav(b)
    if fa[:4] != fb[:4]:
        ok(name, False, f"format {fa[:4]} vs {fb[:4]}")
        return
    if fa[4] == fb[4]:
        ok(name, True)
        return
    xa, xb = w.decode(*fa[:2], fa[4]), w.decode(*fb[:2], fb[4])
    k = first_diff(xa, xb)
    nd = sum(1 for u, v in zip(xa, xb) if u != v) + abs(len(xa) - len(xb))
    ok(name, False, f"{nd} of {len(xa)} samples differ (lengths {len(xa)}/{len(xb)}); first at {k}: ffmpeg {xa[k] if k < len(xa) else '-'} bav {xb[k] if k < len(xb) else '-'}")


# ---- inputs ----------------------------------------------------------------------------
N = 10001
SRC = {}
for fmt in w.FORMATS:
    for ch in (1, 2, 3):
        path = p(f"in_{fmt}_{ch}.wav")
        w.write_wav(path, fmt, ch, 44100, w.noise(fmt, N * ch, seed=sum(map(ord, fmt)) * 10 + ch))
        SRC[(fmt, ch)] = path
w.write_wav(p("f32_8k.wav"), "f32", 2, 8000, w.noise("f32", 3001 * 2, 7))
w.write_wav(p("f32_48k_long.wav"), "f32", 2, 48000, w.noise("f32", 48000 * 2 * 2 + 37, 8))
w.write_wav(p("sine.wav"), "f32", 2, 44100, w.sine(44100, 2, 44100))
w.write_wav(p("sine16.wav"), "s16", 2, 44100, [int(round(v * 32767)) for v in w.sine(44100, 2, 44100)])

CODECS = {"u8": "pcm_u8", "s16": "pcm_s16le", "s24": "pcm_s24le", "s32": "pcm_s32le", "f32": "pcm_f32le", "f64": "pcm_f64le"}

# ---- 1. every sample-format conversion --------------------------------------------------
for src in w.FORMATS:
    for dst, codec in CODECS.items():
        same_wav(f"convert {src}->{dst}", SRC[(src, 2)], ["-c:a", codec])
for ch in (1, 3):
    for src in ("f32", "f64", "s16"):
        same_wav(f"convert {src}->s16 {ch}ch", SRC[(src, ch)], ["-c:a", "pcm_s16le"])
same_wav("f32->s16 8 kHz (512-frame packets)", p("f32_8k.wav"), ["-c:a", "pcm_s16le"])
same_wav("f32->s16 48 kHz long", p("f32_48k_long.wav"), ["-c:a", "pcm_s16le"])
same_wav("default codec is pcm_s16le", SRC[("f64", 2)], [])

# ---- 2. trimming -------------------------------------------------------------------------
for ss, t in [("0.1", "0.05"), ("0.0123", "0.0071"), ("0.1134", "0.0001"), ("00:00:00.05", "100ms"), ("0.01", "5")]:
    for src in ("s16", "f32"):
        same_wav(f"input -ss {ss} -t {t} {src}->s16", SRC[(src, 2)], ["-c:a", "pcm_s16le"], pre=["-ss", ss, "-t", t])
        same_wav(f"output -ss {ss} -t {t} {src}->s16", SRC[(src, 2)], ["-ss", ss, "-t", t, "-c:a", "pcm_s16le"])
same_wav("input -ss 1.5 (48 kHz, f32->s16)", p("f32_48k_long.wav"), ["-c:a", "pcm_s16le"], pre=["-ss", "1.5"])
same_wav("-ss past the end", SRC[("s16", 2)], ["-c:a", "pcm_s16le"], pre=["-ss", "5"])

# ---- 3. volume ---------------------------------------------------------------------------
for v in ["0.5", "1.7", "6dB", "-3.5dB", "volume=0.25", "2:precision=fixed", "0.3:precision=double", "1"]:
    for src in ("s16", "f32", "u8", "s32", "f64"):
        for dst in ("s16", "f32"):
            same_wav(f"volume={v} {src}->{dst}", SRC[(src, 2)], ["-af", f"volume={v}", "-c:a", CODECS[dst]])

# ---- 4. afade ----------------------------------------------------------------------------
fades = ["afade=t=in:d=0.05", "afade=t=out:st=0.15:d=0.05", "afade=t=in:ss=100:ns=2000", "afade=t=out:ss=9000:ns=1000",
         "afade=t=in:d=0.05:curve=qsin", "afade=t=in:d=0.1:curve=hsin", "afade=t=out:st=0.1:d=0.1:curve=exp",
         "afade=t=in:d=0.08:curve=log", "afade=t=in:d=0.08:curve=ipar", "afade=t=in:d=0.08:curve=cub",
         "afade=t=in:d=0.08:curve=squ", "afade=t=in:d=0.08:curve=cbr", "afade=t=in:d=0.08:curve=par",
         "afade=t=in:d=0.08:curve=esin", "afade=t=in:d=0.08:curve=iqsin", "afade=t=in:d=0.08:curve=ihsin"]
EXACT_F64 = ("curve" not in f or any(c in f for c in ("=tri", "=qua", "=cub", "=squ", "=par", "=ipar")) for f in fades)
for f, exact64 in zip(fades, EXACT_F64):
    for src, dst in (("s16", "s16"), ("f32", "f32"), ("f64", "f64"), ("s32", "s32"), ("u8", "s16"), ("u8", "f32")):
        if src == "f64" and not exact64:
            near_wav(f"{f} f64->f64 (within 1e-15)", SRC[(src, 2)], ["-af", f, "-c:a", "pcm_f64le"], 1e-15)
        else:
            same_wav(f"{f} {src}->{dst}", SRC[(src, 2)], ["-af", f, "-c:a", CODECS[dst]])
same_wav("volume then afade", SRC[("s16", 2)], ["-af", "volume=0.8,afade=t=in:d=0.05", "-c:a", "pcm_s16le"])
same_wav("afade then volume", SRC[("s16", 2)], ["-af", "afade=t=in:d=0.05,volume=0.8", "-c:a", "pcm_s16le"])
same_wav("afade with input -ss", SRC[("f32", 2)], ["-af", "afade=t=in:d=0.02", "-c:a", "pcm_f32le"], pre=["-ss", "0.05"])

# ---- 5. channel remix --------------------------------------------------------------------
for src in ("s16", "u8", "s32", "f32", "f64"):
    for dst in ("s16", "s32", "f32", "u8"):
        same_wav(f"-ac 1 {src}->{dst}", SRC[(src, 2)], ["-ac", "1", "-c:a", CODECS[dst]])
        same_wav(f"-ac 2 {src}->{dst}", SRC[(src, 1)], ["-ac", "2", "-c:a", CODECS[dst]])

# ---- 6. volumedetect ---------------------------------------------------------------------
def vd_lines(argv):
    r = run(argv)
    out = []
    for line in r.stderr.decode().splitlines():
        if "volumedetect" in line and ("n_samples" in line or "_volume" in line or "histogram" in line):
            out.append(line.split("] ", 1)[1])
    # ffmpeg logs an empty report ("n_samples: 0") for a filter graph it configures and drops
    while len(out) > 1 and out[0] == "n_samples: 0":
        out.pop(0)
    return out


for src in ("s16", "f32", "u8"):
    a = vd_lines([FF, "-hide_banner", "-nostats", "-i", SRC[(src, 2)], "-af", "volumedetect", "-f", "null", "-"])
    b = vd_lines([BAV, "-i", SRC[(src, 2)], "-af", "volumedetect", "-f", "null", "-"])
    ok(f"volumedetect {src}", a == b and len(a) >= 3, f"ffmpeg {a} bav {b}")
a = vd_lines([FF, "-hide_banner", "-nostats", "-i", p("sine16.wav"), "-af", "volume=0.1,volumedetect", "-f", "null", "-"])
b = vd_lines([BAV, "-i", p("sine16.wav"), "-af", "volume=0.1,volumedetect", "-f", "null", "-"])
ok("volumedetect after volume", a == b and len(a) >= 3, f"ffmpeg {a} bav {b}")

# ---- 7. FLAC -----------------------------------------------------------------------------
for src in ("s16", "s24", "f32", "u8"):
    for ch in (1, 2):
        ff_flac = p(f"ff_{src}_{ch}.flac")
        run([FF, "-v", "error", "-y", "-i", SRC[(src, ch)], ff_flac])
        # decoding ffmpeg's FLAC
        same_wav(f"decode FLAC ({src}, {ch}ch) -> s16", ff_flac, ["-c:a", "pcm_s16le"])
        same_wav(f"decode FLAC ({src}, {ch}ch) -> s32", ff_flac, ["-c:a", "pcm_s32le"])
        # bav's FLAC must decode (with ffmpeg) to what ffmpeg's FLAC decodes to
        bv = p(f"bav_{src}_{ch}.flac")
        run([BAV, "-y", "-i", SRC[(src, ch)], bv])
        run([FF, "-v", "error", "-y", "-i", ff_flac, "-c:a", "pcm_s32le", p("d1.wav")])
        run([FF, "-v", "error", "-y", "-i", bv, "-c:a", "pcm_s32le", p("d2.wav")])
        ok(f"encode FLAC ({src}, {ch}ch) decodes like ffmpeg's", w.read_wav(p("d1.wav"))[4] == w.read_wav(p("d2.wav"))[4])
        r = run(["ffprobe", "-v", "error", "-show_entries", "stream=sample_fmt,bits_per_raw_sample", "-of", "csv=p=0", bv], check=False)
        r2 = run(["ffprobe", "-v", "error", "-show_entries", "stream=sample_fmt,bits_per_raw_sample", "-of", "csv=p=0", ff_flac], check=False)
        ok(f"FLAC ({src}, {ch}ch) sample format", r.stdout == r2.stdout, f"{r.stdout} vs {r2.stdout}")
run([BAV, "-y", "-i", SRC[("s16", 2)], "-sample_fmt", "s32", p("w24.flac")])
run([FF, "-v", "error", "-y", "-i", SRC[("s16", 2)], "-sample_fmt", "s32", p("f24.flac")])
run([FF, "-v", "error", "-y", "-i", p("w24.flac"), "-c:a", "pcm_s32le", p("d1.wav")])
run([FF, "-v", "error", "-y", "-i", p("f24.flac"), "-c:a", "pcm_s32le", p("d2.wav")])
ok("FLAC -sample_fmt s32", w.read_wav(p("d1.wav"))[4] == w.read_wav(p("d2.wav"))[4])
same_wav("FLAC round trip through bav", p("bav_s16_2.flac"), ["-c:a", "pcm_s16le"])

# ---- 8. raw and null outputs --------------------------------------------------------------
for f in ("s16le", "f32le", "u8", "s24le", "s32le", "f64le"):
    a, b = p("ff.raw"), p("bav.raw")
    run([FF, "-v", "error", "-y", "-i", SRC[("f32", 2)], "-f", f, a])
    run([BAV, "-y", "-i", SRC[("f32", 2)], "-f", f, b])
    ok(f"raw -f {f}", open(a, "rb").read() == open(b, "rb").read())
r = run([BAV, "-i", SRC[("s16", 2)], "-f", "null", "-"])
ok("-f null", r.returncode == 0)
r = subprocess.run([BAV, "-i", SRC[("s16", 2)], "-f", "s16le", "-"], capture_output=True)
ok("stdout output", r.stdout == open(SRC[("s16", 2)], "rb").read()[44:], f"{len(r.stdout)} bytes")

# ---- 9. resampling (different filter design: SNR floor, same length) ---------------------
def ideal_snr(xs, rate, ch, edge):
    """SNR of `xs` against the exact sines the input was made of, ignoring `edge` frames at each end."""
    ref = w.sine(len(xs) // ch, ch, rate)
    a, b = edge * ch, len(xs) - edge * ch
    return w.snr_db(ref[a:b], xs[a:b])


for src, rate in [("sine.wav", 48000), ("sine.wav", 22050), ("sine.wav", 8000), ("sine.wav", 96000), ("sine.wav", 32000)]:
    a, b = both(p(src), ["-ar", str(rate), "-c:a", "pcm_f32le"], "wav")
    fa, fb = w.read_wav(a), w.read_wav(b)
    xa, xb = w.decode(*fa[:2], fa[4]), w.decode(*fb[:2], fb[4])
    qa, qb = ideal_snr(xa, rate, 2, 200), ideal_snr(xb, rate, 2, 200)
    notes.append(f"resample 44100->{rate}: SNR against the ideal sine: ffmpeg {qa:.1f} dB, bav {qb:.1f} dB; bav vs ffmpeg {w.snr_db(xa, xb):.1f} dB")
    ok(f"resample -> {rate} length", len(xa) == len(xb), f"{len(xa)} vs {len(xb)}")
    ok(f"resample -> {rate} quality within 3 dB of ffmpeg's (or above 100 dB)", qb >= min(qa - 3, 100), f"ffmpeg {qa:.1f} dB, bav {qb:.1f} dB")
a, b = both(p("sine.wav"), ["-ar", "48000", "-ac", "1", "-c:a", "pcm_f32le"], "wav")
xa, xb = [w.decode(*f[:2], f[4]) for f in (w.read_wav(a), w.read_wav(b))]
s = w.snr_db(xa, xb)
notes.append(f"resample+downmix 44100->48000 mono: bav vs ffmpeg {s:.1f} dB")
ok("resample + downmix length and similarity", len(xa) == len(xb) and s >= 60, f"{len(xa)}/{len(xb)} {s:.1f} dB")

# ---- 10. Y4M video ------------------------------------------------------------------------
for tag in ("420jpeg", "444", "422", "mono"):
    src = p(f"v_{tag}.y4m")
    w.write_y4m(src, 64, 48, 3, seed=len(tag), tag=tag)
    for vf in ("hflip", "vflip", "crop=32:24:8:6", "crop=33:25:5:3", "crop=20:16", "hflip,vflip,crop=40:30:2:2"):
        if tag == "mono" and vf.startswith("crop=33"):
            continue
        a, b = p("ff.y4m"), p("bav.y4m")
        run([FF, "-v", "error", "-y", "-i", src, "-vf", vf, "-f", "yuv4mpegpipe", "-strict", "-1", a])
        run([BAV, "-y", "-i", src, "-vf", vf, b])
        ha, fa = w.read_y4m(a)
        hb, fb = w.read_y4m(b)
        dims = lambda h: [t for t in h if t[0] in "WH"]
        ok(f"y4m {tag} {vf}", fa == fb and dims(ha) == dims(hb), f"{dims(ha)} vs {dims(hb)}, {len(fa)}/{len(fb)} frames")
src = p("v_420jpeg.y4m")
run([FF, "-v", "error", "-y", "-i", src, "-frames:v", "2", "-f", "yuv4mpegpipe", p("ff.y4m")])
run([BAV, "-y", "-i", src, "-frames:v", "2", p("bav.y4m")])
ok("y4m -frames:v 2", w.read_y4m(p("ff.y4m"))[1] == w.read_y4m(p("bav.y4m"))[1])
run([FF, "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=160x120:d=0.2:r=25,format=yuv420p", "-f", "yuv4mpegpipe", p("ts.y4m")])
for flags, floor in (("bilinear", 30), ("neighbor", 25)):
    for size in ("80:60", "320:240", "123:77"):
        a, b = p("ff.y4m"), p("bav.y4m")
        run([FF, "-v", "error", "-y", "-i", p("ts.y4m"), "-vf", f"scale={size}:flags={flags}", "-f", "yuv4mpegpipe", a])
        run([BAV, "-y", "-i", p("ts.y4m"), "-vf", f"scale={size}:flags={flags}", b])
        fa, fb = w.read_y4m(a)[1], w.read_y4m(b)[1]
        se = sum((x - y) ** 2 for u, v in zip(fa, fb) for x, y in zip(u, v))
        n = sum(len(u) for u in fa)
        psnr = math.inf if se == 0 else 10 * math.log10(255 * 255 * n / se)
        notes.append(f"scale={size}:flags={flags}: PSNR vs ffmpeg {psnr:.1f} dB")
        ok(f"scale {size} {flags} PSNR >= {floor}", len(fa) == len(fb) and psnr >= floor, f"{psnr:.1f} dB")

# ---- 11. info and errors ----------------------------------------------------------------
for path in (SRC[("s16", 2)], SRC[("f32", 2)], SRC[("s24", 1)], p("ff_s16_2.flac"), p("ff_s24_2.flac")):
    a = run([FF, "-hide_banner", "-i", path], check=False).stderr.decode().splitlines()
    b = run([BAV, "-i", path], check=False)
    keep = lambda ls: [l for l in ls if l.startswith(("Input #", "  Duration", "  Stream", "At least"))]
    ok(f"info {os.path.basename(path)}", keep(a) == keep(b.stderr.decode().splitlines()) and b.returncode == 1,
       f"\n  ffmpeg {keep(a)}\n  bav    {keep(b.stderr.decode().splitlines())}")
r = run([BAV, "-i", p("missing.wav"), p("x.wav")], check=False)
ok("missing input fails", r.returncode != 0 and b"missing.wav" in r.stderr)
open(p("exists.wav"), "wb").write(b"x")
r = run([BAV, "-i", SRC[("s16", 2)], p("exists.wav")], check=False)
ok("refuses to overwrite without -y", r.returncode != 0 and open(p("exists.wav"), "rb").read() == b"x")
r = run([BAV, "-i", SRC[("s16", 2)], "-af", "aecho", p("y.wav")], check=False)
ok("unsupported filter fails", r.returncode != 0 and b"aecho" in r.stderr)
r = run([BAV, "-frobnicate", "1"], check=False)
ok("unknown option fails", r.returncode != 0)
r = run([BAV, "-i", SRC[("s16", 3)], "-ac", "1", p("z.wav")], check=False)
ok("unsupported remix fails", r.returncode != 0)
open(p("bad.wav"), "wb").write(b"RIFF\x00\x00\x00\x00WAVEjunk")
r = run([BAV, "-y", "-i", p("bad.wav"), p("z.wav")], check=False)
ok("malformed WAV fails", r.returncode != 0)

for n in notes:
    print("note:", n)
print(f"{passed} passed, {len(fails)} failed")
for f in fails:
    print("FAIL", f)
if not args.keep:
    shutil.rmtree(tmp, ignore_errors=True)
sys.exit(1 if fails else 0)
