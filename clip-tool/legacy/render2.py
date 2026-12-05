import json, subprocess, sys, urllib.parse
S = sys.argv[1]
D = r"D:\MY WORK\Acuna Jonathan\Livestreams\Oct 30\Livestream 2"
SRC = D + r"\AI Agent masterclass.mp4"; OUT = D + r"\Clips"
F = json.load(open(S + "/final.json")); FADE = 0.03; FPS = 30
for name, ss in F.items():
    f = []
    for i, x in enumerate(ss):
        d = x["e"] - x["s"]
        f.append(f"[0:v]trim={x['s']}:{x['e']},setpts=PTS-STARTPTS[v{i}];"
                 f"[0:a]atrim={x['s']}:{x['e']},asetpts=PTS-STARTPTS,afade=t=in:d={FADE},afade=t=out:st={d-FADE:.3f}:d={FADE}[a{i}]")
    fc = ";".join(f) + ";" + "".join(f"[v{i}][a{i}]" for i in range(len(ss))) + f"concat=n={len(ss)}:v=1:a=1[v][a]"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", SRC, "-filter_complex", fc, "-map", "[v]", "-map", "[a]",
        "-c:v", "libx264", "-crf", "18", "-preset", "fast", "-c:a", "aac", "-b:a", "160k", OUT + "\\" + name + ".mp4"], check=True)
    print("rendered", name, flush=True)

# --- Premiere XML (FCP7 xmeml v4): one sequence per clip, cuts at the same frames as the mp4s ---
src_frames = 68345  # filled below from ffprobe
dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", SRC]).decode())
src_frames = round(dur * FPS)
url = "file://localhost/" + urllib.parse.quote(SRC.replace("\\", "/")).replace("%3A", "%3a")
rate = f"<rate><timebase>{FPS}</timebase><ntsc>FALSE</ntsc></rate>"
fdef = (f'<file id="file-1"><name>AI Agent masterclass.mp4</name><pathurl>{url}</pathurl>{rate}<duration>{src_frames}</duration>'
        f'<media><video><samplecharacteristics>{rate}<width>1152</width><height>720</height><anamorphicflag>FALSE</anamorphicflag><pixelaspectratio>square</pixelaspectratio></samplecharacteristics></video>'
        f'<audio><samplecharacteristics><depth>16</depth><samplerate>44100</samplerate></samplecharacteristics><channelcount>2</channelcount></audio></media></file>')
seqs = []; first = True
for n, (name, ss) in enumerate(F.items(), 1):
    t = 0; v = []; a1 = []; a2 = []
    for i, x in enumerate(ss, 1):
        fi, fo = round(x["s"] * FPS), round(x["e"] * FPS); L = fo - fi
        fr = fdef if first else '<file id="file-1"/>'; first = False
        def item(cid, kind, tr=None):
            link = "".join(f'<link><linkclipref>{c}</linkclipref><mediatype>{m}</mediatype><trackindex>{ti}</trackindex><clipindex>{i}</clipindex></link>'
                           for c, m, ti in ((f"v{n}-{i}", "video", 1), (f"a{n}-1-{i}", "audio", 1), (f"a{n}-2-{i}", "audio", 2)))
            st = "" if kind == "video" else f'<sourcetrack><mediatype>audio</mediatype><trackindex>{tr}</trackindex></sourcetrack>'
            return (f'<clipitem id="{cid}"><name>AI Agent masterclass</name><enabled>TRUE</enabled><duration>{src_frames}</duration>{rate}'
                    f'<start>{t}</start><end>{t+L}</end><in>{fi}</in><out>{fo}</out>{fr if kind=="video" else "<file id=\"file-1\"/>"}{st}{link}</clipitem>')
        v.append(item(f"v{n}-{i}", "video")); a1.append(item(f"a{n}-1-{i}", "audio", 1)); a2.append(item(f"a{n}-2-{i}", "audio", 2)); t += L
    seqs.append(f'<sequence id="seq-{n}"><name>{name}</name><duration>{t}</duration>{rate}'
        f'<timecode>{rate}<string>00:00:00:00</string><frame>0</frame><displayformat>NDF</displayformat></timecode>'
        f'<media><video><format><samplecharacteristics>{rate}<width>1152</width><height>720</height><anamorphicflag>FALSE</anamorphicflag><pixelaspectratio>square</pixelaspectratio></samplecharacteristics></format>'
        f'<track>{"".join(v)}</track></video><audio><track>{"".join(a1)}</track><track>{"".join(a2)}</track></audio></media></sequence>')
open(OUT + r"\Livestream 2 clips.xml", "w", encoding="utf-8").write('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n<xmeml version="4">' + "".join(seqs) + "</xmeml>")
print("xml written")
