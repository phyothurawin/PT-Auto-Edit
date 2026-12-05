import json, subprocess, sys
S = sys.argv[1]; D = "D:/MY WORK/Acuna Jonathan/Livestreams/Oct 30/TikTok Live 1"
SRC = D + "/2026-10-29_AI-Agents-Masterclass_7702336919513926431.mp4"; OUT = D + "/Clips"
F = json.load(open(S + "/final_tt.json")); FADE = 0.03
for name, ss in F.items():
    f = []
    for i, x in enumerate(ss):
        d = x["e"] - x["s"]
        f.append(f"[0:v]trim={x['s']}:{x['e']},setpts=PTS-STARTPTS[v{i}];"
                 f"[0:a]atrim={x['s']}:{x['e']},asetpts=PTS-STARTPTS,afade=t=in:d={FADE},afade=t=out:st={d-FADE:.3f}:d={FADE}[a{i}]")
    fc = ";".join(f) + ";" + "".join(f"[v{i}][a{i}]" for i in range(len(ss))) + f"concat=n={len(ss)}:v=1:a=1[v][a]"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", SRC, "-filter_complex", fc, "-map", "[v]", "-map", "[a]",
        "-c:v", "libx264", "-crf", "18", "-preset", "fast", "-c:a", "aac", "-b:a", "160k", OUT + "/" + name + ".mp4"], check=True)
    print("rendered", name, flush=True)
