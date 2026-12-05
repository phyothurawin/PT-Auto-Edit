#!/usr/bin/env python
"""Clip tool engine. Local only, no API calls.

  python clip.py new      <folder> [--srt F] [--out DIR]   create the project
  python clip.py prepare  <folder>                         transcript for Claude + review proxy
  python clip.py resolve  <folder>                         plan.json -> exact cut points
  python clip.py sheet    <folder>                         write Cut sheet.md
  python clip.py export   <folder> [--clips A,B] [--force] [--no-xml] [--nvenc]
  python clip.py decide   <folder> <clip> <action> [--reason R] [--scope always|this_stream|exception]
  python clip.py proxy    <folder>                         (used by prepare)
  python clip.py transcribe <folder>                       word-level transcript from the audio (used by prepare)

Exports are ALWAYS cut from the original source in project.json; the proxy is for review only.
"""
import argparse, hashlib, json, os, re, statistics, subprocess, sys, time, urllib.parse
import captions
import motions
import music
from tempfile import TemporaryDirectory
import context_review
from bisect import bisect_left, bisect_right
from functools import lru_cache
from itertools import accumulate
from pathlib import Path
from tempfile import NamedTemporaryFile
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
ED = Path(os.environ["CLIP_EDITORIAL"]) if os.environ.get("CLIP_EDITORIAL") else HERE / "editorial"  # the env var lets tests use a copy
APPDATA = Path(os.environ.get("APPDATA", str(HERE))) / "clip-tool"
SR = 16000
WHISPER_MODEL = os.environ.get("CLIP_WHISPER_MODEL") or "distil-large-v3"
WHISPER_DLLS = {}
LIVESTREAMS = Path(os.environ.get("CLIP_LIVESTREAMS") or r"D:\MY WORK\Acuna Jonathan\Livestreams")  # where the livestream folders live (for the "Videos" tracker)
OUTPUT_YT = Path(os.environ.get("CLIP_OUTPUT_YT") or r"D:\MY WORK\Acuna Jonathan\Youtube Clips")  # exports of YouTube streams, one folder per date
OUTPUT_TT = Path(os.environ.get("CLIP_OUTPUT_TT") or r"D:\MY WORK\Acuna Jonathan\TikTok Shorts")  # exports of TikTok streams, one folder per date


def default_dest(folder, mode=None):
    """Where a livestream's exports go. A folder name with "TikTok" -> TikTok Shorts, with "YouTube" -> Youtube Clips (the folder's own name first, then the date
    folder above it). Neither or both -> by shape: vertical video = TikTok Shorts, else Youtube Clips. The subfolder is named like the date folder (Oct 30, Nov 1...)."""
    f = Path(folder); par = f.parent
    top = par.name.lower() in ("livestreams", "done", "") or par == par.parent or str(par).lower() == str(LIVESTREAMS).lower()
    root = None
    for n in [f.name] + ([] if top else [par.name]):
        t, y = "tiktok" in n.lower(), "youtube" in n.lower()
        if t != y: root = OUTPUT_TT if t else OUTPUT_YT; break
    return (root or (OUTPUT_TT if mode == "vertical" else OUTPUT_YT)) / (f.name if top else par.name)

norm = lambda w: re.sub(r"[^a-z0-9]", "", w.lower())
now = lambda: time.strftime("%Y-%m-%d %H:%M:%S")
mt = lambda t: f"{int(t // 60)}:{t % 60:04.1f}"



def run(args):
    return subprocess.check_output(args, stderr=subprocess.DEVNULL).decode()


# ---------------------------------------------------------------- project file
def pdir(a):
    return Path(a.out) if getattr(a, "out", None) else Path(a.folder) / "Clips"


class Proj(dict):  # the project.json content, remembering which folder it came from (the word transcript lives beside it); saved as a plain dict
    dir = None


def load(a):
    f = pdir(a) / "project.json"
    if not f.exists():
        sys.exit(f"No project at {f}. Run: python clip.py new \"{a.folder}\"")
    p = Proj(json.loads(f.read_text(encoding="utf-8"))); p.dir = pdir(a)
    if "rotation" not in p:
        try:
            source = p["source"]
            p.update(source_geometry(source, os.stat(source).st_mtime_ns))
        except (OSError, subprocess.CalledProcessError): pass  # the project can be opened with its saved size while the source is offline
    return p


def save(a, p):
    d = pdir(a); d.mkdir(parents=True, exist_ok=True)
    (d / "project.json").write_text(json.dumps(p, indent=1, ensure_ascii=False), encoding="utf-8")


def tkey(t):
    return norm(re.sub(r"\s+", "", t or ""))


def used_titles(a):
    """Look up titles from other projects for the single-clip title generator."""
    mine, found = str(pdir(a).resolve()).lower(), {}
    reg = APPDATA / "projects.json"
    for e in (json.loads(reg.read_text(encoding="utf-8")) if reg.exists() else []):
        try:
            d = Path(e["out"])
            if str(d.resolve()).lower() == mine or not d.is_dir(): continue
            names, pj = [], d / "project.json"
            p = json.loads(pj.read_text(encoding="utf-8")) if pj.exists() else {}
            if p.get("mode") == "landscape": continue
            names += [v.get("title", "") for v in p.get("resolved", {}).values() if isinstance(v, dict)]
            names += [v.get("title", "") or v.get("name", "") for v in p.get("decisions", {}).values() if isinstance(v, dict)]
            pl = d / "plan.json"
            if pl.exists():
                C = json.loads(pl.read_text(encoding="utf-8")); C = C.get("clips", C)
                names += [c.get("title", "") for c in C.values() if isinstance(c, dict)]
            dests = {d} | {Path(h["dest"]) for h in p.get("history", []) if isinstance(h, dict) and h.get("dest")}
            for x in dests:
                t = x / "Shorts titles.txt"
                if t.exists(): names += [re.sub(r"^\d+\.\s*", "", l).strip() for l in t.read_text(encoding="utf-8", errors="replace").splitlines()]
            for n in names:
                if n and n.strip(): found.setdefault(tkey(n), n.strip())
        except Exception: continue
    return sorted(found.values(), key=str.lower)


def probe(path):
    j = json.loads(run(["ffprobe", "-v", "error", "-show_entries",
                        "stream=codec_type,codec_name,width,height,r_frame_rate,sample_rate,channels:stream_side_data=rotation:format=duration",
                        "-of", "json", str(path)]))
    v = next(s for s in j["streams"] if s["codec_type"] == "video")
    au = next((s for s in j["streams"] if s["codec_type"] == "audio"), {})
    n, d = v["r_frame_rate"].split("/")
    rotation = next((int(d["rotation"]) for d in v.get("side_data_list", []) if "rotation" in d), 0)
    w, h = v["width"], v["height"]
    if rotation % 180 == 90: w, h = h, w
    return {"width": w, "height": h, "rotation": rotation, "fps": int(n) / int(d), "codec": v["codec_name"],
            "duration": float(j["format"]["duration"]), "sample_rate": int(au.get("sample_rate", 48000)),
            "channels": int(au.get("channels", 2))}


@lru_cache(maxsize=32)
def source_geometry(path, mtime_ns):
    """Display dimensions for projects saved before rotation was recorded."""
    info = probe(path)
    return {k: info[k] for k in ("width", "height", "rotation")}


def probe_len(path): return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)]))


def register_project(a):
    APPDATA.mkdir(parents=True, exist_ok=True)
    reg = APPDATA / "projects.json"
    out = str(pdir(a))
    lst = json.loads(reg.read_text()) if reg.exists() else []
    lst = [x for x in lst if x["out"] != out] + [{"folder": str(Path(a.folder)), "out": out, "opened": now()}]
    reg.write_text(json.dumps(lst, indent=1))


def cmd_new(a):
    f = Path(a.folder)
    vids = sorted([x for x in f.iterdir() if x.suffix.lower() in (".mp4", ".mov", ".mkv")], key=lambda x: -x.stat().st_size)
    if not vids: sys.exit("No video file in the folder.")
    srts = [Path(a.srt)] if a.srt else sorted(f.glob("*.srt"))
    if not a.srt and vids[0].with_suffix(".srt") in srts:
        srts = [vids[0].with_suffix(".srt")]
    if len(srts) > 1: print("Several SRTs found, using", srts[0].name, "(pass --srt to choose).")
    info = probe(vids[0])
    def same_length(m):  # a stray mp3 (a voice sample, music) must not replace the stream's own audio
        try: return abs(probe_len(m) - info["duration"]) < 3
        except Exception: return False
    mp3 = [m for m in sorted(f.glob("*.mp3")) if same_length(m)]
    long_clips = getattr(a, "long_clips", False) or info["width"] >= info["height"]
    p = {"source": str(vids[0]), "srt": str(srts[0]) if srts else None, "audio": str(mp3[0]) if mp3 else None,
         **info, "mode": "landscape" if long_clips else "vertical", "created": now(),
         "resolved": {}, "decisions": {}, "history": [], "srt_offset": 0.0}
    p["broll"] = False
    music_default = APPDATA / "music-folder.json"
    if music_default.is_file():
        try: p["music"] = music.collection(json.loads(music_default.read_text(encoding="utf-8")))
        except (OSError, ValueError) as error: print("Music folder unavailable:", error)
    save(a, p)
    register_project(a)
    print(f"{vids[0].name}: {info['width']}x{info['height']} {info['fps']:g}fps {info['codec']} "
          f"{info['duration'] / 60:.1f} min -> {p['mode']} ({'long clips' if p['mode'] == 'landscape' else 'Shorts'})")
    if not p["srt"]: print("WARNING: no SRT found.")
    elif abs(srt_end(p["srt"]) - info["duration"]) > 120: print("WARNING: SRT length differs from the video by over 2 min.")


# ---------------------------------------------------------------- SRT
def ts(t):
    h, m, s, ms = re.split(r"[:,.]", t)
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms.ljust(3, "0")[:3]) / 1000


def fts(t):
    t = max(0, t); ms = round(t * 1000)
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def parse_srt(path):
    cues = []
    for b in re.split(r"\n\s*\n", Path(path).read_text(encoding="utf-8-sig").replace("\r\n", "\n").strip()):
        L = b.split("\n")
        i = next((k for k, l in enumerate(L) if "-->" in l), None)
        if i is None: continue
        s, e = (ts(x.strip()) for x in L[i].split("-->")[:2])
        cues.append((s, e, " ".join(L[i + 1:])))
    return cues


def srt_end(path):
    return max(c[1] for c in parse_srt(path))


clean = lambda t: re.sub(r"\[[^\]]*\]", " ", t.replace(">>", " ")).strip()  # speaker marks, sound tags


def srt_words(cues):
    W = []
    for a, e, t in cues:
        ws = clean(t).split()
        for i, w in enumerate(ws):
            W.append((w, a + (e - a) * i / len(ws), a + (e - a) * (i + 1) / len(ws)))
    return W


