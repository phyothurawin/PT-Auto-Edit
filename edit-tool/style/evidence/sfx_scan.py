"""Find sound-effect hits in a finished edit (v2).

Ideas: speech has almost no energy below 70 Hz -> sub booms/impacts show there in the mix.
Voice is centred -> the side channel (L-R) holds most stereo SFX and music; short HF transients there are
clicks/typing, 150-700 ms broadband bursts are whooshes, steadily rising HF energy is a riser.
Usage: python sfx_scan.py <dir> <n>
"""
import json, sys
from pathlib import Path
import numpy as np

SR, HOP, WIN = 32000, 160, 1024
TPS = 254_016_000_000
d, n = Path(sys.argv[1]), sys.argv[2]
x = np.fromfile(d / f"e{n}.raw", dtype=np.float32).reshape(-1, 2)
mid, side = (x[:, 0] + x[:, 1]) / 2, (x[:, 0] - x[:, 1]) / 2
stereo = np.abs(side).max() > 1e-4
cuts = [float(c) for c in (d / f"e{n}.cuts.txt").read_text().split()]
wf = d / f"e{n}.words.json"
words = [(w["start"] / TPS, w["end"] / TPS, w["text"]) for w in json.loads(wf.read_text(encoding="utf-8"))["words"]] if wf.exists() else []


def stft(sig):
    pad = np.pad(sig, (WIN // 2, WIN // 2))
    m = (len(pad) - WIN) // HOP
    out = np.empty((m, WIN // 2 + 1), np.float32)
    w = np.hanning(WIN).astype(np.float32)
    for a in range(0, m, 4096):
        b = min(m, a + 4096)
        idx = np.arange(WIN)[None, :] + HOP * np.arange(a, b)[:, None]
        out[a:b] = np.abs(np.fft.rfft(pad[idx] * w, axis=1))
    return out


F = np.fft.rfftfreq(WIN, 1 / SR)
db = lambda v: 10 * np.log10(np.maximum(v, 1e-12))
Smid = stft(mid)
sub = db((Smid[:, F < 70] ** 2).sum(1))
hf_src = stft(side) if stereo else Smid
hf = db((hf_src[:, F >= 3500] ** 2).sum(1))
flux_src = hf_src[:, F >= 2000]
flux = np.r_[0, np.maximum(np.diff(db(flux_src ** 2 + 1e-12), axis=0), 0).mean(1)]
t_of = lambda i: i * HOP / SR


def peaks(env, rise_db, gap, min_level):
    """Onsets where env jumps rise_db over the 100 ms median before, above min_level."""
    out, i, k = [], 20, 20
    while i < len(env) - 1:
        bg = np.median(env[i - k:i])
        if env[i] - bg > rise_db and env[i] > min_level:
            j = i + int(np.argmax(env[i:i + 16]))
            p = env[j]
            t = j
            while t < len(env) - 1 and env[t] > p - 12 and t - j < 800:
                t += 1
            out.append((i, j, t, p, env[i] - bg))
            i = t + gap
        else:
            i += 1
    return out


ev = []
sub_floor = np.percentile(sub, 50)
for i, j, t, p, r in peaks(sub, 14, 20, sub_floor + 10):
    ev.append((t_of(i), "BOOM", t_of(t) - t_of(j), p - sub_floor))
hf_floor = np.percentile(hf, 50)
for i, j, t, p, r in peaks(hf, 12 if stereo else 16, 6, hf_floor + 8):
    dur = t_of(t) - t_of(j)
    kind = "click" if dur < 0.07 else "whoosh" if dur > 0.18 else "snap"
    ev.append((t_of(i), kind, dur, p - hf_floor))
# risers: HF level climbing >10 dB over 0.6-2.5 s with few drops
sm = np.convolve(hf, np.ones(20) / 20, "same")
i = 0
while i < len(sm) - 400:
    for L in (500, 300, 150):  # 2.5 s, 1.5 s, 0.75 s
        seg = sm[i:i + L]
        if len(seg) == L and seg[-1] - seg[0] > 12 and np.mean(np.diff(seg[::10]) > 0) > 0.8:
            ev.append((t_of(i), "RISER", L * HOP / SR, seg[-1] - seg[0]))
            i += L
            break
    else:
        i += 10
ev.sort()


def word_at(t):
    for a, b, w in words:
        if a - 0.12 <= t <= b:
            return w
    nxt = next(((a, w) for a, b, w in words if a > t), None)
    return f"(gap) next '{nxt[1]}' +{nxt[0] - t:.2f}" if nxt else "(end)"


def cut_at(t, end=None):
    c = [c for c in cuts if (abs(c - t) < 0.25) or (end and abs(c - end) < 0.25)]
    return f"cut {c[0]:.2f}" if c else ""


print(f"E{n}: {'stereo' if stereo else 'MONO'} mix, {len(mid)/SR:.1f}s, cuts {len(cuts)}, words {len(words)}")
counts = {}
for t, k, dur, lvl in ev:
    counts[k] = counts.get(k, 0) + 1
    print(f"{t:7.2f} {k:7} len {dur:4.2f} +{lvl:4.1f}dB  {cut_at(t, t + dur if k == 'RISER' else None):10} {word_at(t)}")
dur_s = len(mid) / SR
print(f"SUMMARY E{n}: {counts}; per minute: " + ", ".join(f"{k} {v/dur_s*60:.0f}" for k, v in counts.items()))
for k in counts:
    near = sum(1 for e in ev if e[1] == k and cut_at(e[0], e[0] + e[2] if k == "RISER" else None))
    print(f"  {k}: {near}/{counts[k]} at a cut")
