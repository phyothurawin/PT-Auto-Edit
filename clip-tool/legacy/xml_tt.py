import json, subprocess, sys, urllib.parse
from xml.sax.saxutils import escape
S = sys.argv[1]
D = "D:/MY WORK/Acuna Jonathan/Livestreams/Oct 30/TikTok Live 1"; OUT = D + "/Clips"; SRC = D + "/2026-10-29_AI-Agents-Masterclass_7702336919513926431.mp4"
F = json.load(open(S + "/final_tt.json")); FPS = 25
rate = f"<rate><timebase>{FPS}</timebase><ntsc>FALSE</ntsc></rate>"
url = lambda p: "file://localhost/" + urllib.parse.quote(p.replace("\\", "/")).replace("%3A", "%3a")
def dur(p): return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p]).decode())
def fdef(fid, path, frames):
    return (f'<file id="{fid}"><name>{escape(path.replace(chr(92),'/').split('/')[-1])}</name><pathurl>{url(path)}</pathurl>{rate}<duration>{frames}</duration>'
            f'<media><video><samplecharacteristics>{rate}<width>960</width><height>1920</height><anamorphicflag>FALSE</anamorphicflag><pixelaspectratio>square</pixelaspectratio></samplecharacteristics></video>'
            f'<audio><samplecharacteristics><depth>16</depth><samplerate>48000</samplerate></samplecharacteristics><channelcount>2</channelcount></audio></media></file>')
def fmt(t): return f"{int(t//60)}:{int(t%60):02d}"
def seq(sid, name, total, v, a1, a2, markers=""):
    return (f'<sequence id="{sid}"><name>{escape(name)}</name><duration>{total}</duration>{rate}'
            f'<timecode>{rate}<string>00:00:00:00</string><frame>0</frame><displayformat>NDF</displayformat></timecode>'
            f'<media><video><format><samplecharacteristics>{rate}<width>960</width><height>1920</height><anamorphicflag>FALSE</anamorphicflag><pixelaspectratio>square</pixelaspectratio></samplecharacteristics></format>'
            f'<track>{v}</track></video><audio><track>{a1}</track><track>{a2}</track></audio></media>{markers}</sequence>')
def trio(sid, i, name, fid, fdefn, srcframes, start, fi, fo, label=""):
    L = fo - fi
    lab = f"<labels><label2>{label}</label2></labels>" if label else ""
    out = []
    for kind, cid, tr in (("video", f"v-{sid}-{i}", None), ("audio", f"a1-{sid}-{i}", 1), ("audio", f"a2-{sid}-{i}", 2)):
        links = "".join(f'<link><linkclipref>{c}</linkclipref><mediatype>{m}</mediatype><trackindex>{ti}</trackindex><clipindex>{i}</clipindex></link>'
                        for c, m, ti in ((f"v-{sid}-{i}", "video", 1), (f"a1-{sid}-{i}", "audio", 1), (f"a2-{sid}-{i}", "audio", 2)))
        st = "" if tr is None else f'<sourcetrack><mediatype>audio</mediatype><trackindex>{tr}</trackindex></sourcetrack>'
        fr = fdefn if (kind == "video") else f'<file id="{fid}"/>'
        out.append(f'<clipitem id="{cid}"><name>{escape(name)}</name><enabled>TRUE</enabled><duration>{srcframes}</duration>{rate}<start>{start}</start><end>{start+L}</end><in>{fi}</in><out>{fo}</out>{lab}{fr}{st}{links}</clipitem>')
    return out
wrap = lambda s: '<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n<xmeml version="4">' + s + "</xmeml>"

# ---------- XML 1: the rendered clips, one sequence each, a marker at every join ----------
seqs = []
for n, (name, ss) in enumerate(F.items(), 1):
    p = OUT + "/" + name + ".mp4"; fr = round(dur(p) * FPS)
    v, a1, a2 = trio(f"c{n}", 1, name, f"file-c{n}", fdef(f"file-c{n}", p, fr), fr, 0, 0, fr)
    t = 0; mk = ""
    for i, x in enumerate(ss, 1):
        if i > 1:
            mk += f'<marker><comment>source {fmt(x["s"])}–{fmt(x["e"])}</comment><name>Join {i-1}→{i}</name><in>{t}</in><out>-1</out></marker>'
        t += round((x["e"] - x["s"]) * FPS)
    seqs.append(seq(f"c{n}", name, fr, v, a1, a2, mk))
open(OUT + "/Cut clips.xml", "w", encoding="utf-8").write(wrap("".join(seqs)))

# ---------- XML 2: whole original, sliced at every cut; kept pieces named + colour-labelled, rest REMOVED ----------
total = round(dur(SRC) * FPS)
LABELS = ["Forest", "Cerulean", "Mango", "Violet"]
cuts = {0, total}; spans = []
for ci, (name, ss) in enumerate(F.items()):
    for i, x in enumerate(ss, 1):
        a, b = round(x["s"] * FPS), round(x["e"] * FPS); cuts |= {a, b}; spans.append((a, b, ci, name, i))
cuts = sorted(cuts); v = []; a1 = []; a2 = []; fd = fdef("file-src", SRC, total)
for k, (a, b) in enumerate(zip(cuts, cuts[1:]), 1):
    hit = [s for s in spans if s[0] <= a and b <= s[1]]
    if hit:
        nm = " + ".join(f"KEPT · {h[3]} #{h[4]}" for h in hit); lab = LABELS[hit[0][2] % 4]
    else: nm, lab = "REMOVED", ""
    t = trio("src", k, nm, "file-src", fd if k == 1 else '<file id="file-src"/>', total, a, a, b, lab)
    v.append(t[0]); a1.append(t[1]); a2.append(t[2])
open(OUT + "/Original livestream with cuts.xml", "w", encoding="utf-8").write(wrap(seq("src", "Original livestream with cuts", total, "".join(v), "".join(a1), "".join(a2))))
print("pieces:", len(cuts) - 1, "kept spans:", len(spans))