def find_anchor(W, phrase, hint, last=False, idx=False):
    p = [norm(x) for x in phrase.split() if norm(x)]
    N = [norm(w[0]) for w in W]
    if not p: return None
    boundary = len(p) - 1 if last else 0
    time_column = 2 if last else 1
    hits = (i + boundary for i in range(len(N) - len(p) + 1) if N[i:i + len(p)] == p)
    best = min(hits, key=lambda i: abs(W[i][time_column] - hint), default=None)
    if best is None or abs(W[best][time_column] - hint) > 30: return None
    return best if idx else W[best][time_column]


def srt_for_clip(cues, segs, idx=None, fix=0.0):
    """Cues for one exported clip, re-timed from 0, in clip order. idx[i] = (first, last) SRT word positions of
    segment i (exact at the edges); a nudged segment has (None, None) and falls back to word times."""
    out, off, base, n = [], 0.0, [], 0
    for a, b, t in cues: base.append(n); n += len(clean(t).split())
    idx = idx or [(None, None)] * len(segs)
    for (s, e), (i0, i1) in zip(segs, idx):
        for ci, (a, b, t) in enumerate(cues):
            a, b = a - fix, b - fix
            ws = clean(t).split()
            if not ws: continue
            dt = (b - a) / len(ws)
            keep = ([k for k in range(len(ws)) if s <= a + (k + .5) * dt <= e] if i0 is None
                    else [k for k in range(len(ws)) if i0 <= base[ci] + k <= i1])
            if not keep: continue
            out.append([min(max(a + keep[0] * dt, s), e) - s + off, max(min(a + (keep[-1] + 1) * dt, e), s) - s + off,
                        " ".join(ws[keep[0]:keep[-1] + 1])])
        off += e - s
    out.sort()
    for i, c in enumerate(out):
        if c[1] - c[0] < .3: c[1] = c[0] + .3
        if i + 1 < len(out) and c[1] > out[i + 1][0]: c[1] = out[i + 1][0]
    out = [c for c in out if c[1] - c[0] >= .05]
    if out: out[-1][1] = min(out[-1][1], off)
    return out, off


def write_srt(path, cues):
    Path(path).write_text("\n".join(f"{i}\n{fts(a)} --> {fts(b)}\n{t}\n" for i, (a, b, t) in enumerate(cues, 1)), encoding="utf-8")


# ---------------------------------------------------------------- prepare
NOISE = [r"\bwhat'?s up,? [A-Z]", r"\bwelcome to the chat\b", r"\bgood to see you\b", r"\bthank you for (the|that) follow",
         r"\btype\b.{0,40}\bin the chat\b", r"\bis following\b", r"\bare you following\b", r"\bfive,? four,? three,? two,? one\b",
         r"\banyone in the (chat|audience)\b", r"\bhold on,? hold on\b", r"\bI see \w+ is following\b"]


def condense(cues):
    blocks, cur = [], None
    for a, e, t in cues:
        t = clean(t)
        if cur is None or a - cur[0] >= 12 or a - cur[1] > 4:
            if cur: blocks.append(cur)
            cur = [a, e, t]
        else:
            cur[1] = e; cur[2] += " " + t
    if cur: blocks.append(cur)
    lines, dropped = [], 0
    for a, e, t in blocks:
        keep = []
        for s in re.split(r"(?<=[.?!])\s+", t):
            if any(re.search(r, s, re.I) for r in NOISE): dropped += 1
            else: keep.append(s)
        if keep: lines.append(f"[{int(a // 60)}:{int(a % 60):02d}|{a:.0f}] " + " ".join(keep))
    return lines, dropped


FORMAT = """{ "clips": { "Topic Name": { "why": "one line", "applied": ["P1"],
  "title": "Shorts only: clear, eye-catching title of up to 8 words, unique within this plan",
  "needs_call": ["borderline items"], "segments": [["start phrase (4-8 words, copied exactly)", start_s, "end phrase", end_s]] } },
  "skipped": [{ "what": "...", "reason": "..." }] }"""


def brief_head(p, *, for_chatgpt=False):
    """Read the editorial rules for the selected format."""
    kinds = ("long", "all") if p["mode"] == "landscape" else ("short", "ai_short", "all")
    prefs = json.loads((ED / "preferences.json").read_text(encoding="utf-8"))["preferences"]
    act = [f"- **{x['id']}** ({x['scope']}): {x['text']}" for x in prefs if x["status"] == "active" and x["scope"] in kinds]
    principles = (ED / "principles.md").read_text(encoding="utf-8").strip() + "\n\n" + context_review.RULE
    if for_chatgpt:
        rules = re.search(r"^## ", principles, re.M)
        if rules: principles = principles[rules.start():]
        rules_text = [principles, "", "## Active preferences (cite IDs in applied)", *act, ""]
        return [re.sub(r"\bThura\b", "User", line, flags=re.I) for line in rules_text]
    format_label = "long-form topic clips (over 3 min)" if p["mode"] == "landscape" else "Shorts and AI Shorts (about 60 s)"
    return ["# Clip selection brief", f"Project: {Path(p['source']).name} · {p['duration'] / 60:.1f} min · {p['mode'].upper()} → {format_label}", "",
            "## Layer 1: principles (permanent, do not edit)", principles, "",
            "## Layer 2: active preferences (cite ids in applied)", *act, ""]


def chatgpt_text(a):
    """Copy-ready editorial rules and a plan example for the User's SRT."""
    p = load(a)
    short = p["mode"] == "vertical"
    format_label = "vertical Shorts" if short else "long-form clips"
    example = {
        "why": "One sentence explaining the choice.",
        "applied": ["P1" if short else "P7"],
        "segments": [["Exact opening words from the SRT", 130.4, "Exact closing words from the SRT", 158.6 if short else 324.8]],
        "needs_call": [],
    }
    directions = []
    output = [
        "## Output",
        "Return only the plan.json object. Replace the example text and times with selections from the SRT.",
        '- List the kept segments in playback order as ["start phrase", start_seconds, "end phrase", end_seconds]. Copy each phrase word for word (4–8 words). Use original livestream seconds from the SRT for every time.',
        '- Put choices that need the User’s review in "needs_call". List skipped topics as {"what": "topic", "reason": "why it was skipped"}.',
    ]
    if short:
        import broll
        files = broll.assets()
        example["title"] = "The Takeaway in Plain Words"
        example["broll"] = [{"file": next(iter(files)), "start": 132.4, "end": 135.4, "anchor": "Exact words where the shot begins"}] if files else []
        output.append('- Give each Short a distinct "title" of up to 8 words. Make it clear, specific and easy to read.')
        directions = [broll.chatgpt_rules(files), ""]
    format_text = json.dumps({"clips": {"Topic Name": example}, "skipped": []}, indent=2, ensure_ascii=False)
    return "\n".join([
        "# Livestream clip selection",
        f"Use the User’s attached SRT to select {format_label} from this {p['duration'] / 60:.1f}-minute livestream.",
        "",
        *brief_head(p, for_chatgpt=True),
        *directions,
        *output,
        "",
        "```" + "json", format_text, "```",
    ])


def to_sec(x):
    """Seconds from a number, '75', '1:15', '00:01:15,500': ChatGPT does not always give plain numbers."""
    if isinstance(x, (int, float)) and not isinstance(x, bool): return float(x)
    parts = str(x).strip().replace(",", ".").split(":")
    return sum(float(v) * 60 ** i for i, v in enumerate(reversed(parts)))


def plan_mode(plan, default):
    clips = plan.get("clips", plan) if isinstance(plan, dict) else None
    if not isinstance(clips, dict) or not clips: return default
    has_titles = any(isinstance(c, dict) and str(c.get("title") or "").strip() for c in clips.values())
    return "vertical" if has_titles else "landscape"


def parse_plan(text, mode):
    """ChatGPT's answer -> (plan, problems, warnings). Takes the first {...} in the text (it may sit in a ``` fence), accepts times as numbers or m:ss, and checks that every clip has
    segments and, for Shorts, a distinct title within the plan. `problems` stop the save; `warnings` are shown."""
    a, b = text.find("{"), text.rfind("}")
    try: obj = json.loads(text[a:b + 1]) if a >= 0 and b > a else None
    except ValueError as e: return None, [f"That is not valid JSON ({e}). Ask ChatGPT to send only the JSON again."], []
    if not isinstance(obj, dict): return None, ["I found no JSON object in that text."], []
    C = obj.get("clips", obj); bad, warn, out, seen = [], [], {}, set()
    if not isinstance(C, dict) or not C: return None, ["The plan has no clips."], []
    mode = plan_mode(obj, mode)
    import broll
    files = broll.assets()
    for name, c in C.items():
        c = c if isinstance(c, dict) else {"segments": c}; segs = []
        segments = c.get("segments")
        if not isinstance(segments, list) or not segments:
            bad.append(f"\"{name}\" has no usable segments.")
            continue
        for k, sg in enumerate(segments, 1):
            try:
                sp, sh, ep, eh = sg; sh, eh = to_sec(sh), to_sec(eh)
                if eh <= sh: bad.append(f"\"{name}\" segment {k}: the end ({eh:g} s) is not after the start ({sh:g} s)."); continue
                segs.append([str(sp).strip(), round(sh, 2), str(ep).strip(), round(eh, 2)])
            except Exception: bad.append(f"\"{name}\" segment {k} is not [start phrase, start seconds, end phrase, end seconds].")
        if not segs: bad.append(f"\"{name}\" has no usable segments.")
        item = {**{k: v for k, v in c.items() if k != "segments"}, "segments": segs}
        if "broll" in c:
            try: item["broll"] = broll.plan_entries(c["broll"], files, mode)
            except ValueError as exc: bad.append(f'"{name}": {exc}')
        if mode == "vertical":
            t = " ".join(str(c.get("title") or "").split())
            if not t: bad.append(f"\"{name}\" has no title (every Short needs one).")
            elif tkey(t) in seen: bad.append(f"The title \"{t}\" is used by two clips in this plan.")
            elif len(t.split()) > 8: warn.append(f"The title \"{t}\" is longer than 8 words.")
            seen.add(tkey(t)); item["title"] = t
        out[name] = item
    return ({"clips": out, "skipped": obj.get("skipped", [])} if not bad else None), bad, warn


