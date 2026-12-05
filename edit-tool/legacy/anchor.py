import re, json, sys
SRT = r"D:\MY WORK\Acuna Jonathan\Livestreams\Oct 30\Livestream 2\AI Agent masterclass.srt"
def sec(t):
    h,m,s,ms = re.split("[:,]", t); return int(h)*3600+int(m)*60+int(s)+int(ms)/1000
norm = lambda w: re.sub(r"[^a-z0-9]", "", w.lower())
W = []  # (word, interpolated start, interpolated end)
for b in re.split(r"\n\s*\n", open(SRT, encoding="utf-8").read().strip()):
    L = b.splitlines()
    if len(L) < 3 or "-->" not in L[1]: continue
    a, e = (sec(x) for x in L[1].split(" --> "))
    ws = " ".join(L[2:]).replace(">>", " ").split()
    for i, w in enumerate(ws):
        W.append((w, a + (e-a)*i/len(ws), a + (e-a)*(i+1)/len(ws)))
N = [norm(w[0]) for w in W]
def find(phrase, hint, last=False):
    p = [norm(x) for x in phrase.split()]
    best = None
    for i in range(len(N)-len(p)+1):
        if N[i:i+len(p)] == p:
            t = W[i][1]
            if best is None or abs(t-hint) < abs(best[1]-hint): best = (i, t)
    if best is None or abs(best[1]-hint) > 30: raise SystemExit(f"anchor not found near {hint}: {phrase}")
    return best[0] + (len(p)-1 if last else 0)
def seg(sp, sh, ep, eh):
    a = find(sp, sh); b = find(ep, eh, last=True)
    return {"s": round(W[a][1], 2), "e": round(W[b][2], 2),
            "first": " ".join(w[0] for w in W[a:a+8]), "last": " ".join(w[0] for w in W[max(a, b-7):b+1])}
CLIPS = json.load(open(sys.argv[1]))
out = {}
for name, segs in CLIPS.items():
    out[name] = [dict(seg(*s)) for s in segs]
json.dump(out, open(sys.argv[2], "w"), indent=1)
for name, ss in out.items():
    tot = sum(x["e"]-x["s"] for x in ss)
    print(f"\n## {name}  {int(tot//60)}:{int(tot%60):02d}")
    for x in ss: print(f"  {x['s']:7.1f}-{x['e']:7.1f} ({x['e']-x['s']:5.1f}s)  {x['first']} … {x['last']}")
