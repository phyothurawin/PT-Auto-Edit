import json, re, sys, numpy as np
from faster_whisper import WhisperModel
S = sys.argv[1]
A = np.fromfile(S + "/ls2.f32", dtype=np.float32); SR = 16000
cs = json.load(open(S + "/cutsheet.json"))
m = WhisperModel("small.en", device="cpu", compute_type="int8")
norm = lambda w: re.sub(r"[^a-z0-9]", "", w.lower())
def words(t, half=4.5):
    a = max(0, t - half); b = min(len(A)/SR, t + half)
    segs, _ = m.transcribe(A[int(a*SR):int(b*SR)], word_timestamps=True, language="en", vad_filter=False)
    return [(x.word, x.start + a, x.end + a) for s in segs for x in s.words]
def pick(ws, toks, est, end):
    n = len(toks); best = None
    for i in range(len(ws) - n + 1):
        sc = sum(norm(ws[i+k][0]) == toks[k] for k in range(n))
        if sc >= max(2, n-1):
            t = ws[i][1] if not end else ws[i+n-1][2]
            if best is None or abs(t-est) < abs(best[1]-est): best = (i, t, sc)
    return best
out = {}; bad = 0
for name, ss in cs.items():
    out[name] = []
    for x in ss:
        r = {}
        for end in (False, True):
            est = x["e"] if end else x["s"]
            ws = words(est)
            txt = x["last"] if end else x["first"]
            toks = [norm(w) for w in txt.split() if norm(w)]
            toks = toks[-4:] if end else toks[:4]
            p = pick(ws, toks, est, end)
            if p is None:
                bad += 1; print("NO MATCH", name, "end" if end else "start", round(est,1), toks, "|", " ".join(w[0] for w in ws)[:200]); r["end" if end else "start"] = None; continue
            i = p[0] + (len(toks)-1 if end else 0)
            prev_e = ws[i-1][2] if i > 0 else ws[i][1] - 1
            nxt_s = ws[i+1][1] if i+1 < len(ws) else ws[i][2] + 1
            if end:
                t = ws[i][2] + min(0.25, max(0, (nxt_s - ws[i][2]) * 0.6))
            else:
                t = ws[i][1] - min(0.12, max(0, (ws[i][1] - prev_e) / 2))
            r["end" if end else "start"] = round(t, 2)
            r[("end" if end else "start") + "_shift"] = round(t - est, 2)
            ctx = "".join(w[0] for w in ws[max(0, i-3):i+4]) if not end else "".join(w[0] for w in ws[max(0, i-6):i+3])
            r[("end" if end else "start") + "_ctx"] = ctx.strip()
        out[name].append(r)
json.dump(out, open(S + "/resolved.json", "w"), indent=1)
for name, rs in out.items():
    print("\n##", name)
    for r in rs: print(f"  {r.get('start')}-{r.get('end')}  shifts {r.get('start_shift')}/{r.get('end_shift')}  | {r.get('start_ctx')} ... {r.get('end_ctx')}")
print("unmatched:", bad)