def cmd_prepare(a):
    p = load(a)
    if not p.get("srt"):
        ensure_srt(a)
        p = load(a)
    cues = parse_srt(p["srt"])
    lines, dropped = condense(cues)
    md = [*brief_head(p),
          f"## Write `{pdir(a) / 'plan.json'}` in this format", "```", FORMAT, "```", "",
          f"## Transcript ({dropped} livestream-noise sentences already removed; times are `[m:ss|seconds]`)", *lines]
    out = pdir(a) / "for_claude.md"
    out.write_text("\n".join(md), encoding="utf-8")
    print(f"for_claude.md: {len(lines)} blocks, {dropped} noise sentences dropped, ~{len(' '.join(md)) // 4} tokens")
    if not a.no_proxy and not (pdir(a) / ".cache" / "proxy.mp4").exists():
        subprocess.Popen([sys.executable, str(HERE / "clip.py"), "proxy", a.folder] + (["--out", a.out] if a.out else []),
                         creationflags=getattr(subprocess, "DETACHED_PROCESS", 0), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print("Review proxy is building in the background (GPU).")
    if not a.no_proxy and not (pdir(a) / ".cache" / "words.json").exists():  # word-level transcript for the review screen
        subprocess.Popen([sys.executable, str(HERE / "clip.py"), "transcribe", a.folder] + (["--out", a.out] if a.out else []),
                         creationflags=getattr(subprocess, "DETACHED_PROCESS", 0), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print("Word-level transcript is building in the background (CPU, takes a while).")


def cmd_proxy(a):
    p = load(a); out = pdir(a) / ".cache" / "proxy.mp4"; out.parent.mkdir(parents=True, exist_ok=True)
    w = 540 if p["height"] > p["width"] else 960
    g = str(max(1, round(p["fps"])))
    base = ["ffmpeg", "-v", "error", "-y"]
    tail = ["-vf", f"scale={w}:-2", "-g", g, "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", str(out)]
    try:
        subprocess.run(base + ["-hwaccel", "cuda", "-i", p["source"], "-c:v", "h264_nvenc", "-preset", "p4", "-cq", "30"] + tail, check=True)
    except Exception:
        subprocess.run(base + ["-i", p["source"], "-c:v", "libx264", "-preset", "ultrafast", "-crf", "30"] + tail, check=True)
    p = load(a); p["proxy"] = str(out); save(a, p)  # reload: resolve may have saved while the proxy built


class WhisperTranscriber:
    """Read the shared cached English model, with the same model on GPU and CPU."""
    def __init__(self, device="cuda"):
        from faster_whisper.utils import download_model
        from huggingface_hub.errors import LocalEntryNotFoundError
        try:
            self.path = str(Path(WHISPER_MODEL).resolve()) if Path(WHISPER_MODEL).is_dir() else download_model(WHISPER_MODEL, local_files_only=True)
        except LocalEntryNotFoundError as exc:
            raise RuntimeError(f"The cached {WHISPER_MODEL} model is missing. Check the shared Hugging Face cache.") from exc
        self.device, self.model = device, None

    def _words(self, audio, vad, prompt, progress):
        if self.model is None:
            if self.device == "cuda" and os.name == "nt":
                import site
                for base in site.getsitepackages() + [site.getusersitepackages()]:
                    for dll in Path(base).glob("nvidia/*/bin"):
                        if dll.is_dir() and dll not in WHISPER_DLLS:
                            WHISPER_DLLS[dll] = os.add_dll_directory(str(dll))
                            os.environ["PATH"] = str(dll) + os.pathsep + os.environ["PATH"]
            from faster_whisper import WhisperModel
            compute = "int8_float16" if self.device == "cuda" else "int8"
            print(f"Loading {WHISPER_MODEL} on {self.device} ({compute})", flush=True)
            self.model = WhisperModel(self.path, device=self.device, compute_type=compute)
        segments, _ = self.model.transcribe(audio, word_timestamps=True, language="en", vad_filter=vad,
                                            condition_on_previous_text=False, initial_prompt=prompt)
        words = []
        for segment in segments:
            words.extend((word.word, word.start, word.end) for word in segment.words)
            if progress: progress(segment.end)
        return words

    def words(self, audio, *, vad=False, prompt=None, progress=None):
        try:
            return self._words(audio, vad, prompt, progress)
        except (RuntimeError, OSError, ValueError) as exc:
            if self.device != "cuda": raise
            print(f"GPU transcription failed ({exc}); retrying with {WHISPER_MODEL} on CPU", flush=True)
            self.device, self.model = "cpu", None
        return self._words(audio, vad, prompt, progress)


def ensure_srt(a):
    p = load(a)
    if p.get("srt"): return
    source = Path(p["source"])
    target = source.with_suffix(".srt")
    supplied = sorted(source.parent.glob("*.srt"))
    if supplied:
        target = target if target.exists() else supplied[0]
    else:
        cmd_transcribe(a)
        rows = json.loads((pdir(a)/".cache"/"words.json").read_text())
        cues, block = [], []
        for word,start,end in rows:
            if block and (start-block[-1][2]>.6 or len(block)>=10):
                cues.append((block[0][1],block[-1][2]," ".join(w[0] for w in block)))
                block = []
            block.append((word,start,end))
            if re.search(r"[.!?]$",word):
                cues.append((block[0][1],end," ".join(w[0] for w in block)))
                block = []
        if block: cues.append((block[0][1],block[-1][2]," ".join(w[0] for w in block)))
        if not cues: raise ValueError("Whisper found no speech in the recording.")
        with NamedTemporaryFile(dir=source.parent,delete=False) as tmp: staged = Path(tmp.name)
        try:
            write_srt(staged,cues)
            try:
                if os.name == "nt": os.rename(staged,target)
                else: os.link(staged,target)
            except FileExistsError: pass
        finally: staged.unlink(missing_ok=True)
    p = load(a)
    p["srt"] = str(target)
    save(a,p)


def cmd_transcribe(a):
    """Whole-stream word timings from the audio (no SRT): .cache/words.json = [[word, start, end], ...]. Slow on CPU, runs in the background."""
    out = pdir(a) / ".cache" / "words.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    # Advisory lock released automatically if the worker exits during transcription.
    with (out.parent/"transcribe.lock").open("a+b") as lock:
        if os.name == "nt":
            import msvcrt
            if not lock.tell(): lock.write(b"0"); lock.flush()
            lock.seek(0)
            while True:
                try: msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1); break
                except OSError: time.sleep(.5)
        else:
            import fcntl
            fcntl.flock(lock,fcntl.LOCK_EX)
        if not out.exists(): _transcribe(a,out)


def _transcribe(a,out):
    p = load(a); au = Audio(a, p)
    words = WhisperTranscriber().words(
        au.np.array(au.A), vad=True,
        prompt="Umm, uh, so, like, you know, I mean, uh... okay, hmm. Um, let me, uh, think. Arr, right.",
        progress=lambda end: print(f"{end / 60:.1f} / {p['duration'] / 60:.1f} min", flush=True))
    rows = [[word.strip(), round(start, 2), round(end, 2)] for word, start, end in words]
    if not rows: raise ValueError("Whisper found no speech in the recording.")
    temp = NamedTemporaryFile(mode="w", dir=out.parent, encoding="utf-8", delete=False)
    try:
        with temp: json.dump(rows, temp)
        os.replace(temp.name, out)
    finally:
        Path(temp.name).unlink(missing_ok=True)
    print(f"words.json: {len(rows)} words")


# ---------------------------------------------------------------- resolve
def detect_silence(input_args, noise, minimum):
    """Run FFmpeg on the first audio track and read its source-time silence intervals."""
    proc = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", *input_args, "-map", "0:a:0",
                           "-af", f"silencedetect=noise={noise}dB:d={minimum}", "-f", "null", "-"],
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode:
        raise ValueError("FFmpeg could not scan the audio. Check that the source video has a readable audio track.")
    sil, start = [], None
    for kind, value in re.findall(r"silence_(start|end):\s*(-?\d+(?:\.\d+)?(?:e[+-]?\d+)?)", proc.stderr, re.I):
        if kind == "start": start = float(value)
        elif start is not None:
            sil.append((start, float(value)))
            start = None
    return sil


def quiet_pauses(p):
    """Cache one conservative scan of the original footage for both trim buttons."""
    source = Path(p["source"])
    st = source.stat()
    noise, minimum = -42, 1.35
    key = [str(source.resolve()), st.st_size, st.st_mtime_ns, noise, minimum]
    cache = p.dir / ".cache" / "quiet-pauses.json"
    try:
        data = json.loads(cache.read_text(encoding="utf-8"))
        if data["key"] == key: return data["ranges"]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    pauses = detect_silence(["-i", str(source)], noise, minimum)
    current = source.stat()
    if (current.st_size, current.st_mtime_ns) != (st.st_size, st.st_mtime_ns):
        raise ValueError("The source video changed while scanning. Try again.")
    cache.parent.mkdir(parents=True, exist_ok=True)
    temp = NamedTemporaryFile(mode="w", dir=cache.parent, encoding="utf-8", delete=False)
    try:
        with temp: json.dump({"key": key, "ranges": pauses}, temp)
        os.replace(temp.name, cache)
    finally:
        Path(temp.name).unlink(missing_ok=True)
    return pauses


def pause_cuts(p, pauses):
    """Keep a natural beat in each quiet interval and protect timed words when available."""
    words = words_of(p) or []
    timed = sorted((s, e) for word, s, e in words if word.strip() and e > s)
    starts = [s for s, _ in timed]
    ends = list(accumulate((e for _, e in timed), max))
    offset = p.get("srt_offset", 0)
    cues = parse_srt(p["srt"]) if p.get("srt") and Path(p["srt"]).is_file() else []
    endings = [(word, e) for word, _, e in words] + [(text, e - offset) for _, e, text in cues]
    cue_spans = [(s - offset, e - offset) for s, e, text in cues if clean(text)] if not timed else []
    sentence_end = re.compile(r"""(?:[!?]|(?<!\.)\.)["'”’)\]]*$""")
    sentence_ends = sorted(end for text, end in endings if sentence_end.search(clean(text)))
    cuts = []
    for start, end in pauses:
        finished = bisect_left(sentence_ends, start - .35) < bisect_right(sentence_ends, start + .18)
        tail, lead = (.4, .35) if finished else (.55, .45)
        a, b = round(start + tail, 2), round(end - lead, 2)
        i = bisect_left(starts, b)
        if b - a < .25 or (i and ends[i - 1] > a): continue
        if any(start - .08 <= s < b and a < e <= end + .08 for s, e in cue_spans): continue
        cuts.append((start, end, a, b))
    return cuts


class Audio:
    def __init__(s, a, p):
        c = pdir(a) / ".cache"; c.mkdir(parents=True, exist_ok=True)
        s.dir, s.p = c, p
        f = c / "audio.f32"
        if not f.exists():
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", p.get("audio") or p["source"], "-vn", "-ac", "1", "-ar", str(SR),
                            "-f", "f32le", str(f)], check=True)
        import numpy as np
        s.np, s.A = np, np.memmap(f, dtype="float32", mode="r")
        sf = c / "silence.json"
        if not sf.exists():
            sil = detect_silence(["-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", str(f)], -32, .12)
            sf.write_text(json.dumps(sil))
        s.sil = json.loads(sf.read_text())
        model_key = WHISPER_MODEL if re.fullmatch(r"[\w.-]+",WHISPER_MODEL) else hashlib.sha256(WHISPER_MODEL.encode()).hexdigest()[:16]
        s.model, s.cache_f = None, c / f"windows-{model_key}.json"
        s.cache = json.loads(s.cache_f.read_text()) if s.cache_f.exists() else {}

    def words(s, t0, t1):
        key = f"{t0:.1f}-{t1:.1f}"
        if key not in s.cache:
            if s.model is None:
                s.model = WhisperTranscriber()
            a, b = max(0, t0), min(len(s.A) / SR, t1)
            words = s.model.words(s.np.array(s.A[int(a * SR):int(b * SR)]))
            s.cache[key] = [[word, start + a, end + a] for word, start, end in words]
            s.cache_f.write_text(json.dumps(s.cache))
        return s.cache[key]


