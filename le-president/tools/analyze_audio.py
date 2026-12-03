#!/usr/bin/env python3
"""Voice-over analysis for lip-sync: per-frame mouth-open envelope (0..1) at a given fps.
usage: analyze_audio.py voice.wav out.json [fps]"""
import sys, json, subprocess, numpy as np
src, out = sys.argv[1], sys.argv[2]
fps = int(sys.argv[3]) if len(sys.argv) > 3 else 30
raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', src, '-ac', '1', '-ar', '16000', '-f', 's16le', '-'], capture_output=True).stdout
x = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
# band-limit to speech formants (300-3000 Hz) with a crude FFT mask per frame
hop = 16000 // fps
n = len(x) // hop
env = np.zeros(n, np.float32)
for i in range(n):
    seg = x[i*hop:(i+1)*hop]
    sp = np.abs(np.fft.rfft(seg * np.hanning(len(seg))))
    f = np.fft.rfftfreq(len(seg), 1/16000)
    env[i] = np.sqrt(np.mean(sp[(f > 300) & (f < 3000)]**2))
env = env / (np.percentile(env, 95) + 1e-9)
env = np.clip((env - 0.12) / 0.88, 0, 1)
# light smoothing (attack fast, release slower)
sm = np.zeros_like(env); v = 0
for i, e in enumerate(env):
    v = e if e > v else v*0.6 + e*0.4
    sm[i] = v
json.dump({'fps': fps, 'mouth': [round(float(v), 3) for v in sm]}, open(out, 'w'))
print('frames', n)
