import json, re, subprocess, sys
D = r"D:\MY WORK\Acuna Jonathan\Livestreams\Oct 30\YouTube Live"
SRC = D + r"\AI Agent masterclass.mp4"
OUT = D + r"\Clips"
W = json.load(open(sys.argv[1]))
norm = lambda s: re.sub(r"[^a-z0-9$']", "", s.lower())
FADE = 0.03

def first_idx(t0, phrase=None):
    # first word at/after t0 (or first word of `phrase` found at/after t0)
    for i, x in enumerate(W):
        if x["s"] >= t0 - 0.05:
            if phrase is None: return i
            p = phrase.split()
            if [norm(W[i+k]["w"]) for k in range(len(p))] == [norm(q) for q in p]: return i
    raise SystemExit(f"no start {t0} {phrase}")

def last_idx(t1):
    j = max(i for i, x in enumerate(W) if x["e"] <= t1 + 0.05)
    return j

def seg(t0, t1, phrase=None):
    a, b = first_idx(t0, phrase), last_idx(t1)
    prev_e = W[a-1]["e"] if a else 0
    next_s = W[b+1]["s"] if b+1 < len(W) else W[b]["e"] + 1
    s = W[a]["s"] - min(0.12, max(0, (W[a]["s"] - prev_e) / 2))
    e = W[b]["e"] + min(0.25, max(0, (next_s - W[b]["e"]) * 0.6))
    txt = "".join(w["w"] for w in W[a:b+1]).strip()
    return round(s, 2), round(e, 2), txt

CLIPS = {
 "YT1 - 30 AI tools, 5 levels roadmap": [
   (0.00, 23.54), (121.78, 138.72), (143.10, 152.10), (153.94, 182.10),
   (182.60, 216.50), (218.74, 266.92), (272.38, 281.54), (293.04, 303.00)],
 "Short 1 - 30 tools and Claude is one of them": [(0.00, 23.54)],
 "Short 2 - AI Jedi runs your own Meta ads": [(156.86, 180.00)],
 "Short 3 - Windows computer fails at step one": [(185.0, 216.50, "the number one failure")],
 "Short 4 - every level is a 10X": [(220.0, 266.92, "every level that")],
 "Short 5 - three systems inside the academy": [(379.90, 425.72)],
}
import os; os.makedirs(OUT, exist_ok=True)
for name, specs in CLIPS.items():
    segs = [seg(*s) for s in specs]
    total = sum(e - s for s, e, _ in segs)
    print(f"\n== {name}  ({total:.1f}s)")
    for s, e, t in segs: print(f"  {s:7.2f}-{e:7.2f}  {t[:70]}... {t[-40:]}")
    if "--dry" in sys.argv: continue
    f = []
    for i, (s, e, _) in enumerate(segs):
        d = e - s
        f.append(f"[0:v]trim={s}:{e},setpts=PTS-STARTPTS[v{i}];"
                 f"[0:a]atrim={s}:{e},asetpts=PTS-STARTPTS,afade=t=in:d={FADE},afade=t=out:st={d-FADE:.3f}:d={FADE}[a{i}]")
    cat = "".join(f"[v{i}][a{i}]" for i in range(len(segs))) + f"concat=n={len(segs)}:v=1:a=1[v][a]"
    fc = ";".join(f) + ";" + cat
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", SRC, "-filter_complex", fc, "-map", "[v]", "-map", "[a]",
        "-c:v", "libx264", "-crf", "18", "-preset", "fast", "-c:a", "aac", "-b:a", "160k", OUT + "\\" + name + ".mp4"], check=True)