def pick(ws, toks, est, end):
    n, best = len(toks), None
    for i in range(len(ws) - n + 1):
        if sum(norm(ws[i + k][0]) == toks[k] for k in range(n)) >= max(2, n - 1):
            t = ws[i + n - 1][2] if end else ws[i][1]
            if best is None or abs(t - est) < abs(best[1] - est): best = (i + (n - 1 if end else 0), t)
    return best[0] if best else None


def resolve_point(au, phrase, est, end):
    """-> (time, info dict). Falls back to the SRT estimate and says so."""
    toks = [norm(w) for w in phrase.split() if norm(w)]
    # Decode enough context for the full phrase and the neighboring words.
    ws = au.words(est - 8, est + 8)
    spoken = [norm(word) for word, _, _ in ws]
    matches = [i for i in range(len(ws) - len(toks) + 1)
               if toks and spoken[i:i + len(toks)] == toks]
    if len(matches) != 1:
        reason = "ambiguous spoken phrase" if matches else "no full spoken phrase match"
        return est, {"flag": reason + ", used SRT estimate for review"}
    i = matches[0] + (len(toks) - 1 if end else 0)
    info = {}
    if end:
        from speech_ending import ending
        if i + 1 == len(ws):
            t = ws[i][2]
            info["flag"] = "ending has no following word in the audio window to confirm the break"
        else:
            t, issue = ending(au, SR, ws[i][2], ws[i+1][1])
            if issue: info["flag"] = issue
        info["last"] = "".join(w[0] for w in ws[max(0, i - 7):i + 1]).strip()
    else:
        prev = ws[i - 1][2] if i else ws[i][1] - 1
        gap = ws[i][1] - prev
        t = ws[i][1] - min(.12, max(0, gap / 2))
        if i == 0:
            t = ws[i][1]
            info["flag"] = "opening lacks preceding audio words for verification"
        info.update(gap=round(gap, 2), prev2=" ".join(w[0].strip() for w in ws[max(0, i - 2):i]), tight=gap < .2,
                    first="".join(w[0] for w in ws[i:i + 8]).strip())
    return round(t, 2), info


def resolve_broll(cards, audio, duration):
    """Align each optional spoken cue to the audio near its SRT estimate."""
    for card in cards:
        start, anchor = card["start"], card["anchor"]
        if not anchor or start >= duration or not any(norm(word) for word in anchor.split()):
            continue
        words = audio.words(start - 4.5, start + 4.5)
        match = find_anchor(words, anchor, start)
        if match is None:
            tokens = [norm(word) for word in anchor.split() if norm(word)][:4]
            if len(tokens) == 4:
                i = pick(words, tokens, start, False)
                if i is not None: match = words[i][1]
        if match is not None:
            card["end"] = round(match + card["end"] - start, 2)
            card["start"] = round(match, 2)
    return cards


def cmd_resolve(a):
    p = load(a)
    plan = json.loads((pdir(a) / "plan.json").read_text(encoding="utf-8"))
    import broll
    only = getattr(a, "only", None)  # --only "clip": find the cut points of that one clip again and leave the others (and your edits to them) alone
    if not only and not p["resolved"]: p["mode"] = plan_mode(plan, p["mode"])
    clips = {name: c if isinstance(c, dict) else {"segments": c} for name, c in plan.get("clips", plan).items() if not only or name == only}
    files = broll.assets()
    for name, c in clips.items():
        if "broll" not in c: continue
        try: c["broll"] = broll.plan_entries(c["broll"], files, p["mode"])
        except ValueError as exc: raise ValueError(f'"{name}": {exc}') from None
    print("Preparing recording audio and silence map…", flush=True)
    W = srt_words(parse_srt(p["srt"]))
    au, res, offs = Audio(a, p), {}, []
    reviewer_error = ""
    for number, (name, c) in enumerate(clips.items(), 1):
        label = f"Clip {number}/{len(clips)}: {name}"
        segs = []
        for index, (sp, sh, ep, eh) in enumerate(c["segments"], 1):
            print(f"{label} — aligning audio for segment {index}/{len(c['segments'])}", flush=True)
            es, ee = find_anchor(W, sp, sh), find_anchor(W, ep, eh, True)
            flags = [f"anchor not found: '{x}'" for x, v in ((sp, es), (ep, ee)) if v is None]
            es = sh if es is None else es; ee = eh if ee is None else ee
            i0, i1 = find_anchor(W, sp, sh, idx=True), find_anchor(W, ep, eh, True, idx=True)
            s, si = resolve_point(au, sp, es, False)
            e, ei = resolve_point(au, ep, ee, True)
            flags += [i["flag"] for i in (si, ei) if "flag" in i]
            if si.get("tight"): flags.append(f"tight start (gap {si['gap']}s after '{si['prev2']}')")
            if "flag" not in si: offs.append(es - s)
            segs.append({"s": s, "e": e, "first": si.get("first", sp), "last": ei.get("last", ep), "flags": flags, "i0": i0, "i1": i1})
        def align(left, right):
            print(f"{label} — checking repaired boundaries against audio", flush=True)
            opening = " ".join(w[0] for w in W[left:min(left + 6, right + 1)])
            closing = " ".join(w[0] for w in W[max(left, right - 5):right + 1])
            start, si = resolve_point(au, opening, W[left][1], False)
            end, ei = resolve_point(au, closing, W[right][2], True)
            flags = [info["flag"] for info in (si, ei) if "flag" in info]
            if si.get("tight"): flags.append("tight start")
            return dict(s=start, e=end, i0=left, i1=right, first=opening, last=closing, flags=flags)

        def review_with_status(payload):
            nonlocal reviewer_error
            if reviewer_error:
                raise ValueError(reviewer_error)
            print(f"{label} — waiting for Codex (up to 4 minutes per request)", flush=True)
            try:
                return context_review.ask(payload)
            except subprocess.TimeoutExpired as exc:
                reviewer_error = "Codex timed out after 4 minutes. Use the ChatGPT fallback or retry."
                raise ValueError(reviewer_error) from exc
            except (OSError, ValueError) as exc:
                if not isinstance(exc, json.JSONDecodeError):
                    reviewer_error = str(exc)
                raise
        segs, holds = context_review.review(W, segs, p["mode"], p["duration"], c.get("needs_call", []), align, review_with_status)
        total = sum(x["e"] - x["s"] for x in segs)
        fl = list(holds)
        if p["mode"] == "landscape" and total <= 180: fl.append(f"under 3 min ({total:.0f}s)")
        if p["mode"] == "vertical" and total >= 60: fl.append(f"over 60 s ({total:.0f}s)")
        res[name] = {"kind": c.get("kind", ""), "why": c.get("why", ""), "applied": c.get("applied", []),
                     "checked_cuts": [] if holds else [[x["s"], x["e"]] for x in segs], "needs_call": holds, "title": c.get("title", ""), "icon": c.get("icon", ""), "segments": segs, "flags": fl, "total": round(total, 1)}
        if "broll" in c: res[name]["broll"] = resolve_broll(c["broll"], au, p["duration"])
        print(f"{name}: {total:.1f}s" + (f"  FLAGS {fl}" if fl else "") + "".join(f"\n   ! {f}" for x in segs for f in x["flags"]))
    if only:
        p = load(a)  # reload: the slow part is over, and the screen may have saved edits meanwhile
        p["resolved"].update(res); p["resolved_at"] = now(); d = p["decisions"].get(only, {}); d.pop("nudge", None); d.pop("removed", None)  # back to the plan's cut points
        d.pop("broll_plan_edits", None)
        save(a, p); return cmd_sheet(a)
    p["resolved"], p["skipped"], p["resolved_at"] = res, plan.get("skipped", []), now()
    if len(offs) > 5:  # how far the SRT is from the audio: apply a shift only when it is consistent
        m, sd = statistics.median(offs), statistics.pstdev(offs)
        p["srt_offset"] = round(m, 2) if abs(m) > .3 and sd < .35 else 0.0
        print(f"SRT vs audio: median {m:+.2f}s, spread {sd:.2f}s -> shift {p['srt_offset']}")
    save(a, p)
    cmd_sheet(a)  # the cut sheet is ready as soon as the cuts are


# ---------------------------------------------------------------- decisions
def raw_name(p, c):
    """What a clip is called. A Short is called by its catchy title (yours, else Claude's), so the card, the video and the list always agree; other clips by your rename, else the plan's name."""
    d = p["decisions"].get(c, {})
    return (d.get("title") or p["resolved"].get(c, {}).get("title") or d.get("name") or c) if p["mode"] == "vertical" else d.get("name") or c


