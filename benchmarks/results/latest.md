# blood-av benchmark results

Inputs: 1 h of 44.1 kHz stereo audio (16-bit WAV, 32-bit float WAV, FLAC made by ffmpeg) and 20 s of 1280×720 4:2:0 Y4M video (600 frames), all from `benchmarks/generate-data`. Every tool reads the same file from the page cache (a warm-up run comes first) and writes to the same disk. The order of the tools rotates every round. `ok` means the output was checked against ffmpeg's: byte-identical audio payload or video frames, except resampling (frame count only; quality is tested separately), scaling (picture size only) and FLAC encoding (same sample count and STREAMINFO MD5, i.e. the same decoded audio).

ffmpeg 9's command line runs demuxing, decoding, filtering, encoding and muxing in separate threads, but each audio filter and codec here works on one stream in order. bav splits the file into chunks and processes them on every core; `bav (1 thread)` (BLOOD_THREADS=1) shows the per-core cost. Median CPU is user + system time of the whole process. The machine was shared with other work; the load average below was taken at the end.


## Environment

- **date_utc**: 2026-12-26T07:17:02Z
- **load_average_1_5_15min**: 6.73 6.58 6.38
- **os**: Darwin 27.0.0 arm64
- **python**: 3.9.6
- **blood**: blood 0.0.23 (#d1b78d0b, store vintage #ce5d0f30)
- **cpu**: Apple M5
- **cores**: 10
- **ram_bytes**: 34359738368
- **ffmpeg**: ffmpeg version 9.0.2 Copyright (c) 2000-2026 the FFmpeg developers
- **cpu_layout**: 4
- **bav_build**: blood build --release --opt 3 --lto full (Blood 0.0.23)

## Results


#### s16 → f32 WAV — s16.wav (635 MB)

| tool | median wall | min–max wall | median CPU | peak RSS | vs fastest | status |
|---|---:|---:|---:|---:|---:|---|
| ffmpeg | 500.0 ms | 460.1 ms–854.0 ms | 1.32 s | 19.2 MB | 1.74× | ok |
| bav (all cores) | 288.0 ms | 245.8 ms–410.6 ms | 1.28 s | 154.2 MB | 1.00× | ok |
| bav (1 thread) | 796.3 ms | 706.6 ms–899.9 ms | 733.4 ms | 23.9 MB | 2.77× | ok |

#### f32 → s16 WAV (dither-free, ffmpeg's NEON rounding) — f32.wav (1,270 MB)

| tool | median wall | min–max wall | median CPU | peak RSS | vs fastest | status |
|---|---:|---:|---:|---:|---:|---|
| ffmpeg | 354.1 ms | 313.7 ms–494.7 ms | 963.5 ms | 20.5 MB | 1.26× | ok |
| bav (all cores) | 281.2 ms | 240.2 ms–362.3 ms | 1.45 s | 90.5 MB | 1.00× | ok |
| bav (1 thread) | 891.4 ms | 852.1 ms–1.05 s | 842.1 ms | 13.5 MB | 3.17× | ok |

#### volume=0.5 — s16.wav (635 MB)

| tool | median wall | min–max wall | median CPU | peak RSS | vs fastest | status |
|---|---:|---:|---:|---:|---:|---|
| ffmpeg | 460.6 ms | 404.9 ms–692.7 ms | 1.17 s | 17.3 MB | 1.50× | ok |
| bav (all cores) | 307.9 ms | 287.3 ms–404.6 ms | 1.86 s | 112.6 MB | 1.00× | ok |
| bav (1 thread) | 1.22 s | 1.05 s–1.54 s | 1.14 s | 18.2 MB | 3.95× | ok |

#### afade in 5 s + out 10 s — s16.wav (635 MB)

| tool | median wall | min–max wall | median CPU | peak RSS | vs fastest | status |
|---|---:|---:|---:|---:|---:|---|
| ffmpeg | 351.0 ms | 284.3 ms–504.4 ms | 894.0 ms | 17.1 MB | 1.00× | ok |
| bav (all cores) | 375.7 ms | 171.2 ms–494.4 ms | 846.1 ms | 112.0 MB | 1.07× | ok |
| bav (1 thread) | 530.4 ms | 474.2 ms–737.9 ms | 477.1 ms | 17.7 MB | 1.51× | ok |

#### stereo → mono (-ac 1) — s16.wav (635 MB)

| tool | median wall | min–max wall | median CPU | peak RSS | vs fastest | status |
|---|---:|---:|---:|---:|---:|---|
| ffmpeg | 410.1 ms | 387.0 ms–1.37 s | 1.12 s | 17.1 MB | 2.76× | ok |
| bav (all cores) | 148.6 ms | 139.3 ms–1.18 s | 934.1 ms | 130.5 MB | 1.00× | ok |
| bav (1 thread) | 559.8 ms | 518.0 ms–632.4 ms | 539.0 ms | 14.0 MB | 3.77× | ok |

#### 44.1 → 48 kHz (-ar 48000) — s16.wav (635 MB)

| tool | median wall | min–max wall | median CPU | peak RSS | vs fastest | status |
|---|---:|---:|---:|---:|---:|---|
| ffmpeg | 1.26 s | 1.21 s–1.56 s | 2.03 s | 17.3 MB | 2.56× | ok |
| bav (all cores) | 491.1 ms | 477.6 ms–617.6 ms | 3.28 s | 94.7 MB | 1.00× | ok |
| bav (1 thread) | 2.56 s | 2.48 s–2.79 s | 2.54 s | 15.9 MB | 5.22× | ok |

#### FLAC → WAV — s16.flac (318 MB)

| tool | median wall | min–max wall | median CPU | peak RSS | vs fastest | status |
|---|---:|---:|---:|---:|---:|---|
| ffmpeg | 646.6 ms | 605.0 ms–679.4 ms | 4.40 s | 17.5 MB | 1.47× | ok |
| bav (all cores) | 440.7 ms | 414.4 ms–559.2 ms | 2.41 s | 125.5 MB | 1.00× | ok |
| bav (1 thread) | 1.86 s | 1.81 s–2.73 s | 1.80 s | 24.6 MB | 4.21× | ok |

#### FLAC → 48 kHz WAV — s16.flac (318 MB)

| tool | median wall | min–max wall | median CPU | peak RSS | vs fastest | status |
|---|---:|---:|---:|---:|---:|---|
| ffmpeg | 1.34 s | 1.31 s–1.41 s | 5.51 s | 17.8 MB | 1.67× | ok |
| bav (all cores) | 799.0 ms | 774.2 ms–900.1 ms | 5.11 s | 807.2 MB | 1.00× | ok |
| bav (1 thread) | 3.99 s | 3.84 s–4.07 s | 3.94 s | 644.2 MB | 4.99× | ok |

#### WAV → FLAC — s16.wav (635 MB)

| tool | median wall | min–max wall | median CPU | peak RSS | vs fastest | status |
|---|---:|---:|---:|---:|---:|---|
| ffmpeg | 3.75 s | 3.68 s–3.79 s | 4.45 s | 24.2 MB | 2.30× | ok |
| bav (all cores) | 1.63 s | 1.58 s–1.68 s | 5.65 s | 481.8 MB | 1.00× | ok |
| bav (1 thread) | 4.47 s | 4.38 s–4.65 s | 4.44 s | 292.0 MB | 2.74× | ok |

#### volumedetect, -f null — s16.wav (635 MB)

| tool | median wall | min–max wall | median CPU | peak RSS | vs fastest | status |
|---|---:|---:|---:|---:|---:|---|
| ffmpeg | 334.8 ms | 303.1 ms–388.2 ms | 925.0 ms | 17.2 MB | 3.06× | ok |
| bav (all cores) | 109.5 ms | 103.0 ms–117.2 ms | 722.3 ms | 70.9 MB | 1.00× | ok |
| bav (1 thread) | 410.3 ms | 400.9 ms–425.4 ms | 407.4 ms | 11.6 MB | 3.75× | ok |

#### Y4M crop=640:360:0:0 — v720.y4m (829 MB)

| tool | median wall | min–max wall | median CPU | peak RSS | vs fastest | status |
|---|---:|---:|---:|---:|---:|---|
| ffmpeg | 74.1 ms | 70.0 ms–290.9 ms | 107.0 ms | 53.0 MB | 1.12× | ok |
| bav (all cores) | 65.9 ms | 58.0 ms–127.0 ms | 292.6 ms | 146.0 MB | 1.00× | ok |
| bav (1 thread) | 91.4 ms | 78.8 ms–320.9 ms | 81.4 ms | 18.4 MB | 1.39× | ok |

#### Y4M hflip — v720.y4m (829 MB)

| tool | median wall | min–max wall | median CPU | peak RSS | vs fastest | status |
|---|---:|---:|---:|---:|---:|---|
| ffmpeg | 180.5 ms | 131.3 ms–193.5 ms | 566.2 ms | 73.5 MB | 1.00× | ok |
| bav (all cores) | 232.0 ms | 165.7 ms–247.2 ms | 464.5 ms | 161.9 MB | 1.29× | ok |
| bav (1 thread) | 181.5 ms | 161.7 ms–228.7 ms | 158.3 ms | 18.4 MB | 1.01× | ok |

#### Y4M scale=640:360 (bilinear) — v720.y4m (829 MB)

| tool | median wall | min–max wall | median CPU | peak RSS | vs fastest | status |
|---|---:|---:|---:|---:|---:|---|
| ffmpeg | 111.7 ms | 110.5 ms–181.3 ms | 438.4 ms | 57.9 MB | 1.25× | ok |
| bav (all cores) | 89.2 ms | 85.0 ms–142.7 ms | 548.5 ms | 188.7 MB | 1.00× | ok |
| bav (1 thread) | 250.6 ms | 233.6 ms–306.8 ms | 241.6 ms | 21.8 MB | 2.81× | ok |
