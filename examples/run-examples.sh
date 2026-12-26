#!/bin/sh
# Runs the README examples on generated inputs and prints what they produce.
# Usage: sh examples/run-examples.sh [path/to/bav]   (output: examples/out/)
set -e
cd "$(dirname "$0")/.."
BAV=$(cd "$(dirname "${1:-./bav}")" && pwd)/$(basename "${1:-./bav}")
python3 examples/make-input.py
cd examples/out
sum() { cksum "$1" | awk '{print $1, $2}'; }

echo "== info"
"$BAV" -i tone.wav 2>&1 | sed 's/^/  /' || true
echo "== 32-bit float copy, then back to 16-bit"
"$BAV" -y -i tone.wav -c:a pcm_f32le tone-f32.wav
"$BAV" -y -i tone-f32.wav -c:a pcm_s16le tone-back.wav
cmp tone.wav tone-back.wav && echo "  s16 -> f32 -> s16 is lossless"
echo "== fades, a gain change and a 48 kHz mono mixdown"
"$BAV" -y -i tone.wav -af "afade=t=in:d=0.5,volume=-3dB,afade=t=out:st=2:d=1" -ar 48000 -ac 1 mix.wav
echo "  mix.wav: $(sum mix.wav)"
echo "== trim 1 s starting at 0.5 s"
"$BAV" -y -ss 0.5 -t 1 -i tone.wav cut.wav
echo "  cut.wav: $(sum cut.wav)"
echo "== FLAC round trip"
"$BAV" -y -i tone.wav tone.flac
"$BAV" -y -i tone.flac tone-flac.wav
cmp tone.wav tone-flac.wav && echo "  WAV -> FLAC -> WAV is lossless ($(wc -c < tone.flac | tr -d ' ') bytes of FLAC)"
echo "== levels"
"$BAV" -i tone.wav -af volumedetect -f null - 2>&1 | grep -E "mean_volume|max_volume" | sed 's/^/  /'
echo "== Y4M: crop the left half, flip it, halve it"
"$BAV" -y -i bars.y4m -vf "crop=160:180:0:0,hflip,scale=80:90" small.y4m
echo "  small.y4m: $(head -c 60 small.y4m | head -1), $(sum small.y4m)"