def safe_name(n): return re.sub(r"\s+", " ", re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", re.sub(r"\s+", " ", n))).strip(" .")[:120] or "clip"  # what Windows allows in a file name


def eff_name(p, clip): return safe_name(raw_name(p, clip))  # the file name; the card shows raw_name


def flow(p, clip):
    """The kept pieces in play order as (index, start, end). A piece that starts inside the one before it (they overlap) is joined on: it begins where the previous one ended, so that stretch is never played twice; a piece wholly inside the previous one is dropped."""
    d = p["decisions"].get(clip, {}); out = []; ps = None  # ps = where the previous piece started before any trimming
    for i, x in enumerate(p["resolved"][clip]["segments"]):
        if i in d.get("removed", []): continue
        n = d.get("nudge", {}).get(str(i), {}); s, e = round(x["s"] + n.get("ds", 0), 2), round(x["e"] + n.get("de", 0), 2); s0 = s
        if out and ps <= s < out[-1][2]:
            if e <= out[-1][2]: continue
            s = out[-1][2]
        out.append((i, s, e)); ps = s0
    return out


def eff_segs(p, clip): return [(s, e) for _, s, e in flow(p, clip)]


def eff_idx(p, clip):
    d = p["decisions"].get(clip, {}); R = p["resolved"][clip]["segments"]; out = []
    for i, s, e in flow(p, clip):
        x = R[i]; out.append((None, None) if str(i) in d.get("nudge", {}) or x.get("i0") is None or x.get("i1") is None or round(x["s"], 2) != s else (x["i0"], x["i1"]))
    return out


def log_decision(a, p, clip, action, **kw):
    r = p["resolved"].get(clip, {})
    row = {"time": now(), "project": Path(p["source"]).name, "clip": clip, "kind": r.get("kind"), "action": action,
           "why": r.get("why"), "applied": r.get("applied"), "flags": r.get("flags"), "length": r.get("total"), **kw}
    ED.mkdir(exist_ok=True)
    with open(ED / "decisions.jsonl", "a", encoding="utf-8") as f: f.write(json.dumps(row, ensure_ascii=False) + "\n")
    p["decisions"].setdefault(clip, {}).setdefault("log", []).append(row)


def cmd_decide(a):
    p = load(a)
    d = p["decisions"].setdefault(a.clip, {})
    if a.action in ("include", "approve"): d["include"] = True
    elif a.action in ("exclude", "reject"): d["include"] = False
    elif a.action == "rename": d["name"] = a.value
    if a.action == "approve": d["approved_cuts"] = eff_segs(p, a.clip)
    log_decision(a, p, a.clip, a.action, reason=a.reason, scope=a.scope, value=a.value)
    save(a, p); print("logged", a.action, a.clip)


# ---------------------------------------------------------------- xml (FCP7 xmeml v4, confirmed importing in Premiere)
def build_xml(a, p, out, xd=None, only=None):
    xd = xd or out  # videos are referenced in `out`; the two XML files are written to `xd`; `only` = names of exported videos that may go into "Cut clips" (None = every one that exists)
    fps = round(p["fps"]); rate = f"<rate><timebase>{fps}</timebase><ntsc>FALSE</ntsc></rate>"
    source_size, SRATE = (p["width"], p["height"]), p["sample_rate"]
    url = lambda x: "file://localhost/" + urllib.parse.quote(str(x).replace("\\", "/")).replace("%3A", "%3a")
    fr = lambda s: round(s * fps)

    def fdef(fid, path, frames, size=source_size):
        w, h = size
        return (f'<file id="{fid}"><name>{escape(Path(path).name)}</name><pathurl>{url(path)}</pathurl>{rate}<duration>{frames}</duration>'
                f'<media><video><samplecharacteristics>{rate}<width>{w}</width><height>{h}</height><anamorphicflag>FALSE</anamorphicflag><pixelaspectratio>square</pixelaspectratio></samplecharacteristics></video>'
                f'<audio><samplecharacteristics><depth>16</depth><samplerate>{SRATE}</samplerate></samplecharacteristics><channelcount>2</channelcount></audio></media></file>')

    def trio(sid, i, name, fid, fd, total, start, fi, fo, label=""):
        lab = f"<labels><label2>{label}</label2></labels>" if label else ""
        res = []
        for kind, cid, tr in (("v", f"v-{sid}-{i}", None), ("a", f"a1-{sid}-{i}", 1), ("a", f"a2-{sid}-{i}", 2)):
            links = "".join(f'<link><linkclipref>{c}</linkclipref><mediatype>{m}</mediatype><trackindex>{ti}</trackindex><clipindex>{i}</clipindex></link>'
                            for c, m, ti in ((f"v-{sid}-{i}", "video", 1), (f"a1-{sid}-{i}", "audio", 1), (f"a2-{sid}-{i}", "audio", 2)))
            st = "" if tr is None else f'<sourcetrack><mediatype>audio</mediatype><trackindex>{tr}</trackindex></sourcetrack>'
            res.append(f'<clipitem id="{cid}"><name>{escape(name)}</name><enabled>TRUE</enabled><duration>{total}</duration>{rate}'
                       f'<start>{start}</start><end>{start + fo - fi}</end><in>{fi}</in><out>{fo}</out>{lab}'
                       f'{fd if kind == "v" else chr(60) + "file id=" + chr(34) + fid + chr(34) + "/>"}{st}{links}</clipitem>')
        return res

    def seq(sid, name, total, v, a1, a2, mk="", v2="", *, size=source_size):
        w, h = size
        return (f'<sequence id="{sid}"><name>{escape(name)}</name><duration>{total}</duration>{rate}'
                f'<timecode>{rate}<string>00:00:00:00</string><frame>0</frame><displayformat>NDF</displayformat></timecode>'
                f'<media><video><format><samplecharacteristics>{rate}<width>{w}</width><height>{h}</height><anamorphicflag>FALSE</anamorphicflag><pixelaspectratio>square</pixelaspectratio></samplecharacteristics></format>'
                f'<track>{v}</track>{"<track>" + v2 + "</track>" if v2 else ""}</video><audio><track>{a1}</track><track>{a2}</track></audio></media>{mk}</sequence>')

    wrap = lambda s: '<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n<xmeml version="4">' + s + "</xmeml>"
    names = [c for c in p["resolved"] if p["decisions"].get(c, {}).get("include", True)]
    seqs, spans = [], []
    for n, c in enumerate(names, 1):
        f = out / f"{eff_name(p, c)}.mp4"
        segs = eff_segs(p, c)
        spans += [(fr(s), fr(e), n, eff_name(p, c), i) for i, (s, e) in enumerate(segs, 1)]
        if not f.exists() or (only is not None and eff_name(p, c) not in only): continue
        info = probe(f)
        frames, size = fr(info["duration"]), (info["width"], info["height"])
        v, a1, a2 = trio(f"c{n}", 1, eff_name(p, c), f"file-c{n}", fdef(f"file-c{n}", f, frames, size), frames, 0, 0, frames)
        t, mk = 0, ""
        for i, (s, e) in enumerate(segs, 1):
            if i > 1: mk += f'<marker><comment>source {mt(s)}-{mt(e)}</comment><name>Join {i - 1}-{i}</name><in>{t}</in><out>-1</out></marker>'
            t += fr(e - s)
        seqs.append(seq(f"c{n}", eff_name(p, c), frames, v, a1, a2, mk, size=size))
    if seqs: (xd / "Cut clips.xml").write_text(wrap("".join(seqs)), encoding="utf-8")
    total = fr(p["duration"]); cuts = sorted({0, total} | {x for s in spans for x in s[:2]})
    LABELS = ["Forest", "Cerulean", "Mango", "Violet"]; v, a1, a2 = [], [], []
    fd = fdef("file-src", p["source"], total)
    for k, (x, y) in enumerate(zip(cuts, cuts[1:]), 1):
        hit = [s for s in spans if s[0] <= x and y <= s[1]]
        nm = " + ".join(f"KEPT · {h[3]} #{h[4]}" for h in hit) if hit else "REMOVED"
        t = trio("src", k, nm, "file-src", fd if k == 1 else '<file id="file-src"/>', total, x, x, y, LABELS[hit[0][2] % 4] if hit else "")
        v.append(t[0]); a1.append(t[1]); a2.append(t[2])
    (xd / "Original livestream with cuts.xml").write_text(
        wrap(seq("src", "Original livestream with cuts", total, "".join(v), "".join(a1), "".join(a2))), encoding="utf-8")


def read_premiere_xml(text, source):
    """The cuts in a Premiere "Final Cut Pro XML" export, as clips of the original livestream: [{"name", "segs": [(start, end)], "cutview": bool}], times in seconds of the source file.
    Only video pieces that use the livestream file count. In a sequence made by "Original livestream with cuts" the pieces called "KEPT · <clip> #n" are grouped by clip (REMOVED ones are
    ignored); any other sequence is one clip, named like the sequence."""
    import xml.etree.ElementTree as ET
    root = ET.fromstring(text); want = Path(source).name.lower()
    fname, ffps = {}, {}
    rate = lambda el: (lambda r: None if r is None or not r.findtext("timebase") else float(r.findtext("timebase")) * (1000 / 1001 if (r.findtext("ntsc") or "").upper() == "TRUE" else 1))(el.find("rate"))
    for f in root.iter("file"):
        u = f.findtext("pathurl"); nm = (urllib.parse.unquote(u).replace("\\", "/").rsplit("/", 1)[-1] if u else f.findtext("name") or "").lower()
        if f.get("id") and nm: fname[f.get("id")] = nm; ffps[f.get("id")] = rate(f) or ffps.get(f.get("id"))
    nested = {id(s) for ci in root.iter("clipitem") for s in ci.iter("sequence")}  # a sequence nested in another is listed on its own anyway
    groups = {}
    for sq in root.iter("sequence"):
        if id(sq) in nested: continue
        sname, sfps = (sq.findtext("name") or "Sequence").strip(), rate(sq) or 30.0; best = []
        for tr in sq.findall("media/video/track"):
            items = []
            for ci in tr.findall("clipitem"):
                f = ci.find("file"); fid = f.get("id") if f is not None else None
                if fid is None or fname.get(fid) != want or (ci.findtext("enabled") or "TRUE").upper() == "FALSE": continue
                try: st, en, i, o = (int(float(ci.findtext(k))) for k in ("start", "end", "in", "out"))
                except (TypeError, ValueError): continue
                cf = rate(ci) or ffps.get(fid) or sfps
                if st < 0 or i < 0 or o <= i: continue  # inside a transition / not a real cut
                if en >= 0 and abs((en - st) / sfps - (o - i) / cf) > .1: continue  # a speed change: the times would not be the livestream's
                items.append((st / sfps, (en if en >= 0 else st + (o - i)) / sfps, i / cf, o / cf, (ci.findtext("name") or "").strip()))
            if len(items) > len(best): best = items
        best.sort()
        cutview = any(x[4].startswith("KEPT · ") or x[4] == "REMOVED" for x in best)
        for ts, te, s, e, nm in best:
            for who in (re.findall(r"KEPT · (.+?) #\d+", nm) if cutview else [sname]):
                g = groups.setdefault(who, {"segs": [], "cutview": cutview, "tend": None})
                if g["segs"] and g["tend"] is not None and abs(ts - g["tend"]) < .05 and abs(s - g["segs"][-1][1]) < .05: g["segs"][-1] = (g["segs"][-1][0], round(e, 2))  # a split with nothing moved is one piece
                else: g["segs"].append((round(s, 2), round(e, 2)))
                g["tend"] = te
    return [{"name": n, "segs": g["segs"], "cutview": g["cutview"]} for n, g in groups.items() if g["cutview"] or n != "Original livestream with cuts"]


def export_xml(a, dest):
    """Writes the Premiere XML for the cuts as they are now, without rendering anything. "Original livestream with cuts" is always complete; "Cut clips" only holds videos already
    in `dest` that still match the current cuts and adjustments (a video rendered before you changed the clip would show the old version)."""
    p = load(a); out = Path(dest); names = [c for c in p["resolved"] if p["decisions"].get(c, {}).get("include", True)]
    if not names: raise ValueError("no clips ticked")
    fresh, stale = set(), []
    for c in names:
        n = eff_name(p, c); last = next((x for h in reversed(p["history"]) for x in h["clips"] if x["name"] == n), None)
        if (out / f"{n}.mp4").exists() and last and last["key"] == clip_key(p, c, last["enc"]): fresh.add(n)
        elif (out / f"{n}.mp4").exists(): stale.append(n)
    xd = out / "XML"; xd.mkdir(parents=True, exist_ok=True)
    build_xml(a, p, out, xd, fresh)  # an older "Cut clips.xml" is left alone when no video matches
    return {"dir": str(xd), "cut_clips": bool(fresh), "clips": len(names), "videos": len(fresh), "stale": stale}


# ---------------------------------------------------------------- export
def card_title(p, c):  # what the title card says (the same text the video file is named after, without the characters Windows does not allow)
    return raw_name(p, c)


def card_icon(p, c, override=None):
    """Use only an explicitly selected title icon, including for older projects."""
    icon = p["decisions"].get(c, {}).get("icon") if override is None else override
    icon = (icon or "").strip()
    return icon if icon.casefold() not in ("", "none", "auto") else None


def card_opts(p, c):  # icon size (fraction of the frame width), and how far it is moved sideways / up-down (fractions of the frame)
    return cdef(p, c, "isize", .28), cdef(p, c, "ix", 0.0), cdef(p, c, "iy", 0.0), cdef(p, c, "isx", 1.0), cdef(p, c, "isy", 1.0)


def write_titles(p, out):
    """Shorts need no SRT; they need the list of titles (the clip names) to paste into the post or the title card."""
    names = [" ".join(card_title(p, c).split()) for c in p["resolved"] if p["decisions"].get(c, {}).get("include", True)]  # one line each, even when the card has two
    (out / "Shorts titles.txt").write_text("\n".join(f"{i}. {n}" for i, n in enumerate(names, 1)) + "\n", encoding="utf-8")


def burn(p, c):  # a Short's title card is burned into the exported video unless it is switched off in the Title tab
    return p["mode"] == "vertical" and p["decisions"].get(c, {}).get("card", True)


def cdef(p, c, k, t, dflt="card_default"):
    """One title card (or picture frame) setting: the clip's own value, else the stream's default (the "Make default" button, stored under `dflt`), else the template value t."""
    v = p["decisions"].get(c, {}).get(k)
    if v is None: v = (p.get(dflt) or {}).get(k)
    return t if v is None else v


def frame_of(p, c):
    """Whole-picture offsets as fractions of the frame, and scale around the center."""
    return tuple(cdef(p, c, k, t, "frame_default") for k, t in (("fx", 0.0), ("fy", 0.0), ("fs", 1.0)))


def frame_graph(p, c, src):
    """ffmpeg filter (text to append, label of the result) that scales the picture and lays it on a black frame of the original size, like the preview does. Nothing to do when the picture is as recorded."""
    fx, fy, fs = frame_of(p, c)
    if (fx, fy, fs) == (0.0, 0.0, 1.0): return "", src
    vw, vh = p["width"], p["height"]; w, h = round(vw * fs) // 2 * 2, round(vh * fs) // 2 * 2
    x, y = round((vw - w) / 2 + fx * vw), round((vh - h) / 2 + fy * vh)
    return (f";color=c=black:s={vw}x{vh}:r={p['fps']:.6f}[fb];[{src}]scale={w}:{h}:flags=lanczos,setsar=1[fp];[fb][fp]overlay=x={x}:y={y}:shortest=1,format=yuv420p[fr]"), "fr"


def card_move(p, c):  # where the whole card sits: moved from the template position, as fractions of the frame width / height
    return cdef(p, c, "cx", 0.0), cdef(p, c, "cy", 0.0)


def card_scale(p, c): return cdef(p, c, "cs", 1.0)  # size of the whole card, kept at its top centre


def blurs(p, c):  # blur boxes hiding private details: [{x, y, w, h, s}], all as fractions of the frame (x, y = top left), s = strength 1-100
    return p["decisions"].get(c, {}).get("blurs") or []


def blur_graph(p, c, src="v0"):
    """ffmpeg filters that blur this clip's boxes on the video stream `src` (before the title card goes on). Returns (filter text to append, label of the result).
    A box with t0/t1 (source seconds of the segment it was made for) is only blurred while that part plays; without them, the whole clip.
    Strength s is a gaussian sigma of s/100 * 4% of the frame height; feather f (0-100) fades the edge over up to half the box's short side. The preview uses the same rules."""
    vw, vh = p["width"], p["height"]; g, cur, n = "", src, 0
    segs, offs, o = eff_segs(p, c), [], 0.0
    for s, e in segs: offs.append(o); o += e - s  # where each segment starts in the exported clip
    for b in blurs(p, c):
        en = ""
        if b.get("t0") is not None:
            win = [(max(0.0, offs[i] - .08), offs[i] + e - s + .08) for i, (s, e) in enumerate(segs) if min(e, b["t1"]) - max(s, b["t0"]) > .1]  # every segment the box overlaps, whole, plus a safety margin of 2 frames each side, so a trimmed or rounded edge can never show an unblurred frame (the margin may blur a frame of the neighbouring part)
            if not win: continue  # its segment was cut away
            en = ":enable='" + "+".join(f"between(t,{x:.3f},{z:.3f})" for x, z in win) + "'"
        x, y = int(round(b["x"] * vw)) // 2 * 2, int(round(b["y"] * vh)) // 2 * 2
        w, h = max(2, min(int(round(b["w"] * vw)), vw - x) // 2 * 2), max(2, min(int(round(b["h"] * vh)), vh - y) // 2 * 2)
        sg, fe = max(1.0, b["s"] / 100 * .04 * vh), (b.get("f") or 0) / 100 * min(w, h) / 2
        # the soft edge is a mask drawn ONCE (one frame, then repeated): a per-pixel filter on every frame made exports run at a third of real time
        if fe >= 1:
            mask = (f";color=c=white:s={w}x{h}:r=30,format=gray,trim=end_frame=1,geq=lum='255*min(1,min(X+.5,W-X-.5)/{fe:.2f})*min(1,min(Y+.5,H-Y-.5)/{fe:.2f})',loop=loop=100000:size=1:start=0,setpts=N/30/TB[mk{n}]"
                    f";[kk{n}][mk{n}]alphamerge[bk{n}]")
            g += f";[{cur}]split[bb{n}][bc{n}];[bc{n}]crop={w}:{h}:{x}:{y},gblur=sigma={sg:.1f}:steps=2{en},format=yuv420p[kk{n}]{mask};[bb{n}][bk{n}]overlay={x}:{y}:shortest=1{en}[bl{n}]"
        else:
            g += f";[{cur}]split[bb{n}][bc{n}];[bc{n}]crop={w}:{h}:{x}:{y},gblur=sigma={sg:.1f}:steps=2{en}[bk{n}];[bb{n}][bk{n}]overlay={x}:{y}{en}[bl{n}]"
        cur = f"bl{n}"; n += 1
    return g, cur


def vol(p, c):  # loudness of the clip in the export, 1 = as recorded (set with the volume slider under the preview)
    v = p["decisions"].get(c, {}).get("vol"); return 1.0 if v is None or abs(v - 1) < .005 else float(v)


WORDS = {}  # word transcript of the last project read: {"k": (file, modified time), "w": [[word, start, end], ...]}


def words_of(p):  # the word transcript [[word, start, end], ...] of a project read with load(), else None
    d = getattr(p, "dir", None); f = d and d / ".cache" / "words.json"
    if not f or not f.exists(): return None
    k = (str(f), f.stat().st_mtime_ns)
    if WORDS.get("k") != k: WORDS.update(k=k, w=json.loads(f.read_text()))
    return WORDS["w"]


BROLLS = {}  # the B-roll plan of the last project asked: {"k": what it was made from, "v": {clip: [cards]}}


def clip_time(p, c, src, *, near=None, snap=False):
    """Second of the Short at a second of the source video, or None when that moment is cut out."""
    return motions.edited_at(eff_segs(p,c),src,near=near,snap=snap)


def clip_source_at(segs, elapsed):
    """Map elapsed playback time back to the kept source segment, including a cut boundary."""
    for s, e in segs:
        length = round(e - s, 2)
        if elapsed < length: return round(s + elapsed, 2)
        elapsed = round(elapsed - length, 2)
    return segs[-1][1]


def keyword_broll(p, c):
    """Legacy filename matching, with one use of each asset across the included clips."""
    import broll
    inc = [x for x, r in p["resolved"].items() if broll_matches_names(r) and p["decisions"].get(x, {}).get("include", True)]
    skip = p.get("broll_skip", {})
    w = words_of(p)
    if not w: return []
    k = json.dumps([str(p.dir), WORDS["k"], inc, [eff_segs(p, x) for x in inc], [(f, os.path.getmtime(f)) for f in broll.assets().values()], broll.ALIASES.exists() and os.path.getmtime(broll.ALIASES), skip])
    if BROLLS.get("k") != k:
        used, plan = set(), {}
        for x in inc:
            plan[x] = broll.find(p, x, w, used, skip.get(x, []))
            used.update(y["file"] for y in plan[x])
        BROLLS.update(k=k, v=plan)
    if c in BROLLS["v"]: return BROLLS["v"][c]
    used = {y["file"] for v in BROLLS["v"].values() for y in v}
    return broll.find(p, c, w, used, skip.get(c, []))


def broll_card(p, c, file, start, duration, minimum, *, near=None):
    """Map source time to playback time and allow the shot to span cuts in the clip."""
    import broll
    at = clip_time(p, c, start, near=near)
    if at is None: return None
    dur = round(min(duration, sum(e - s for s, e in eff_segs(p, c)) - at[0], broll.seconds(file)), 2)
    if dur >= minimum:
        return {"t": round(at[0], 2), "src": start, "dur": dur, "file": file, "name": Path(file).stem}


def broll_matches_names(resolved):
    return "broll" not in resolved or resolved.get("broll_match_names", False)


def manual_broll(p, c):
    import broll
    manual = []
    for i, m in enumerate(p.get("broll_add", {}).get(c, [])):
        if not broll.media_file(m["file"]): continue
        card = broll_card(p, c, m["file"], m["src"], m["dur"], .01, near=m.get("t"))
        if card: manual.append({**card, "manual": True, "manual_id": i, "key": f"manual:{m.get('id', f'legacy-{i}')}"})
    return manual


def broll_of(p, c, *, include_hidden=False):
    """Return the same B-roll placement list for Shorts preview, timeline and FFmpeg export."""
    if p["mode"] != "vertical" or (not include_hidden and not p.get("broll", False)): return []
    import broll
    files = broll.assets()
    groups = broll.variant_groups(files)
    resolved = p["resolved"][c]
    planned = []
    edits = p["decisions"].get(c, {}).get("broll_plan_edits", {})
    for i, entry in enumerate(resolved.get("broll", [])):
        times = edits.get(str(i), entry)
        group = groups.get(broll.family(entry["file"]), [])
        file = broll.pick_variant(p, c, (files[name] for name in group))
        if not times or not file: continue
        card = broll_card(p, c, file, times["start"], times["end"] - times["start"], .01, near=times.get("t"))
        if card: planned.append({**card, "plan_id": i, "anchor": entry["anchor"]})
    matching = keyword_broll(p, c) if broll_matches_names(resolved) else []
    keep, seen = [], set()
    for x in sorted(manual_broll(p, c), key=lambda x: x["t"]) + sorted(planned, key=lambda x: x["t"]) + matching:
        key = x.get("key") or f"auto:{broll.family(x['file'])}"
        if key in seen or any(x["t"] < round(o["t"] + o["dur"], 2) and o["t"] < round(x["t"] + x["dur"], 2) for o in keep): continue
        keep.append({**x, "key": key, "position": broll_pos(p, c, key)})
        seen.add(key)
    return sorted(keep, key=lambda x: x["t"])


LUTS = Path(os.environ.get("CLIP_LUTS", r"D:\VIDEO EDITING Items\BG and Overlay\LUTs\AUX Luts"))  # .cube colour looks to pick from


def broll_pos(p, c=None, key=None):
    """Use a shot's saved placement, with the project's legacy placement as its default."""
    positions = p.get("decisions", {}).get(c, {}).get("broll_positions", {})
    b = positions.get(key) or p.get("broll_pos") or {}
    return b.get("x", 0.0), b.get("y", 0.0), b.get("scale", b.get("w", .82) / .82)


def lut_raw(p, c):  # the look of one clip: its own (d["lut"], {} = no look) or else the default of the stream (p["lut"])
    d = p["decisions"].get(c, {})
    return d["lut"] if "lut" in d else p.get("lut")


def lut_of(p, c):  # (file, strength 0-1) of the colour look put over a clip, or None
    L = lut_raw(p, c)
    return (L["file"], max(0.0, min(1.0, float(L.get("mix", 1.0))))) if L and L.get("file") and Path(L["file"]).is_file() and L.get("mix", 1.0) > 0 else None


def lut_graph(p, c, src):
    """ffmpeg filter (text to append, label of the result) that applies the colour look to the picture; a strength below 100% blends it with the original. Nothing to do without a look."""
    L = lut_of(p, c)
    if not L: return "", src
    f, mix = L; f = f.replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
    if mix >= .995: return f";[{src}]lut3d=file='{f}'[vl]", "vl"
    return f";[{src}]split[lo][ls];[ls]lut3d=file='{f}'[lg];[lg][lo]blend=all_mode=normal:all_opacity={mix:.3f}[vl]", "vl"


BROLL_SFX = HERE / "sfx" / "UI sfx 03.mp3"  # the sound where a B-roll card appears, mixed in the same way
BROLL_SFX_GAIN = 0.25  # (this file is a little louder than pop.mp3, so a little lower)


def intro_zoom(p, c):
    return p["decisions"].get(c, {}).get("intro_zoom", True)


def clip_key(p, c, enc):  # same key = same cut from the same file made the same way (enc = True/False for GPU/CPU encode, "copy" for no re-encode): nothing to redo
    d = p["decisions"].get(c, {}); card = [card_title(p, c), card_icon(p, c) or "none", card_opts(p, c), card_move(p, c), card_scale(p, c), d.get("cardsec") or 0] if burn(p, c) else None  # a changed title, icon or position means a new burn
    brs = broll_of(p, c)
    framing = broll_pos(p)
    bkey = ["broll-fullscreen", [(x["t"], x["dur"], x["file"], os.path.getmtime(x["file"])) for x in brs], framing,
            BROLL_SFX_GAIN, BROLL_SFX.exists() and os.path.getmtime(BROLL_SFX)]
    if any(x["position"] != framing for x in brs): bkey.append([x["position"] for x in brs])
    k = [eff_segs(p, c), p["source"], os.path.getsize(p["source"]), enc] + ([card] if card else []) + ([["vol", vol(p, c)]] if vol(p, c) != 1 else []) + ([["blur", blurs(p, c)]] if blurs(p, c) else []) + ([["frame", frame_of(p, c)]] if frame_of(p, c) != (0.0, 0.0, 1.0) else []) + ([bkey] if brs else []) + ([["lut", lut_of(p, c), os.path.getmtime(lut_of(p, c)[0])]] if lut_of(p, c) else [])  # unchanged clips keep their old key
    if intro_zoom(p,c): k.append(["composition-zoom", .8, .1, 1])
    track = music.signature(p,c)
    if track: k.append(track)
    style = captions.style(p,c)
    if style["enabled"]: k.extend([style,caption_rows(p,c)])
    if d.get("motions"):
        k.append(motions.export_signature(clip_motions(p, c)))
    target = long_export_size(p)
    if target == (1080, 1920): k.append(["output_size", target])
    return hashlib.md5(json.dumps(k, sort_keys=True).encode()).hexdigest()[:12]


def long_export_size(p):
    if p["mode"] == "landscape":  # the project mode describes the workflow, regardless of the source orientation
        return (1080, 1920) if p["height"] > p["width"] else (1920, 1080)


def clip_motions(p, c):
    if not p["decisions"].get(c, {}).get("motions"):
        return []
    return motions.resolve(p, c, eff_segs(p, c), words_of(p))


def caption_rows(p,c,placements=None):
    words = words_of(p)
    if not words: raise ValueError("Generate the word transcript before exporting captions.")
    placements = clip_motions(p,c) if placements is None else placements
    windows = [w for item in placements if not item.get("error") for w in item.get("caption_windows", [])]
    return captions.groups(words,eff_segs(p,c),captions.style(p,c),p.get("caption_edits",{}),windows)


def copy_ok(p, c):  # a stream copy is only possible for a clip that is one piece from start to end: no cut in the middle, nothing joined
    target = long_export_size(p)
    if target == (1080, 1920) and (target != (p["width"], p["height"]) or p.get("rotation")): return False
    return not intro_zoom(p,c) and not music.selected(p,c) and not p["decisions"].get(c, {}).get("motions") and not captions.style(p,c)["enabled"] and len(eff_segs(p, c)) == 1 and not burn(p, c) and vol(p, c) == 1 and not blurs(p, c) and frame_of(p, c) == (0.0, 0.0, 1.0) and not broll_of(p, c) and not lut_of(p, c)  # a burned-in title, a changed volume, a blur box, a moved picture, B-roll or a colour look needs a re-encode


def keyframe_before(src, t):
    """Time of the last video keyframe at or before t. A stream copy can only start on a keyframe, so it starts this much earlier than asked."""
    for back in (12, 40):
        out = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=pts_time,flags", "-read_intervals", f"{max(0, t - back)}%{t + .05}", "-of", "csv=p=0", src])
        ks = [float(x[0]) for x in (l.split(",") for l in out.splitlines()) if len(x) > 1 and "K" in x[1] and x[0] not in ("", "N/A") and float(x[0]) <= t + .02]
        if ks: return max(ks)
    return t


def cmd_export(a):
    p = load(a); proj = pdir(a); out = Path(a.dest) if a.dest else default_dest(a.folder, p.get("mode")); src = p["source"]  # ORIGINAL footage, never the proxy
    out.mkdir(parents=True, exist_ok=True)  # --dest: videos, SRTs and XML go there; project.json stays in the project folder
    want = (json.loads(a.clips) if a.clips.startswith("[") else a.clips.split(",")) if a.clips else None
    held = {}
    selected = {}
    for name, record in p["resolved"].items():
        if want is not None and name not in want: continue
        decision = p["decisions"].get(name, {})
        if not decision.get("include", True): continue
        cuts = [list(pair) for pair in eff_segs(p, name)]
        if cuts and (cuts == record.get("checked_cuts") or cuts == decision.get("approved_cuts")):
            selected[name] = record
        else:
            held[name] = record.get("needs_call") or ["Resolve or approve the current cut"]
            print(f"Held: {name} - {held[name]}", flush=True)
    (proj / "export-review.json").write_text(json.dumps(held, indent=2, ensure_ascii=False), encoding="utf-8")
    p["resolved"] = selected
    fast = set(json.loads(a.copy) if a.copy else [])  # clips to copy without re-encoding (only those that are one piece)
    tcd, xmd = out / "Title cards", out / "XML"
    cues = parse_srt(p["srt"]) if p.get("srt") else []
    long_size = long_export_size(p)
    done = []
    for c in p["resolved"]:
        if want and c not in want: continue
        if not p["decisions"].get(c, {}).get("include", True): continue
        name, segs = eff_name(p, c), eff_segs(p, c)
        dst = out / f"{name}.mp4"
        use_copy = c in fast and not p["resolved"][c].get("checked_cuts") and copy_ok(p, c); enc_label = "copy" if use_copy else bool(a.nvenc)
        key = clip_key(p, c, enc_label)
        last = next((h for h in reversed(p["history"]) for x in h["clips"] if x["name"] == name), None)
        if dst.exists() and not a.force and last and any(x["name"] == name and x["key"] == key for x in last["clips"]):
            print(f"skip (unchanged): {name}", flush=True); done.append({"name": name, "key": key, "file": str(dst), "secs": last["clips"][0]["secs"], "enc": enc_label}); continue
        prog = proj / ".cache" / "ffprog.txt"; prog.parent.mkdir(exist_ok=True); prog.write_text("")
        tmp = out / f"{name}.partial.mp4"; early = 0.0
        card_png = None
        if p["mode"] == "vertical":  # the transparent title card: saved beside the videos, and burned into the video when it is switched on
            try:
                import titlecard
                tcd.mkdir(exist_ok=True); card_png = tcd / f"{name} title.png"
                titlecard.save(card_png, card_title(p, c), card_icon(p, c), *card_opts(p, c))
            except Exception as ex: print(f"title card skipped: {ex}", flush=True); card_png = None
        burn_it = bool(card_png) and burn(p, c)
        print(f"working: {name}|{sum(e - s for s, e in segs):.1f}", flush=True)  # the review screen reads this for its progress bar
        try:
            if use_copy:
                s0, e0 = segs[0]; k = keyframe_before(src, s0); early = s0 - k
                try:  # no re-encode: starts on the keyframe before the start (up to `early` seconds sooner), ends exactly
                    subprocess.run(["ffmpeg", "-v", "error", "-nostats", "-progress", str(prog), "-y", "-ss", f"{k + .01:.3f}", "-i", src, "-t", f"{e0 - k:.3f}", "-map", "0:v:0", "-map", "0:a:0?",
                                    "-c", "copy", "-avoid_negative_ts", "make_zero", "-movflags", "+faststart", str(tmp)], check=True)
                except subprocess.CalledProcessError:  # e.g. an audio format mp4 cannot hold: do this clip the normal way
                    print(f"copy failed for {name}, re-encoding", flush=True); use_copy = False; enc_label = bool(a.nvenc); key = clip_key(p, c, enc_label)
            if not use_copy:
                f, ins = [], []
                for i, (s, e) in enumerate(segs):  # one input per part, each opened with -ss: ffmpeg jumps straight to it instead of decoding the file from the start (a part at 20 min took 12x longer)
                    d = e - s; ins += ["-ss", f"{s:.3f}", "-t", f"{d:.3f}", "-i", src]
                    f.append(f"[{i}:v]setpts=PTS-STARTPTS[v{i}];[{i}:a]asetpts=PTS-STARTPTS,"
                             f"afade=t=in:d=0.03,afade=t=out:st={d - .03:.3f}:d=0.03[a{i}]")
                if burn_it: ins += ["-i", str(card_png)]  # the title card follows the parts
                import broll
                brs = broll_of(p, c)
                sounds = [(BROLL_SFX, x["t"], BROLL_SFX_GAIN, 0, None) for x in brs] if BROLL_SFX.exists() else []
                placements = clip_motions(p, c)
                for item in placements:
                    for cue in item.get("sounds", []):
                        asset = motions.creation_media.asset_path(cue["sound"]["asset"])
                        sounds.append((asset, cue["t0"], 1, cue["sourceOffset"], cue["t1"]-cue["t0"]))
                sound_base = len(segs) + burn_it
                for sf, _, _, offset, length in sounds:
                    if length is not None:
                        ins += ["-ss", str(offset), "-t", str(length)]
                    ins += ["-i", str(sf)]
                bbase = sound_base + len(sounds)
                for x in brs:
                    image_options = ["-loop", "1", "-framerate", "30", "-t", f"{x['dur']:.3f}"] if broll.is_image(x["file"]) else []
                    ins += image_options + ["-i", x["file"]]
                am, sg = "a", ""
                if sounds:  # each sound starts with its B-roll shot, under the voice (mixed after the volume setting, so it stays a fixed step below the voice)
                    sg = "".join(f";[{sound_base + k}:a]aformat=channel_layouts={'stereo' if length is not None else 'mono'},volume={g},adelay={round(t * 1000)}:all=1[sx{k}]" for k, (_, t, g, _, length) in enumerate(sounds))
                    sg += f";[a]{''.join(f'[sx{k}]' for k in range(len(sounds)))}amix=inputs={len(sounds) + 1}:normalize=0:duration=first,alimiter=limit=0.97:level=0:latency=1[am]"; am = "am"
                fc = ";".join(f) + ";" + "".join(f"[v{i}][a{i}]" for i in range(len(segs))) + f"concat=n={len(segs)}:v=1:a=1[v0][" + ("a0];[a0]volume=%.3f%s[a]" % (vol(p, c), ",alimiter=limit=0.97:level=0" if vol(p, c) > 1 else "") if vol(p, c) != 1 else "a]")  # boosted: a limiter catches the peaks instead of hard clipping
                lg, vin = lut_graph(p, c, "v0"); fc += lg  # the colour look goes on the picture only, before anything is drawn on it
                bg, vin = blur_graph(p, c, vin); fc += bg  # blur boxes next, so the title card is drawn on top of them
                fg, vin = frame_graph(p, c, vin); fc += fg  # then the picture is moved / resized on the black frame (the blur boxes move with it), and the title card goes on top
                fc += sg
                if music.selected(p,c):
                    print("Preparing background music: " + name, flush=True)
                    music_index = ins.count("-i")
                    ins += ["-i", str(music.bed(p,c,segs))]
                    gain = music.level(p,c) * vol(p,c)
                    fc += (f";[{music_index}:a]volume={gain:.6f}[bed];[{am}][bed]amix=inputs=2:"
                           "duration=first:normalize=0,alimiter=limit=0.97:level=0:latency=1[mix]")
                    am = "mix"
                vw, vh = p["width"], p["height"]
                for k, x in enumerate(brs):
                    bx, by, size = x["position"]
                    sw, sh = broll.shape(x["file"])
                    scale = max(vw / sw, vh / sh) * size
                    cw, ch = (max(2, round(n * scale / 2) * 2) for n in (sw, sh))
                    t, dur = x["t"], x["dur"]
                    px, py = round(bx * vw), round(by * vh)
                    ramp = min(.22, dur / 2)
                    mix = f"clip(min(T,{dur}-T)/{ramp},0,1)"
                    fc += (f";[{bbase+k}:v]trim=duration={dur},setpts=PTS-STARTPTS,scale={cw}:{ch},setsar=1,format=yuv420p,split[sharp{k}][soft{k}]"
                           f";[soft{k}]gblur=sigma={max(1,cw*.014):.2f}[blur{k}]"
                           f";[sharp{k}][blur{k}]blend=all_expr='A*({mix})+B*(1-({mix}))',setpts=PTS-STARTPTS+{t:.4f}/TB[br{k}]"
                           f";[{vin}][br{k}]overlay=x=(W-w)/2+{px}:y=(H-h)/2+{py}:"
                           f"enable='gte(t,{t:.4f})*lt(t,{t+dur:.4f})':eof_action=pass[bo{k}]")
                    vin = f"bo{k}"
                if long_size == (1080, 1920):
                    fc += f";[{vin}]scale=1080:1920:force_original_aspect_ratio=decrease:force_divisible_by=2,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,setsar=1[v]"
                elif long_size: fc += f";[{vin}]scale=1920:1080,setsar=1[v]"
                elif burn_it:  # overlay the card, scaled to the video, moved by your drag; for the first `cardsec` seconds if set (0 = the whole clip)
                    cx, cy = card_move(p, c); cs = card_scale(p, c); sec = p["decisions"].get(c, {}).get("cardsec") or 0; vw, vh = p["width"], p["height"]
                    fc += (f";[{len(segs)}:v]scale={round(vw * cs)}:{round(vh * cs)},format=rgba[cd];[{vin}][cd]overlay=x={round((vw - vw * cs) / 2 + cx * vw)}:y={round(cy * vh)}" + (f":enable='lt(t,{sec})'" if sec else "") + "[v]")
                else: fc += f";[{vin}]null[v]"
                enc = ["-c:v", "h264_nvenc", "-cq", "19", "-preset", "p2"] if a.nvenc else ["-c:v", "libx264", "-crf", "18", "-preset", "fast"]
                thr = ["-threads", str(a.threads), "-filter_complex_threads", str(a.threads)] if a.threads else []  # fewer threads = quieter fans
                with TemporaryDirectory(prefix="clip-caption-") as work:
                    style = captions.style(p,c)
                    video_label = "[v]"
                    if p["decisions"].get(c, {}).get("motions"):
                        print("Rendering PT motion graphics: " + name, flush=True)
<<<<<<< HEAD
=======
                        placements = clip_motions(p, c)
>>>>>>> 378e9d3
                        fc = motions.composite(placements, long_size or (vw, vh), p.get("fps") or 30,
                                               sum(e-s for s,e in segs), Path(work) / "motion", ins, fc)
                        fc, am = motions.mix_sounds(placements, ins, fc, am)
                    if style["enabled"]:
                        fc += captions.render_filter(Path(work),caption_rows(p,c),style,long_size or (vw,vh),APPDATA/"caption-fonts")
                        video_label = "[captioned]"
                    if intro_zoom(p,c):
                        # Zoom the finished picture, including titles, motions, B-roll and captions.
                        length = max(1, (p.get("fps") or 30)*.8)
                        inset = f"(1-1/(1+0.1*pow(max(0,1-(on-1)/{length}),3)))/2"
                        fc += (f";{video_label}perspective=x0='W*{inset}':y0='H*{inset}':x1='W*(1-{inset})':y1='H*{inset}':"
                               f"x2='W*{inset}':y2='H*(1-{inset})':x3='W*(1-{inset})':y3='H*(1-{inset})':"
                               "eval=frame:enable='lt(t,0.8)'[intro]")
                        video_label = "[intro]"
                    for j,arg in enumerate(ins[:-1]):
                        if arg == "-i": ins[j+1] = str(Path(ins[j+1]).resolve())
                    subprocess.run(["ffmpeg", "-v", "error", "-nostats", "-progress", str(prog.resolve()), "-y", *thr, *ins, "-filter_complex", fc, "-map", video_label, "-map", f"[{am}]", *enc,
                                    "-c:a", "aac", "-b:a", "160k", str(tmp.resolve())], cwd=work if style["enabled"] else None,check=True)
            o = probe(tmp)
            want_size = (long_size if not use_copy else None) or (p["width"], p["height"])
            assert (o["width"], o["height"]) == want_size, "export size differs from the expected size"
            os.replace(tmp, dst)
        finally:
            tmp.unlink(missing_ok=True)
        row = {"name": name, "key": key, "file": str(dst), "secs": round(o["duration"], 1), "enc": enc_label}
        if use_copy: row["early"] = round(early, 2)
        if captions.style(p,c)["enabled"]:
            sc = [(s,e,text) for _,_,s,e,text in caption_rows(p,c,placements=[])]
            write_srt(out / f"{name}.srt",sc)
            row["srt"] = {"cues":len(sc),"words":sum(len(t.split()) for _,_,t in sc)}
        elif p["mode"] == "landscape" and o["duration"] >= 180 and cues:
            sc, total = srt_for_clip(cues, segs, eff_idx(p, c), p.get("srt_offset", 0.0))
            write_srt(out / f"{name}.srt", sc)
            row["srt"] = {"cues": len(sc), "words": sum(len(x[2].split()) for x in sc), "first": round(sc[0][0], 2), "last_end": round(sc[-1][1], 2), "clip_len": round(total, 2)}
        print(f"exported: {name}  {o['duration']:.1f}s" + (f"  (no re-encode, starts {early:.2f}s early)" if use_copy else "") + ("  (title burned in)" if burn_it else "") + (f"  ({len(blurs(p, c))} blur box{'es' if len(blurs(p, c)) != 1 else ''})" if blurs(p, c) else "") + (f"  srt {row['srt']['cues']} cues" if "srt" in row else ""), flush=True)
        done.append(row)
    if not a.no_xml and done: xmd.mkdir(exist_ok=True); build_xml(a, p, out, xmd); print("xml written")
    if not done: return print("nothing to export")
    if p["mode"] == "vertical": write_titles(p, out)
    p = load(a)
    p["history"].append({"time": now(), "source": src, "settings": ("nvenc" if a.nvenc else "libx264 crf18") + (f" + {sum(1 for x in done if x.get('enc') == 'copy')} no re-encode" if any(x.get("enc") == "copy" for x in done) else ""), "clips": done, "dest": str(out)})
    save(a, p)


def cmd_sheet(a):
    p = load(a); o = [f"# Cut sheet – {Path(p['source']).name}", "", f"{p['mode']} · {p['duration'] / 60:.1f} min · resolved {p.get('resolved_at', '')}", ""]
    for c, r in p["resolved"].items():
        o += [f"## {eff_name(p, c)}.mp4 – {r['total']:.0f} s", f"_{r['why']}_", "", "| # | Time | Length | Starts with | Ends with |", "|---|---|---|---|---|"]
        o += [f"| {i} | {mt(x['s'])} – {mt(x['e'])} | {x['e'] - x['s']:.0f}s | {x['first']} | {x['last']} |" for i, x in enumerate(r["segments"], 1)]
        o += ["", *[f"- FLAG: {f}" for f in r["flags"] + [f for x in r["segments"] for f in x["flags"]]], *[f"- Needs your call: {n}" for n in r["needs_call"]], ""]
    o += ["## Skipped", *[f"- {s['what']}: {s['reason']}" for s in p.get("skipped", [])]]
    (pdir(a) / "Cut sheet.md").write_text("\n".join(o), encoding="utf-8"); print("Cut sheet.md written")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    for n, fn, ex in (("new", cmd_new, ["--srt"]), ("prepare", cmd_prepare, ["--no-proxy"]), ("resolve", cmd_resolve, ["--only"]), ("sheet", cmd_sheet, []),
                      ("export", cmd_export, ["--clips", "--force", "--no-xml", "--nvenc", "--threads", "--dest", "--copy"]), ("decide", cmd_decide, []), ("proxy", cmd_proxy, []), ("transcribe", cmd_transcribe, [])):
        s = sp.add_parser(n); s.set_defaults(fn=fn); s.add_argument("folder"); s.add_argument("--out")
        for e in ex: s.add_argument(e, **({"action": "store_true"} if e in ("--force", "--no-xml", "--nvenc", "--no-proxy") else {"type": int, "default": 0} if e == "--threads" else {}))
        if n == "decide":
            s.add_argument("clip"); s.add_argument("action"); s.add_argument("--reason"); s.add_argument("--scope"); s.add_argument("--value")
    a = ap.parse_args(); a.fn(a)


if __name__ == "__main__":
    main()
