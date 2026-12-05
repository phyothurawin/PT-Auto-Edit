#!/usr/bin/env python
"""Review server: JSON API + byte-range video + ui.html, on localhost only. Reuses clip.py for every rule.
   python server.py [port]   (run.bat also opens the Edge app window)"""
import argparse, contextlib, copy, io, json, math, subprocess, time, os, re, sys, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from uuid import uuid4
import chatgpt_review
import captions
import motions
import codex_client
import broll, clip, icons, learn, titlecard

HERE = Path(__file__).resolve().parent
REDO = {}  # project out -> states that Undo stepped back over; any new change empties it
UNDO = {}  # project out -> [(clip, decisions of that clip before the change)]
LOCK = threading.Lock()  # project.json is read-modify-written per request; export saves it too


def registry():
    f = clip.APPDATA / "projects.json"
    return json.loads(f.read_text()) if f.exists() else []


VID, SUB, OUT_VID = (".mp4", ".mov", ".mkv"), (".srt", ".vtt"), (".mp4", ".mov", ".m4v", ".mkv")


def has_videos(d):
    try: return any(i.is_file() and i.suffix.lower() in VID for i in d.iterdir())
    except OSError: return False


def stream_done(folder):
    """A stream is done when its video sits in a Done folder: the one inside it (made by the Done button) or any Done folder above it under Livestreams."""
    f = Path(folder)
    try: parts = [x.lower() for x in f.resolve().relative_to(clip.LIVESTREAMS.resolve()).parts]
    except Exception: parts = []
    return "done" in parts or (f.is_dir() and not has_videos(f) and has_videos(f / "Done"))


def project_info(x):
    """Where one project stands, read from its own project.json (found by folder location, never by name): moved / not cut / cut / partly exported / exported / done."""
    info = {"missing": True, "state": "moved", "label": "Folder moved", "mark": "?", "uploaded": None, "clips": 0, "exported": 0, "dest": None}
    try:
        p = json.loads((Path(x["out"]) / "project.json").read_text(encoding="utf-8"))
        if not Path(p["source"]).exists(): return info
        todo = [c for c in p["resolved"] if p["decisions"].get(c, {}).get("include") is not False]
        done = {r["name"] for h in p.get("history", []) for r in h.get("clips", [])}
        n, m = sum(1 for c in todo if clip.eff_name(p, c) in done), len(todo)
        last = next((h.get("dest") for h in reversed(p.get("history", [])) if h.get("dest")), None)
        plan = (Path(x["out"]) / "plan.json").exists()
        state, label, mark = (("done", "Done", "✓") if stream_done(x["folder"]) else ("exported", f"Exported ({n} clips)", "●") if m and n >= m else ("partial", f"Partly exported ({n} of {m})", "◐") if n else
                              ("cut", f"Cut, not exported ({m} clips)", "○") if m else ("planned", "Plan ready, not cut", "○") if plan else ("setup", "Set up, no plan yet", "○"))
        return {**info, "missing": False, "state": state, "label": label, "mark": mark, "uploaded": p.get("uploaded"), "clips": m, "exported": n,
                "dest": last or str(clip.default_dest(x["folder"], p.get("mode"))), "mode": p.get("mode")}
    except Exception: return info


def project_missing(x): return project_info(x)["missing"]


def scan_streams():
    """Folders under Livestreams that hold a video (or whose video was moved into their own Done folder), so streams that never became a project are listed too."""
    found, skip = [], {"clips", "long clips", ".cache", "title cards", "xml", "backups"}
    def walk(d, depth):
        try: items = list(d.iterdir())
        except OSError: return
        if any(i.is_file() and i.suffix.lower() in VID for i in items) or (depth > 0 and has_videos(d / "Done")): return found.append(d)
        if depth < 4:
            for i in sorted(items):
                if i.is_dir() and i.name.lower() not in skip: walk(i, depth + 1)
    if clip.LIVESTREAMS.is_dir(): walk(clip.LIVESTREAMS, 0)
    return found


def where(folder):
    """Folder location shown to the user: relative to the Livestreams folder when it is inside it (Done / Oct 28 / TikTok Live), else the full path."""
    try: return " / ".join(Path(folder).resolve().relative_to(clip.LIVESTREAMS.resolve()).parts)
    except Exception: return str(folder)


def clip_folders():
    """The output folders (one per date) under Youtube Clips and TikTok Shorts, and whether each was uploaded: a .uploaded file inside it (older marks: the project's own)."""
    legacy = {}
    for x in registry():
        try:
            p = json.loads((Path(x["out"]) / "project.json").read_text(encoding="utf-8"))
            if p.get("uploaded"):
                for h in p.get("history", []):
                    if h.get("dest"): legacy[str(Path(h["dest"]).resolve()).lower()] = p["uploaded"]
        except Exception: pass
    rows = []
    for root, kind in ((clip.OUTPUT_YT, "YouTube clips"), (clip.OUTPUT_TT, "TikTok Shorts")):
        if not root.is_dir(): continue
        for d in root.iterdir():
            if not d.is_dir(): continue
            mk = d / ".uploaded"
            up = (mk.read_text(errors="replace").strip() or "yes") if mk.exists() else legacy.get(str(d.resolve()).lower())
            rows.append({"path": str(d), "name": d.name, "kind": kind, "videos": sum(1 for i in d.iterdir() if i.is_file() and i.suffix.lower() in OUT_VID), "uploaded": up or None, "mtime": d.stat().st_mtime})
    return sorted(rows, key=lambda r: -r["mtime"])


def tracker():
    """Upper part: every livestream folder and what was done with it, keyed by folder location. Lower part: the output folders (Clips and Shorts) and whether they were uploaded."""
    rows, seen = [], set()
    for x in registry():
        seen.add(str(Path(x["folder"]).resolve()).lower())
        rows.append({"folder": x["folder"], "out": x["out"], "name": Path(x["folder"]).name, "where": where(x["folder"]), **project_info(x)})
    for d in scan_streams():
        if str(d.resolve()).lower() in seen: continue
        dn = stream_done(d)
        rows.append({"folder": str(d), "out": None, "name": d.name, "where": where(d), "missing": False, "state": "done" if dn else "none", "label": "Done" if dn else "Not started", "mark": "✓" if dn else "○",
                     "uploaded": None, "clips": 0, "exported": 0, "dest": str(clip.default_dest(d))})
    for r in rows:
        f = Path(r["folder"])
        r["can_done"] = not r["missing"] and r["state"] != "done" and has_videos(f)
        try: r["mtime"] = f.stat().st_mtime if f.exists() else 0
        except OSError: r["mtime"] = 0
    return {"streams": sorted(rows, key=lambda r: -r["mtime"]), "clips": clip_folders()}


def output_child(path):
    """The folder as a Path, only when it is a date folder directly inside Youtube Clips or TikTok Shorts."""
    f = Path(path).resolve()
    if not f.is_dir() or f.parent not in (clip.OUTPUT_YT.resolve(), clip.OUTPUT_TT.resolve()): raise ValueError("Only the date folders inside Youtube Clips and TikTok Shorts can be marked.")
    return f


def set_uploaded(path, value):
    f = output_child(path); mk = f / ".uploaded"
    if value: mk.write_text(clip.now())
    else:
        mk.unlink(missing_ok=True)
        for x in registry():  # an older mark kept in the project
            try:
                a = argparse.Namespace(folder=x["folder"], out=x["out"]); p = clip.load(a)
                if p.get("uploaded") and any(h.get("dest") and Path(h["dest"]).resolve() == f for h in p.get("history", [])): p.pop("uploaded"); clip.save(a, p)
            except Exception: pass
    return {}


def open_folder(path):
    f = Path(path).resolve()
    roots = [clip.OUTPUT_YT, clip.OUTPUT_TT, clip.LIVESTREAMS] + [Path(x[k]) for x in registry() for k in ("folder", "out")]
    if not f.is_dir() or not any(r.resolve() in f.parents or r.resolve() == f for r in roots): raise ValueError("That folder does not exist yet.")
    subprocess.Popen(["explorer", str(f)])


def done_stream(folder):
    """The Done button: the stream's videos and subtitle files go into a Done folder inside the stream folder; a project there keeps working (its saved paths are updated). Never overwrites; undone again if a move fails."""
    import shutil
    f = Path(folder).resolve()
    projects = [x for x in registry() if Path(x["folder"]).resolve() == f]
    if not f.is_dir() or not (projects or clip.LIVESTREAMS.resolve() in f.parents): raise ValueError("That is not a livestream folder.")
    files = [i for i in f.iterdir() if i.is_file() and i.suffix.lower() in VID + SUB]
    if not any(i.suffix.lower() in VID for i in files): raise ValueError("No video in that folder (already done?).")
    dd = f / "Done"
    clash = [i.name for i in files if (dd / i.name).exists()]
    if clash: raise ValueError("The Done folder already has: " + ", ".join(clash))
    dd.mkdir(exist_ok=True); moved = []
    try:
        for i in files: shutil.move(str(i), str(dd / i.name)); moved.append(i)
    except Exception as e:
        for i in reversed(moved): shutil.move(str(dd / i.name), str(i))
        raise ValueError(f"Could not move {i.name} ({e}). Is it open in another program? Nothing was moved.")
    for reg in projects:
        if not (Path(reg["out"]) / "project.json").exists(): continue
        a = argparse.Namespace(folder=reg["folder"], out=reg["out"]); p = clip.load(a); names = {i.name for i in moved}
        for k in ("source", "srt", "audio"):
            if p.get(k) and Path(p[k]).parent.resolve() == f and Path(p[k]).name in names: p[k] = str(dd / Path(p[k]).name)
        clip.save(a, p)
    return {"moved": [i.name for i in moved], "to": str(dd)}


def relink(out, new_folder):
    """Reconnect a project whose files were moved: the livestream folder is chosen again, the saved paths are corrected, and the project list is updated.
    If that folder has no project of its own (no Clips folder) a new project is started there. Nothing is deleted or copied."""
    r = next((x for x in registry() if x["out"] == out), None)
    if not r: raise KeyError("unknown project")
    F = Path(new_folder.strip().strip('"'))
    if not F.is_dir(): raise ValueError("That folder does not exist.")
    old = r["folder"]
    keep = (Path(r["out"]) / "project.json").exists()  # project data stayed, only the video moved
    long_folder = Path(r["out"]).name == "Long Clips"
    new_out = Path(r["out"]) if keep else F / ("Long Clips" if long_folder else "Clips")
    reg = [x for x in registry() if x["out"] != r["out"] and Path(x["out"]) != new_out]
    if not (new_out / "project.json").exists():
        r2 = new_project(str(F), long_clips=long_folder)  # raises (and the old entry stays) when that folder has no video or .srt
        (clip.APPDATA / "projects.json").write_text(json.dumps([x for x in registry() if x["out"] != r["out"]], indent=1))
        return {**r2, "started": True}
    a = argparse.Namespace(folder=str(F), out=str(new_out)); p = clip.load(a)
    def swap(s):
        if not s or Path(s).exists(): return s
        if s.lower().startswith(old.lower()) and Path(str(F) + s[len(old):]).exists(): return str(F) + s[len(old):]
        return next((str(c) for c in (F / Path(s).name, F / "Done" / Path(s).name) if c.exists()), s)
    for k in ("source", "srt", "audio"): p[k] = swap(p.get(k))
    if not Path(p["source"]).exists(): raise ValueError(f"The video {Path(p['source']).name} is not in that folder.")
    for h in p.get("history", []):
        if h.get("dest") and h["dest"].lower().startswith(old.lower()): h["dest"] = str(F) + h["dest"][len(old):]
        for c in h.get("clips", []):
            if c.get("file") and c["file"].lower().startswith(old.lower()): c["file"] = str(F) + c["file"][len(old):]
    clip.save(a, p)
    reg.append({"folder": str(F), "out": str(new_out), "opened": clip.now()})
    (clip.APPDATA / "projects.json").write_text(json.dumps(reg, indent=1))
    return {"out": str(new_out), "started": False}


def args_for(out):
    r = next((x for x in registry() if x["out"] == out), None)  # only registered projects are reachable
    if not r: raise KeyError("unknown project")
    return argparse.Namespace(folder=r["folder"], out=r["out"], clips=None, force=False, no_xml=False, nvenc=False)


def payload(a):
    p, d = clip.load(a), clip.pdir(a)
    sf = d / ".cache" / "silence.json"
    fonts = {k:captions.family(f) for k,f in captions.imported(clip.APPDATA/"caption-fonts").items()}
    placements = {c: clip.clip_motions(p, c) for c in p["resolved"] if p["decisions"].get(c, {}).get("motions")}
    rows = {c:clip.caption_rows(p,c,placements.get(c, [])) for c in p["resolved"] if captions.style(p,c)["enabled"] and clip.words_of(p)}
    return {"music": {c:clip.music.signature(p,c) for c in p["resolved"]}, "motions": placements, "motion_defs": motion_defs([item for items in placements.values() for item in items]), "caption_fonts":fonts,"caption_rows":rows,"p": p, "cues": [[s, e, clip.clean(t)] for s, e, t in clip.parse_srt(p["srt"])] if p.get("srt") else [],
            "sil": json.loads(sf.read_text()) if sf.exists() else [], "proxy": (d / ".cache" / "proxy.mp4").exists(),
            "names": {c: clip.eff_name(p, c) for c in p["resolved"]}, "hist": history(p, d), "plan_newer": plan_newer(p, d), "default_dest": str(clip.default_dest(a.folder, p.get("mode"))),
            "words": json.loads((d / ".cache" / "words.json").read_text()) if (d / ".cache" / "words.json").exists() else []}


def pick_folder(file=False, kind=None, start=None):
    """Native Windows folder / file dialog. Runs in its own process so Tk never touches the server threads. kind "any" = a timestamp file of any type."""
    if kind == "music":
        code = "import tkinter as t, tkinter.filedialog as f; r=t.Tk(); r.withdraw(); r.attributes('-topmost',True); print(f.askdirectory(title='Choose background music folder'))"
        return {"folder":subprocess.check_output([sys.executable,"-X","utf8","-c",code],encoding="utf-8").strip()}
    if kind == "any":
        code = "import tkinter as t, tkinter.filedialog as f\nr = t.Tk(); r.withdraw(); r.attributes('-topmost', True)\nprint(f.askopenfilename(title='Choose the timestamp file from the other AI'))"
        return {"folder": subprocess.check_output([sys.executable, "-c", code]).decode().strip().replace("/", "\\")}
    if kind == "json":
        st = start if start and Path(start).is_dir() else ""
        code = "import tkinter as t, tkinter.filedialog as f\nr = t.Tk(); r.withdraw(); r.attributes('-topmost', True)\nprint(f.askopenfilename(title='Choose the plan.json file', initialdir=%r or None, filetypes=[('JSON file', '*.json'), ('All files', '*.*')]))" % st
        return {"folder": subprocess.check_output([sys.executable, "-c", code]).decode().strip().replace("/", "\\")}
    if kind == "font":
        code = "import tkinter as t, tkinter.filedialog as f; r=t.Tk(); r.withdraw(); r.attributes('-topmost',True); print(f.askopenfilename(filetypes=[('Font files','*.ttf *.otf')]))"
        return {"folder":subprocess.check_output([sys.executable,"-X","utf8","-c",code],encoding="utf-8").strip()}
    if kind == "video":
        code = "import tkinter as t, tkinter.filedialog as f\nr = t.Tk(); r.withdraw(); r.attributes('-topmost', True)\nprint(f.askopenfilename(title='Choose the livestream video', filetypes=[('Video', '*.mp4 *.mov *.mkv *.m4v *.webm')]))"
        return {"folder": subprocess.check_output([sys.executable, "-c", code]).decode().strip().replace("/", "\\")}
    if kind == "broll":
        st = start if start and Path(start).is_dir() else None
        patterns = " ".join(f"*{ext}" for ext in broll.EXT)
        code = ("import sys, tkinter as t, tkinter.filedialog as f\nsys.stdout.reconfigure(encoding='utf-8')\n"
                "r = t.Tk(); r.withdraw(); r.attributes('-topmost', True)\n"
                f"print(f.askopenfilename(title='Choose B-roll footage', initialdir={st!r}, filetypes=[('B-roll media', {patterns!r})]))")
        return {"folder": subprocess.check_output([sys.executable, "-c", code], encoding="utf-8").strip().replace("/", "\\")}
    st = Path(start) if start else None  # the dialog opens here (or in the nearest folder above it that exists), not in Documents
    while st and not st.is_dir() and st != st.parent: st = st.parent
    code = ("import tkinter as t, tkinter.filedialog as f\nr = t.Tk(); r.withdraw(); r.attributes('-topmost', True)\n"
            "print(f.askopenfilename(title='Choose the logo image', filetypes=[('Images', '*.png *.jpg *.jpeg *.webp')]) if " + repr(file) + " else f.askdirectory(title='Choose the folder for the exported videos' if " + repr(bool(start)) + " else 'Choose the folder containing the livestream video', initialdir=" + repr(str(st) if st and st.is_dir() else "") + " or None))")
    return {"folder": subprocess.check_output([sys.executable, "-c", code]).decode().strip().replace("/", "\\")}


def plan_of(a):
    f = clip.pdir(a) / "plan.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


EXPORTS = {}  # project out -> {"proc", "log", "at", "clips", "timer"}


def start_export(a, clips, nvenc=False, quiet=True, at=None, dest=None, copy=None):
    """Export in its own low-priority process so the screen stays usable and the PC stays quiet; `at` = "HH:MM" waits until then."""
    if not clips: raise ValueError("no clips ticked")
    dest = dest or str(clip.default_dest(a.folder, clip.load(a).get("mode")))  # never the original folder unless it is chosen on purpose
    old = EXPORTS.get(a.out)
    if old and ((old["proc"] and old["proc"].poll() is None) or old.get("timer")): raise ValueError("an export is already running or scheduled")
    log = clip.pdir(a) / "export.log"
    cmd = [sys.executable, str(HERE / "clip.py"), "export", a.folder, "--out", a.out, "--clips", json.dumps(clips)] + (["--copy", json.dumps(copy)] if copy else []) + (["--nvenc"] if nvenc else []) + (["--threads", "2"] if quiet else []) + (["--dest", dest] if dest else [])
    def go():
        EXPORTS[a.out].update(timer=None, proc=subprocess.Popen(cmd, stdout=open(log, "w"), stderr=subprocess.STDOUT, creationflags=0x4000 | 0x08000000))  # below normal priority, no console
    e = EXPORTS[a.out] = {"proc": None, "log": log, "at": at, "clips": clips, "timer": None, "copy": copy or [], "dest": dest or str(clip.pdir(a))}
    if at:
        import datetime
        h, m = map(int, at.split(":")); now = datetime.datetime.now(); t = now.replace(hour=h, minute=m, second=0, microsecond=0)
        if t <= now: t += datetime.timedelta(days=1)
        e["timer"] = threading.Timer((t - now).total_seconds(), go); e["timer"].daemon = True; e["timer"].start()
    else: go()


def export_status(a):
    e = EXPORTS.get(a.out)
    if not e: return {"state": "none"}
    st = "cancelled" if e.get("cancelled") else "scheduled" if e.get("timer") else "running" if e["proc"] and e["proc"].poll() is None else "done" if e["proc"] and e["proc"].returncode == 0 else "failed"
    txt = e["log"].read_text(errors="replace") if e["log"].exists() else ""; L = txt.splitlines()
    done = sum(1 for l in L if l.startswith(("exported:", "skip (unchanged)"))); cur = next((l[9:].rsplit("|", 1) for l in reversed(L) if l.startswith("working: ")), None)
    pct = 0.0
    pf = clip.pdir(a) / ".cache" / "ffprog.txt"
    if st == "running" and cur and pf.exists():  # ffmpeg's own progress: out_time_us of the clip being cut
        us = [l.split("=")[1] for l in pf.read_text(errors="replace").splitlines() if l.startswith("out_time_us=")]
        if us and us[-1].lstrip("-").isdigit() and float(cur[1]): pct = max(0.0, min(1.0, int(us[-1]) / 1e6 / float(cur[1])))
    return {"state": st, "at": e["at"], "clips": e["clips"], "log": txt[-600:], "total": len(e["clips"]), "done": done if st != "done" else len(e["clips"]),
            "current": cur[0] if cur and st == "running" else "", "pct": pct, "copy": len(e.get("copy", [])), "dest": e["dest"], "id": e["proc"].pid if e["proc"] else 0}


def cancel_export(a):
    """Stops a scheduled export, or kills a running one (the export process and the ffmpeg under it) and removes the half-written video."""
    e = EXPORTS.get(a.out)
    if not e: return
    if e.get("timer"): e["timer"].cancel(); e["timer"] = None; e["cancelled"] = True
    elif e["proc"] and e["proc"].poll() is None:
        e["cancelled"] = True; subprocess.run(["taskkill", "/F", "/T", "/PID", str(e["proc"].pid)], capture_output=True); e["proc"].wait(timeout=10)
        for f in Path(e["dest"]).glob("*.partial.mp4"):
            for _ in range(10):  # ffmpeg may need a moment to let go of the file
                try: f.unlink(missing_ok=True); break
                except PermissionError: time.sleep(.3)


KF = {}  # (source, start) -> keyframe time


def export_info(a):
    """Per ticked clip: can it be copied without re-encoding (one piece, no cut or join), and how much earlier would the copy start (keyframe)?"""
    p = clip.load(a); rows = []
    for c in p["resolved"]:
        if not p["decisions"].get(c, {}).get("include", True): continue
        segs = clip.eff_segs(p, c); r = {"clip": c, "title": clip.raw_name(p, c), "secs": round(sum(e - s for s, e in segs), 1), "fast": clip.copy_ok(p, c), "burn": clip.burn(p, c), "vol": clip.vol(p, c) != 1, "blur": bool(clip.blurs(p, c))}
        if r["fast"]:
            k = (p["source"], round(segs[0][0], 2)); KF[k] = KF.get(k) or clip.keyframe_before(p["source"], segs[0][0]); r["early"] = round(segs[0][0] - KF[k], 2)
        rows.append(r)
    return rows


JOBS = {}  # project out -> running resolve process


def extract_audio(video):
    """Audio of one livestream file, written beside it as <name>.mp3 (mono, small enough to upload to a transcription site). An mp3 already there is kept, never overwritten."""
    v = Path(video.strip().strip('"'))
    if not v.is_file(): raise ValueError("That video file does not exist.")
    mp3 = v.with_suffix(".mp3")
    if mp3.exists(): return {"audio": str(mp3), "folder": str(v.parent), "existed": True}
    tmp = v.with_name(v.stem + ".partial.mp3")
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(v), "-vn", "-ac", "1", "-ar", "16000", "-c:a", "libmp3lame", "-b:a", "64k", str(tmp)], capture_output=True, text=True)
    if r.returncode != 0 or not tmp.exists():
        tmp.unlink(missing_ok=True); raise ValueError("Could not extract the audio: " + (r.stderr.strip()[-300:] or "ffmpeg failed"))
    tmp.replace(mp3)
    return {"audio": str(mp3), "folder": str(v.parent), "existed": False, "mb": round(mp3.stat().st_size / 1e6, 1)}


def reveal_audio(path):
    f = Path(path)
    if f.suffix.lower() != ".mp3" or not f.is_file(): raise ValueError("No such audio file.")
    subprocess.Popen(f'explorer /select,"{f.resolve()}"')


SETUP_JOBS = {}
WORD_JOBS = {}


def start_setup(a):
    d = clip.pdir(a)
    job = SETUP_JOBS.get(str(d))
    if job and job.poll() is None: return
    with (d/"transcription.log").open("w",encoding="utf-8") as log:
        SETUP_JOBS[str(d)] = subprocess.Popen([sys.executable,"-u",str(HERE/"clip.py"),"prepare",a.folder,"--out",str(d)],
            stdout=log,stderr=subprocess.STDOUT,env={**os.environ,"PYTHONIOENCODING":"utf-8"})


def new_project(folder, long_clips=False):
    """What `clip.py new` + `prepare` do; prepare starts the proxy and the word transcript in the background."""
    folder = folder.strip().strip('"')
    if not Path(folder).is_dir(): raise ValueError("That folder does not exist.")
    a, buf = argparse.Namespace(folder=folder, srt=None, out=None, no_proxy=False, long_clips=long_clips), io.StringIO()
    existing = clip.load(a) if (clip.pdir(a) / "project.json").exists() else None
    if long_clips and existing and existing["mode"] == "vertical":
        a.out = str(Path(folder) / "Long Clips")
        existing = clip.load(a) if (clip.pdir(a) / "project.json").exists() else None
    if existing and (existing.get("srt") or existing.get("resolved")):
        clip.register_project(a)
        return {"out": str(clip.pdir(a)), "log": "Opened existing project."}
    try:
        with contextlib.redirect_stdout(buf):
            if not existing: clip.cmd_new(a)
            if not clip.load(a)["srt"]:
                start_setup(a)
                return {"out": str(clip.pdir(a)), "log": "Generating SRT and word timings from the recording."}
            clip.cmd_prepare(a)
    except SystemExit as e: raise ValueError(str(e))
    r = {"out": str(clip.pdir(a)), "log": buf.getvalue()}
    try:
        if not a.out and not (clip.pdir(a) / "plan.json").exists(): r["plan"] = adopt_plan(a)  # a plan.json next to the video is picked up straight away
    except ValueError: pass
    return r


def status(a):
    d, p = clip.pdir(a), clip.load(a)
    job, log = JOBS.get(a.out), d / "resolve.log"
    err, bf, txt = None, d / "for_claude.md", ""
    if log.exists():
        with log.open("rb") as stream:
            stream.seek(max(0, log.stat().st_size - 1500))
            txt = stream.read().decode("utf-8", errors="replace")
    exit_code = job.poll() if job else None
    if (d / "plan.json").exists():  # a half-written or empty plan usually means Claude Code stopped early
        try:
            C = json.loads((d / "plan.json").read_text(encoding="utf-8")); C = C.get("clips", C) if isinstance(C, dict) else None
            bad = [n for n, c in (C or {}).items() if not (c.get("segments") if isinstance(c, dict) else c)]
            err = "plan.json has no clips" if not C else ("clips without segments: " + ", ".join(bad[:3])) if bad else None
        except Exception as e: err = f"plan.json cannot be read ({e})"
    setup_job = SETUP_JOBS.get(str(d))
    setup_log = d/"transcription.log"
    setup_wait = not p.get("srt") or bool(setup_job and setup_job.poll() is None)
    setup_tail = ""
    if setup_wait and setup_log.exists():
        with setup_log.open("rb") as stream:
            stream.seek(max(0,setup_log.stat().st_size-450))
            setup_tail = stream.read().decode("utf-8",errors="replace")
    return {"setup_wait":setup_wait, "setup_running":bool(setup_job and setup_job.poll() is None),
            "setup_log":setup_tail,
            "srt_path":p.get("srt"), "prompt": claude_prompt(a), "plan_error": err, "brief_age": int(time.time() - bf.stat().st_mtime) if bf.exists() and not (d / "plan.json").exists() else 0,
            "resolve_failed": bool(exit_code not in (None, 0) or (not job and "Traceback" in txt)),
            **plan_file_info(a, d),
            "folder": a.folder, "out": a.out, "brief": (d / "for_claude.md").exists(), "plan": (d / "plan.json").exists(), "resolved": len(p["resolved"]),
            "proxy": (d / ".cache" / "proxy.mp4").exists(), "words": (d / ".cache" / "words.json").exists(), "mode": p["mode"],
            "running": bool(job and job.poll() is None), "log": txt, "exit_code": exit_code, "quiet_seconds": int(max(0,time.time()-log.stat().st_mtime)) if log.exists() else 0}


def plan_candidates(a):
    """.json files in the livestream folder that are ChatGPT's plan: [(file, plan or None, problems)], newest first. A file counts when it passes the plan check, or its name says plan (so a broken one is reported)."""
    p, rows = clip.load(a), []
    for f in sorted(Path(a.folder).glob("*.json"), key=lambda x: -x.stat().st_mtime):
        try: plan, bad, _ = clip.parse_plan(f.read_text(encoding="utf-8-sig"), p["mode"])
        except (OSError, UnicodeError): continue
        if plan or "plan" in f.stem.lower(): rows.append((f, plan, bad))
    return rows


def adopt_plan(a, filename=None):
    """Use a plan next to the video, asking for a selection when several are valid."""
    if (clip.pdir(a) / "plan.json").exists(): raise ValueError("This project already has a plan.")
    ok = [r for r in plan_candidates(a) if r[1]]
    if not ok: raise ValueError("No plan.json file was found next to the video.")
    if filename is None and len(ok) > 1: raise ValueError("Choose which plan to use for this project.")
    chosen = next((f for f, _, _ in ok if filename is None or f.name == filename), None)
    if chosen is None: raise ValueError("That plan is no longer available next to the video.")
    return {**save_plan(a, chosen.read_text(encoding="utf-8-sig")), "file": chosen.name}


def save_plan(a, text):
    """Pasted ChatGPT answer -> plan.json in the project folder (the old plan.json is kept in backups first)."""
    import shutil
    p = clip.load(a); d = clip.pdir(a)
    plan, bad, warn = clip.parse_plan(text, p["mode"])
    if bad: raise ValueError(" ".join(bad[:4]))
    mode = clip.plan_mode(plan, p["mode"])
    if (d / "plan.json").exists():
        (d / "backups").mkdir(exist_ok=True); shutil.copy(d / "plan.json", d / "backups" / f"plan-{time.strftime('%Y%m%d-%H%M%S')}.json")
    (d / "plan.json").write_text(json.dumps(plan, indent=1, ensure_ascii=False), encoding="utf-8")
    if not p["resolved"] and p["mode"] != mode:
        p["mode"] = mode
        clip.save(a, p)
    return {"clips": len(plan["clips"]), "titles": [c.get("title") for c in plan["clips"].values() if c.get("title")], "mode": mode, "warnings": warn}


def plan_file_info(a, d):
    if (d / "plan.json").exists(): return {}
    rows = plan_candidates(a)
    options = [{"name": f.name, "mode": clip.plan_mode(plan, None)} for f, plan, _ in rows if plan]
    bad = next((r for r in rows if not r[1]), None)
    return {"plan_file": options[0]["name"] if len(options) == 1 else None, "plan_files": options,
            "plan_file_error": f"{bad[0].name}: " + " ".join(bad[2][:2]) if bad and not options else None}


def claude_prompt(a, ts=None, fix=None):
    d = clip.pdir(a)
    mode = clip.load(a)["mode"]
    ttl = (" Give each Short a distinct title within this plan. Use up to 8 plain words and make it a clear claim, number or opinion."
           if mode == "vertical" else "")
    ln = ""
    if mode == "landscape":  # length is set by the topic, 3 min is only the floor
        ln = (" Clip length: 3 minutes is the MINIMUM for a long clip, not the target. Do not aim for or round clips toward about 3 minutes. "
                "Let each topic run as long as it needs to be covered completely, from its setup to its conclusion: 4, 5, 6 minutes or more is fine. "
                "Never cut a topic short to reach a neat length, and never pad it with unrelated material to make it longer.")
    ttl_only = ttl; ttl += ln
    if ts:  # another AI already chose the clips: Claude only converts them, and polishes just the clips the user picked (cheap: no reading of the whole transcript)
        fix = [x.strip() for x in (fix or []) if x and x.strip()]
        fixtxt = ("ALL clips" if len(fix) == 1 and fix[0].lower() == "all" else "only these clips: " + "; ".join(fix)) if fix else "none"
        return (f"Convert another AI's clip file into plan.json. Do NOT choose clips: you are not the director here. Read '{ts}' (where to cut and what to keep). "
                f"The clips are exactly the ones in that file: same names, same order, same cut points. Never add, drop, merge, split or replace a clip. "
                f"From '{d / 'for_claude.md'}' read ONLY the section 'Write plan.json in this format' (the exact plan.json format) and, for each clip, the few transcript lines around its start and end times. Do not read the whole transcript and skip the rules and principles. "
                f"For each segment write the start phrase and end phrase copied exactly from those transcript lines (4-8 words) with their seconds; if the file already gives the phrases, just check them against the transcript. "
                f"Clips you may polish: {fixtxt}. For those only, you may move a start or end a few seconds so it begins on a meaningful line and ends on a finished sentence, add a missing setup sentence, or cut obvious padding; read just the transcript around that clip, and for a long clip never shorten the topic or pad it. "
                f"Every other clip is copied exactly as in the file, with no judging. Write '{d / 'plan.json'}': for each clip a one-line why (from the file), a title for Shorts if it is a Short, and needs_call listing in plain words what you changed in a polished clip or any phrase you could not find (empty for the rest). "
                f"If the file is unclear, ask me." + ttl_only)
    return f"Select clips following the editorial and format rules. Read {d / 'for_claude.md'} and write {d / 'plan.json'}." + ttl


def start_claude(a, dry=False, ts=None, fix=None):
    # Preserve the endpoint used by existing editor tabs.
    prompt = claude_prompt(a, ts, fix)
    if not dry:
        subprocess.Popen([codex_client.executable(), prompt], cwd=a.folder,
                         creationflags=subprocess.CREATE_NEW_CONSOLE)
    return {"cmd": "codex", "prompt": prompt}


def open_terminal(a):
    subprocess.Popen(["powershell.exe", "-NoExit"], cwd=a.folder,
                     creationflags=subprocess.CREATE_NEW_CONSOLE)


def start_resolve(a):
    d = clip.pdir(a)
    if not (d / "plan.json").exists(): raise ValueError("plan.json not found yet.")
    if JOBS.get(a.out) and JOBS[a.out].poll() is None: return
    with (d / "resolve.log").open("w", encoding="utf-8") as log:
        JOBS[a.out] = subprocess.Popen([sys.executable, "-u", str(HERE / "clip.py"), "resolve", a.folder, "--out", a.out],
                                      stdout=log, stderr=subprocess.STDOUT, env={**os.environ, "PYTHONIOENCODING":"utf-8"})



def history(p, d):
    """Export runs, newest first; each clip says whether the file on disk still matches the cuts as they are now."""
    cur = {clip.eff_name(p, c): c for c in p["resolved"]}
    out = []
    for h in reversed(p["history"]):
        rows = []
        for r in h["clips"]:
            c = cur.get(r["name"]); f = Path(r.get("file", ""))
            st = "gone" if c is None else "missing" if not f.exists() else "current" if clip_key_now(p, c, r.get("enc", h["settings"].startswith("nvenc"))) == r["key"] else "changed"
            rows.append({**r, "state": st, "clip": c})
        out.append({"time": h["time"], "settings": h["settings"], "clips": rows, "dest": h.get("dest") or str(d)})
    last = Path(out[0]["dest"]) if out else d
    pick = lambda n: next((str(f) for f in (last / "XML" / n, last / n) if f.exists()), None)  # XML files live in the XML folder (older exports: next to the videos)
    return {"runs": out, "xml": [x for x in (pick("Cut clips.xml"), pick("Original livestream with cuts.xml"), pick("Shorts titles.txt")) if x]}


def clip_key_now(p, c, nvenc):
    try: return clip.clip_key(p, c, nvenc)
    except OSError: return None  # source video not reachable


def open_dest(path):
    """Opens the export folder in Windows, creating it first when nothing was exported there yet (Explorer would otherwise open Documents)."""
    f = Path(path)
    if not f.is_absolute() or f.is_file(): raise ValueError("Not a folder.")
    f.mkdir(parents=True, exist_ok=True)
    subprocess.Popen(["explorer", str(f.resolve())])


def show_in_folder(a, path):
    f, p = Path(path).resolve(), clip.load(a)
    roots = [clip.pdir(a).resolve(), clip.default_dest(a.folder, p.get("mode")).resolve()] + [Path(h["dest"]).resolve() for h in p["history"] if h.get("dest")] + [Path(r["file"]).resolve().parent for h in p["history"] for r in h["clips"] if r.get("file")]
    if not any(r in f.parents or f == r for r in roots): raise ValueError("Only the project folder and your export folders can be shown.")
    subprocess.Popen(f'explorer /select,"{f}"' if f.is_file() else ["explorer", str(f)])


PEAK = {}  # project out -> loudness that maps to full height


def wave(a, t0, t1, n):
    """n peak values (0..1) of the audio between t0 and t1 seconds, from the audio cached by resolve/transcribe."""
    import numpy as np
    f = clip.pdir(a) / ".cache" / "audio.f32"
    if not f.exists(): return []
    A = np.memmap(f, dtype="float32", mode="r")
    if a.out not in PEAK: PEAK[a.out] = float(np.percentile(np.abs(A[::97]), 99.5)) or 1.0
    x = np.array(A[max(0, int(t0 * clip.SR)):max(0, int(t1 * clip.SR))])
    m = len(x) // n * n
    if m == 0: return []
    rms = np.sqrt((x[:m].reshape(n, -1) ** 2).mean(1))  # loudness per bucket; max-peak saturates when zoomed out
    return np.round(np.minimum(rms / (PEAK[a.out] * .35), 1), 3).tolist()


def clip_src(a):
    """(word transcript, subtitle cues) of a project, for finding what is said in a clip."""
    wf, p = clip.pdir(a) / ".cache" / "words.json", clip.load(a)
    return (json.loads(wf.read_text()) if wf.exists() else []), (clip.parse_srt(p["srt"]) if p.get("srt") else [])


def gen_title(a, c, engine="codex"):
    p = clip.load(a); text = icons.clip_text(p, c, *clip_src(a)).strip()
    if not text: raise ValueError("this clip has no transcript to read")
    taken = sorted({*clip.used_titles(a), *(re.sub(r"\s+", " ", clip.raw_name(p, o)) for o in p["resolved"] if o != c)}, key=str.lower)
    prompt = ("Write ONE title for a short TikTok / YouTube Short cut from the transcript below.\n"
              "Rules: short (3 to 6 words, never more than 8), eye catching, easy to read, simple everyday words (no jargon, no big words), TikTok style: it makes people stop scrolling. "
              "It must be true to what is said in the clip: no invented claims or numbers. Capitalise each word like a headline. No emoji, no hashtags, no quotes, no full stop.\n"
              + (f"Do NOT reuse any of these titles: {'; '.join(taken[:200])}\n" if taken else "")
              + f"Reply with only the title, nothing else.\n\nTRANSCRIPT:\n{text[:12000]}")
    title = codex_client.complete(prompt).strip().strip('"')
    if not title or len(title.split()) > 8 or "\n" in title:
        raise ValueError("Codex returned an invalid Short title. Try again.")
    return {"title": title}


def seg_times(p, c, i):  # effective (start, end) of segment i of clip c
    x, n = p["resolved"][c]["segments"][i], p["decisions"].get(c, {}).get("nudge", {}).get(str(i), {})
    return x["s"] + n.get("ds", 0), x["e"] + n.get("de", 0)


def insert_seg(p, c, pos, s, e):
    """New segment at list position pos; removed/nudge indices at or after pos shift up so they keep pointing at the same segments."""
    d = p["decisions"].setdefault(c, {})
    sh = lambda i: i + 1 if i >= pos else i
    d["removed"] = [sh(i) for i in d.get("removed", [])]
    d["nudge"] = {str(sh(int(k))): v for k, v in d.get("nudge", {}).items()}
    p["resolved"][c]["segments"].insert(pos, {"s": round(s, 2), "e": round(e, 2), "first": "(added)", "last": "(added)", "flags": [], "i0": None, "i1": None})


def do_cut(p, c, i, a, b):
    """Take [a, b] out of segment i: it now ends at a, and a new segment b..old end follows it."""
    s0, e0 = seg_times(p, c, i)
    if not s0 + .05 < a < b < e0 - .05: raise ValueError("the part to cut must lie inside one kept part")
    x = p["resolved"][c]["segments"][i]; d = p["decisions"].setdefault(c, {}); n0 = d.get("nudge", {}).get(str(i), {"ds": 0, "de": 0})
    insert_seg(p, c, i + 1, b, e0)
    d.setdefault("nudge", {})[str(i)] = {"ds": n0["ds"], "de": round(a - x["e"], 2)}


def cut_clip_pauses(p, c, pauses):
    """Split kept segments at quiet gaps without reviving footage hidden by an overlap."""
    flow = clip.flow(p, c)
    cuts = [(i, a, b) for i, s, e in flow for start, end, a, b in pauses if s + .05 < start < end < e - .05]
    if not cuts: return 0, 0
    segments = p["resolved"][c]["segments"]
    d = p["decisions"].setdefault(c, {})
    # Materialize the existing overlap trims before splitting so play order stays the same.
    kept_indices = {i for i, _, _ in flow}
    d["removed"] = [i for i in range(len(segments)) if i not in kept_indices]
    for i, s, _ in flow:
        if s > round(seg_times(p, c, i)[0], 2):
            d.setdefault("nudge", {}).setdefault(str(i), {"ds": 0, "de": 0})["ds"] = round(s - segments[i]["s"], 2)
    for i, a, b in sorted(cuts, reverse=True):
        do_cut(p, c, i, a, b)
    return len(cuts), sum(b - a for _, a, b in cuts)


def trim_silence(a, c):
    """Scan outside the edit lock, then apply to the latest kept segments in one undo step."""
    with LOCK:
        project = clip.load(a)
        if not project["resolved"] or (c is not None and c not in project["resolved"]):
            raise ValueError("Select a resolved clip first.")
    pauses = clip.quiet_pauses(project)
    with LOCK:
        p = clip.load(a)
        if p["source"] != project["source"] or not p["resolved"] or (c is not None and c not in p["resolved"]):
            raise ValueError("The project changed while scanning. Try again.")
        cuts = clip.pause_cuts(p, pauses)
        ref = c if c is not None else next(iter(p["resolved"]))
        snapshot = (ref, copy.deepcopy(p["resolved"]), strip_dec(p["decisions"]))
        count = clips_changed = 0
        seconds = 0.0
        for name in [c] if c is not None else p["resolved"]:
            n, duration = cut_clip_pauses(p, name, cuts)
            count += n
            seconds += duration
            clips_changed += bool(n)
        result = {"pauses": count, "seconds": round(seconds, 2), "clips": clips_changed}
        if count:
            clip.log_decision(a, p, ref, "trim_silence", **result)
            clip.save(a, p)
            UNDO.setdefault(a.out, []).append(snapshot)
            REDO.setdefault(a.out, []).clear()
        return {**payload(a), "trim": result}


def new_name(p, base):
    n, k = base, 2
    while n in p["resolved"]: n, k = f"{base} ({k})", k + 1
    return n


def swap_segs(p, c, i, j):
    sg, d = p["resolved"][c]["segments"], p["decisions"].setdefault(c, {})
    sg[i], sg[j] = sg[j], sg[i]
    sw = lambda k: j if k == i else i if k == j else k
    d["removed"] = [sw(k) for k in d.get("removed", [])]
    d["nudge"] = {str(sw(int(k))): v for k, v in d.get("nudge", {}).items()}


def copy_segment_broll(p, src, dst, idx):
    """Carry planned shots with the source footage that holds their start."""
    original, target = p["resolved"][src], p["resolved"][dst]
    if not original.get("broll"): return
    ranges = [seg_times(p, src, i) for i in idx]
    decision = p["decisions"].get(src, {})
    edits = decision.get("broll_plan_edits", {})
    for i, entry in enumerate(original["broll"]):
        key = str(i)
        times = edits.get(key) or entry
        if not any(s <= times["start"] < e for s, e in ranges): continue
        if "broll" not in target:
            target["broll"], target["broll_match_names"] = [], True
        target_edits = p["decisions"].setdefault(dst, {}).setdefault("broll_plan_edits", {})
        if any(e == entry and target_edits.get(str(j), e) == edits.get(key, entry) for j, e in enumerate(target["broll"])): continue
        if key in edits: target_edits[str(len(target["broll"]))] = copy.deepcopy(edits[key])
        target["broll"].append(dict(entry))
        key = f"auto:{broll.family(entry['file'])}"
        position = decision.get("broll_positions", {}).get(key)
        if position:
            p["decisions"][dst].setdefault("broll_positions", {}).setdefault(key, dict(position))


def move_segs(p, src, dst, idx):
    """Move segments idx of clip src to the end of clip dst, with their nudges and removed marks."""
    ds, dd = p["decisions"].setdefault(src, {}), p["decisions"].setdefault(dst, {}); base = len(p["resolved"][dst]["segments"])
    copy_segment_broll(p, src, dst, idx)
    for n, k in enumerate(idx):
        p["resolved"][dst]["segments"].append(p["resolved"][src]["segments"][k])
        if str(k) in ds.get("nudge", {}): dd.setdefault("nudge", {})[str(base + n)] = ds["nudge"][str(k)]
        if k in ds.get("removed", []): dd.setdefault("removed", []).append(base + n)
    keep = [k for k in range(len(p["resolved"][src]["segments"])) if k not in idx]
    p["resolved"][src]["segments"] = [p["resolved"][src]["segments"][k] for k in keep]
    ds["removed"] = [keep.index(k) for k in ds.get("removed", []) if k in keep]
    ds["nudge"] = {str(keep.index(int(k))): v for k, v in ds.get("nudge", {}).items() if int(k) in keep}


def text_cut(p, c, a, b):
    """Delete the words between a and b: every kept part that overlaps loses that stretch (whole part gone, an edge trimmed, or a hole cut)."""
    d = p["decisions"].setdefault(c, {})
    for i in range(len(p["resolved"][c]["segments"]) - 1, -1, -1):  # latest first: inserting a piece shifts only later indices
        if i in d.get("removed", []): continue
        s, e = seg_times(p, c, i); lo, hi = max(a, s), min(b, e); x = p["resolved"][c]["segments"][i]
        if hi - lo < .02: continue
        n = dict(d.get("nudge", {}).get(str(i), {"ds": 0, "de": 0}))
        if lo <= s + .02 and hi >= e - .02: d["removed"] = sorted(set(d.get("removed", [])) | {i})
        elif lo <= s + .02 and e - hi >= .2: n["ds"] = round(hi - x["s"], 2); d.setdefault("nudge", {})[str(i)] = n
        elif hi >= e - .02 and lo - s >= .2: n["de"] = round(lo - x["e"], 2); d.setdefault("nudge", {})[str(i)] = n
        elif s + .2 < lo and hi < e - .2: do_cut(p, c, i, lo, hi)
        else: d["removed"] = sorted(set(d.get("removed", [])) | {i})  # what is left would be under 0.2 s


def text_keep(p, c, a, b):
    """Put the words between a and b back: restore removed parts they overlap, then fill what is still missing by extending a neighbour or adding a piece."""
    d = p["decisions"].setdefault(c, {}); segs = p["resolved"][c]["segments"]
    d["removed"] = [i for i in d.get("removed", []) if not (min(b, seg_times(p, c, i)[1]) - max(a, seg_times(p, c, i)[0]) > .05)]
    cover = sorted((seg_times(p, c, i) for i in range(len(segs)) if i not in d.get("removed", [])))
    gaps, t = [], a
    for s, e in cover:
        if e <= t or s >= b: continue
        if s > t + .05: gaps.append((t, s))
        t = max(t, e)
    if b > t + .05: gaps.append((t, b))
    for g0, g1 in gaps:
        live = [i for i in range(len(segs)) if i not in d.get("removed", [])]
        left = next((i for i in live if abs(seg_times(p, c, i)[1] - g0) <= 1.5), None); right = next((i for i in live if abs(seg_times(p, c, i)[0] - g1) <= 1.5), None)
        if left is not None: d.setdefault("nudge", {}).setdefault(str(left), {"ds": 0, "de": 0})["de"] = round(g1 - segs[left]["e"], 2)
        elif right is not None: d.setdefault("nudge", {}).setdefault(str(right), {"ds": 0, "de": 0})["ds"] = round(g0 - segs[right]["s"], 2)
        else: insert_seg(p, c, next((i for i, x in enumerate(segs) if x["s"] > g0), len(segs)), g0, g1)


def strip_dec(D):  # decisions without their log lists, for undo snapshots
    return copy.deepcopy({k: {kk: vv for kk, vv in v.items() if kk != "log"} for k, v in D.items()})


def start_recut(a, c):
    """Reset one clip to the plan: its cut points are found again in the background and its manual edits are dropped. Undo brings them back."""
    d = clip.pdir(a)
    if not (d / "plan.json").exists(): raise ValueError("plan.json not found.")
    plan = json.loads((d / "plan.json").read_text(encoding="utf-8")); names = plan.get("clips", plan)
    if c not in names: raise ValueError("This clip was made by hand, so it is not in the plan. Use Undo to step back instead.")
    if JOBS.get(a.out) and JOBS[a.out].poll() is None: raise ValueError("The tool is still busy finding cut points. Try again in a moment.")
    p = clip.load(a); UNDO.setdefault(a.out, []).append((c, copy.deepcopy(p["resolved"]), strip_dec(p["decisions"]))); REDO.setdefault(a.out, []).clear()
    JOBS[a.out] = subprocess.Popen([sys.executable, str(HERE / "clip.py"), "resolve", a.folder, "--out", a.out, "--only", c], stdout=open(d / "recut.log", "w"), stderr=subprocess.STDOUT, creationflags=0x08000000)


def plan_newer(p, d):
    """True when plan.json was written after the clips were last cut: a new plan is waiting (e.g. written by Claude Code from another AI's picks)."""
    f = d / "plan.json"
    try: return f.exists() and bool(p.get("resolved_at")) and f.stat().st_mtime > time.mktime(time.strptime(p["resolved_at"], "%Y-%m-%d %H:%M:%S")) + 2
    except ValueError: return False


def load_plan(a):
    """Use the plan.json that is already in the folder: the project and the old plan are backed up, the clips are cleared, plan.json stays, and 'Cut the clips' is next."""
    import shutil
    d = clip.pdir(a)
    if not (d / "plan.json").exists(): raise ValueError("There is no plan.json in the Clips folder.")
    bk = d / "backups"; bk.mkdir(exist_ok=True); t = time.strftime("%Y%m%d-%H%M%S")
    shutil.copy2(d / "project.json", bk / f"project-{t}.json"); shutil.copy2(d / "plan.json", bk / f"plan-{t}.json")
    p = clip.load(a); p["resolved"], p["decisions"], p["skipped"] = {}, {}, []; p.pop("resolved_at", None)
    p["mode"] = clip.plan_mode(plan_of(a), p["mode"])
    clip.save(a, p)
    UNDO.pop(a.out, None); REDO.pop(a.out, None)
    return {"backup": str(bk)}


def replan(a):
    """Back to 'let Claude choose the clips': the current plan and the project (clips, edits, notes) are saved in Clips/backups first."""
    import shutil
    d = clip.pdir(a); bk = d / "backups"; bk.mkdir(exist_ok=True); t = time.strftime("%Y%m%d-%H%M%S")
    shutil.copy2(d / "project.json", bk / f"project-{t}.json")
    if (d / "plan.json").exists(): shutil.move(str(d / "plan.json"), str(bk / f"plan-{t}.json"))
    p = clip.load(a); p["resolved"], p["decisions"], p["skipped"] = {}, {}, []; p.pop("resolved_at", None); clip.save(a, p)  # exports in the history stay
    UNDO.pop(a.out, None); REDO.pop(a.out, None)
    return {"backup": str(bk)}


def premiere_plan(a, text):
    """What a Premiere XML would change here: per clip found in it, 'same', 'changed' (an existing clip gets new cut points) or 'new' (becomes a new clip)."""
    p = clip.load(a); items, skipped = [], []
    try: found = clip.read_premiere_xml(text, p["source"])
    except Exception as ex: raise ValueError(f"this is not a Premiere XML I can read ({ex})")
    names = {}
    for c in p["resolved"]:
        for n in (c, clip.eff_name(p, c), clip.raw_name(p, c)): names.setdefault(n, c)
    for x in found:
        segs = [(max(0, s), min(e, p["duration"])) for s, e in x["segs"] if e > 0 and s < p["duration"]]
        if not segs or any(e - s < .2 for s, e in segs): skipped.append(x["name"]); continue
        c = names.get(x["name"]); old = clip.eff_segs(p, c) if c else None
        same = old is not None and len(old) == len(segs) and all(abs(o[0] - n[0]) < .06 and abs(o[1] - n[1]) < .06 for o, n in zip(old, segs))
        items.append({"name": x["name"], "clip": c, "status": "same" if same else "changed" if c else "new", "old": old, "segs": segs, "secs": round(sum(e - s for s, e in segs), 1)})
    return {"items": items, "skipped": skipped, "source": Path(p["source"]).name}


def inherit_vol(p, ref):  # a clip made from / next to another one starts with its volume (the volume is set for the whole stream)
    v = p["decisions"].get(ref, {}).get("vol")
    return {"vol": v} if v is not None else {}


def edit_broll(p, c, shot, timing=None):
    """Retime or remove a shot, including a legacy transcript match."""
    d = p["decisions"][c]
    positions = d.get("broll_positions", {})
    if "plan_id" in shot:
        edited = None if timing is None else {"start": timing["src"], "end": timing["src"] + timing["dur"], "t": timing["t"]}
        d.setdefault("broll_plan_edits", {})[str(shot["plan_id"])] = edited
    elif shot.get("manual"):
        items = p["broll_add"][c]
        index = shot["manual_id"]
        if timing is None: items.pop(index)
        else: items[index].update(timing)
    else:
        p.setdefault("broll_skip", {}).setdefault(c, []).append(shot["file"])
        if timing is not None:
            item = {"id": uuid4().hex, "file": shot["file"], **timing}
            p.setdefault("broll_add", {}).setdefault(c, []).append(item)
            if shot["key"] in positions: positions[f"manual:{item['id']}"] = positions.pop(shot["key"])
    if timing is None: positions.pop(shot["key"], None)


def broll_at_playhead(p, c, b):
    if p["mode"] != "vertical" or c not in p["resolved"]:
        raise ValueError("Select a Short first.")
    path = Path(b["file"])
    if b.get("library"):
        files = broll.assets()
        if str(path) not in files.values(): raise ValueError("Choose footage from the B-roll library.")
        group = broll.variant_groups(files)[broll.family(path)]
        path = Path(broll.pick_variant(p, c, (files[name] for name in group)))
    if not broll.media_file(path): raise ValueError("Choose an existing B-roll video or image.")
    file = str(path.resolve())
    src, duration = float(b["src"]), float(b.get("dur", 3))
    near = float(b["near"]) if b.get("near") is not None else src
    if not all(math.isfinite(v) for v in (src, duration, near)):
        raise ValueError("Use a valid playhead time and duration.")
    segs = clip.eff_segs(p, c)
    length = round(sum(e - s for s, e in segs), 2)
    if length < .01: raise ValueError("The clip has no room for B-roll.")
    target = clip.clip_time(p, c, src, near=near, snap=True)[0]
    t = round(max(0, min(target, length - .01)), 2)
    shots = clip.broll_of(p, c, include_hidden=True)
    old = next((x for x in shots if x["t"] <= t < round(x["t"] + x["dur"], 2)), None)
    end = min((x["t"] for x in shots if x["t"] > t), default=length)
    try:
        broll.shape(file)  # confirm that FFmpeg can read a video or image stream
        available = broll.seconds(file)
    except (OSError, ValueError, IndexError, KeyError, subprocess.SubprocessError):
        raise ValueError("FFmpeg could not read the selected footage.") from None
    dur = round(min(max(.1, duration), available, end - t), 2)
    if dur < .01: raise ValueError("There is no room for B-roll at the playhead.")
    return {"id": uuid4().hex, "file": file, "src": clip.clip_source_at(segs, t), "t": t, "dur": dur}, old


def motion_defs(items):
    keys = {layer.get("anim") for item in items for layer in item["layers"] if layer.get("anim")}
    keys.update(link["parent"]["anim"] for item in items for layer in item["layers"] for link in layer.get("stickChain", []) if link["parent"].get("anim"))
    if not keys:
        return {}
    library = motions.catalog(motions.catalog_stamp())
    definitions = library["motions"]
    selected = {k: definitions[k] for k in keys if k in definitions}
    if any(m.get("kind") == "scene" for m in selected.values()):
        files = [f.name for f in Path(library["fonts_dir"]).glob("*") if f.suffix.lower() in {".ttf", ".otf"}]
        return {k: ({**m, "sceneFonts": files} if m.get("kind") == "scene" else m) for k,m in selected.items()}
    return selected


def selected_motion(p, b):
    c = b["clip"]
    if c not in p["resolved"] or p["mode"] != "vertical":
        raise ValueError("Choose a Short first.")
    library = motions.catalog(motions.catalog_stamp())
    template = library["templates"].get(b["template"])
    if not template:
        raise ValueError("Refresh the template library and choose a template.")
    words = clip.words_of(p) or []
    if "playhead" in b:
        first, last = motions.playhead_phrase(words, clip.eff_segs(p, c), float(b["playhead"]), template["doc"], library["motions"])
    else:
        first, last = sorted((int(b["first"]), int(b["last"])))
    if not 0 <= first <= last < len(words):
        raise ValueError("Select transcript words in this Short.")
    entry = {"id": uuid4().hex, "template": b["template"], "name": template["name"],
             "source": [words[first][1], words[last][2]]}
    if "playhead" in b: entry["playhead"] = float(b["playhead"])
    preview, = motions.resolve(p, c, clip.eff_segs(p,c), words, [entry])
    if not preview["layers"] and not preview.get("sounds"):
        raise ValueError(preview.get("error") or "Select words inside a retained segment.")
    return entry, preview


def edit_motion(p, c, b):
    old = next((m for m in p["decisions"].get(c,{}).get("motions",[]) if m["id"] == b["id"]), None)
    if not old:
        raise ValueError("This animation has been removed.")
    if b["action"] in ("motionplacement", "motionplacementdefault"):
        return {**old, "placement": motions.validate_placement(b["placement"])}
    if b["action"] == "motionmove":
        new, resolved = selected_motion(p, {**b, "template":old["template"]})
        entry = {**new, "id":old["id"], "overrides":old.get("overrides",{})}
        if "placement" in old:
            entry["placement"] = old["placement"]
        if "timing" in old:
            start = resolved["span"][0]
            total = sum(e-s for s,e in clip.eff_segs(p,c))
            entry.update(timing=[start,min(total,start+old["timing"][1]-old["timing"][0])],
                         atSource=resolved["ranges"][0][0], wordIds=resolved["boundIds"])
        return entry
    segments = clip.eff_segs(p,c)
    words = clip.words_of(p) or []
    item, = motions.resolve(p,c,segments,words,[old])
    if not item["layers"] and not item.get("sounds"):
        raise ValueError(item.get("error") or "Move this animation onto a kept phrase first.")
    if b["action"] == "motiontext":
        overrides = dict(old.get("overrides",{}))
        valid = {f["key"] for f in item["fields"]}
        for key, value in b["changes"].items():
            if (key not in valid and not (key in overrides and value is None)) or (value is not None and not isinstance(value,str)):
                raise ValueError("The template fields changed. Refresh the animation and try again.")
            if value is None:
                overrides.pop(key,None)
            else:
                overrides[key] = value
        return {**old, "overrides":overrides}
    start, duration = float(b["t"]), float(b["dur"])
    total = sum(e-s for s,e in segments)
    end = start + duration
    if not all(map(math.isfinite,(start,end))) or not 0 <= start < total or duration <= 0 or end > total + .001:
        raise ValueError("Keep both animation edges inside the assembled Short.")
    if b["edge"] not in ("move","start","end"):
        raise ValueError("Choose a valid animation edge.")
    entry = {**old,"timing":[start,min(total,end)],"wordIds":list(dict.fromkeys(item["boundIds"]))}
    parts = motions.timeline_parts(segments,start,min(end,total))
    source, first_end = parts[0]
    entry["atSource"] = source
    if b["edge"] == "move":
        # Rebind automatic fields to speech at the new position. A move into silence
        # keeps the existing wording. User overrides always travel with the block.
        try:
            new, resolved = selected_motion(p, {"clip":c,"template":old["template"],"playhead":source})
        except motions.NoSpeechAtPlayhead:
            pass
        else:
            ids = [i for i in resolved["boundIds"] if words[i][1] < first_end]
            if ids:
                entry.update(source=new["source"],playhead=source,wordIds=ids)
    return entry


def decide(a, b):
    p, c = clip.load(a), b.get("clip")
    act, st = b["action"], UNDO.setdefault(a.out, [])
    strip = strip_dec
    if act in ("undo", "redo"):  # whole-project snapshot: combine / split / new clip change more than one clip
        src, dst = (st, REDO.setdefault(a.out, [])) if act == "undo" else (REDO.setdefault(a.out, []), st)
        if not src: raise ValueError(f"nothing to {act}")
        c, res, dec, *extra = src.pop()
        current = (c, copy.deepcopy(p["resolved"]), strip(p["decisions"]))
        if extra:
            current += ({key: copy.deepcopy(p.get(key, {})) for key in extra[0]},)
            p.update(extra[0])
        dst.append(current)  # the state we leave, so the other direction can come back
        logs = {k: v.get("log", []) for k, v in p["decisions"].items()}
        p["resolved"], p["decisions"] = res, dec
        for k, v in p["decisions"].items(): v["log"] = logs.get(k, [])
        c = c if c in res else next(iter(res), None); clip.log_decision(a, p, c, act); clip.save(a, p); return c  # None when the project has no clips (e.g. undoing a sync into an empty project)
    if act == "musicfolder": pool = clip.music.collection(b["folder"])
    if act == "musiclevel" and not 0 <= float(b["value"]) <= .4: raise ValueError("Choose a level from 0 to 40%.")
    if act == "motionadd":
        entry, _ = selected_motion(p,b)
    elif act in ("motionmove", "motiontext", "motiontiming", "motionplacement", "motionplacementdefault"):
        entry = edit_motion(p,c,b)
    if act in ("brolladd", "brolltrim", "brollcut", "brollpos"):
        for i, item in enumerate(p.get("broll_add", {}).get(c, [])):
            item.setdefault("id", f"legacy-{i}")
    if act == "brolladd":
        placement, old = broll_at_playhead(p, c, b)
    if act == "brollpos":
        key = b.get("key")
        if not any(x["key"] == key for x in clip.broll_of(p, c)):
            raise ValueError("Select an available B-roll shot.")
        x, y, size = (float(b[k]) for k in ("x", "y", "scale"))
        if not all(math.isfinite(v) for v in (x, y, size)): raise ValueError("Use a valid B-roll size and position.")
        position = {"x": round(x, 4), "y": round(y, 4), "scale": round(max(.01, size), 4)}
    REDO.setdefault(a.out, []).clear()  # a new change ends the redo chain
    if act not in ("newclip", "fromxml"): p["decisions"].setdefault(c, {})
    d = p["decisions"].get(c, {})
    snapshot = (c, copy.deepcopy(p["resolved"]), strip(p["decisions"]))
    if act in ("brolltrim", "brolladd", "brollcut", "brollreset"):
        snapshot += ({key: copy.deepcopy(p.get(key, {})) for key in ("broll_add", "broll_skip")},)
    elif act in ("captiondefault","captionword"):
        key = "caption_default" if act=="captiondefault" else "caption_edits"
        snapshot += ({key:copy.deepcopy(p.get(key,{}))},)
    elif act in ("musicfolder","broll"):
        key = "music" if act == "musicfolder" else "broll"
        snapshot += ({key: copy.deepcopy(p.get(key, {} if key == "music" else False))},)
    elif act == "framedefault":
        snapshot += ({"frame_default": copy.deepcopy(p.get("frame_default"))},)
    elif act == "motionplacementdefault":
        snapshot += ({"motion_placement_default": copy.deepcopy(p.get("motion_placement_default"))},)
    st.append(snapshot)
    before = round(sum(e - s for s, e in clip.eff_segs(p, c)), 1) if c in p["resolved"] else 0
    if act == "set":  # absolute times from the playhead -> the same cumulative nudge
        x = p["resolved"][c]["segments"][b["seg"]]; n0 = d.get("nudge", {}).get(str(b["seg"]), {})
        b = {**b, "ds": round(b["s"] - x["s"] - n0.get("ds", 0), 2) if b.get("s") is not None else 0,
             "de": round(b["e"] - x["e"] - n0.get("de", 0), 2) if b.get("e") is not None else 0}; act = "nudge"
    segs = p["resolved"][c]["segments"] if c in p["resolved"] else []
    kw0, ret = {}, None
    if act == "motionadd":
        d.setdefault("motions", []).append(entry)
    elif act in ("motionmove", "motiontext", "motiontiming", "motionplacement"):
        d["motions"] = [entry if m["id"] == entry["id"] else m for m in d["motions"]]
    elif act == "motionplacementdefault":
        p["motion_placement_default"] = entry["placement"]
        for decision in p["decisions"].values():
            for motion in decision.get("motions", []):
                motion.pop("placement", None)
    elif act == "motionremove":
        d["motions"] = [x for x in d.get("motions", []) if x["id"] != b["id"]]
    elif act == "introzoom": d["intro_zoom"] = bool(b["value"])
    elif act == "musicfolder": p["music"] = pool
    elif act == "musicshuffle":
        d["music_next"] = d.get("music_next",0) + 1
        d["music_off"] = False
    elif act == "musicon": d["music_off"] = not b["value"]
    elif act == "musiclevel": d["music_level"] = float(b["value"])
    elif act == "captionstyle":
        d["caption"] = captions.validate({**captions.style(p,c), **b["style"]}, clip.APPDATA/"caption-fonts")
    elif act == "captiondefault":
        p["caption_default"] = captions.style(p,c)
        for decision in p["decisions"].values(): decision.pop("caption",None)
    elif act == "captionword":
        idx = int(b["index"])
        word = " ".join(str(b["word"]).split())
        words = clip.words_of(p) or []
        if not (0 <= idx < len(words) and 0 < len(word) <= 120): raise ValueError("Enter a caption word or short correction.")
        p.setdefault("caption_edits",{})[str(idx)] = word
    elif act == "add":  # a new piece of the stream, placed by time among the segments
        if not b["s"] < b["e"]: raise ValueError("end must be after start")
        insert_seg(p, c, next((i for i, x in enumerate(segs) if x["s"] > b["s"]), len(segs)), b["s"], b["e"]); kw0 = {"s": b["s"], "e": b["e"]}
    elif act == "cut": do_cut(p, c, b["seg"], b["a"], b["b"]); kw0 = {"seg": b["seg"], "cut_from": b["a"], "cut_to": b["b"]}
    elif act == "cutmany":  # e.g. filler words: latest first, so earlier times stay valid
        for x, y in sorted(b["ranges"], reverse=True):
            i = next((i for i in range(len(p["resolved"][c]["segments"])) if i not in d.get("removed", []) and seg_times(p, c, i)[0] <= x and y <= seg_times(p, c, i)[1]), None)
            if i is not None: do_cut(p, c, i, x, y)
        kw0 = {"ranges": len(b["ranges"])}
    elif act == "textcut": [text_cut(p, c, x, y) for x, y in sorted(b["ranges"], reverse=True)]; kw0 = {"ranges": b["ranges"]}
    elif act == "textkeep": text_keep(p, c, b["a"], b["b"]); kw0 = {"keep_from": b["a"], "keep_to": b["b"]}
    elif act == "note": d["note"] = b["value"]
    elif act == "meta":  # title card text, manual icon, and layout
        if "title" in b: d["title"] = b["title"].strip()
        if "icon" in b: d["icon"] = clip.card_icon(p, c, b["icon"] or "") or "none"
        for k in ("isize", "ix", "iy", "isx", "isy", "cx", "cy", "cs"):  # isx / isy: the icon stretched sideways / up-down, 1 = square;  # cs: size of the whole card (title + icon), 1 = the template size  # cx / cy: where the whole card sits on the video (dragged in the preview)
            if k in b: d[k] = float(b[k]) if b[k] not in (None, "") else None
        if "card" in b: d["card"] = bool(b["card"])  # put the title card on the timeline (Premiere XML)
        if "cardsec" in b: d["cardsec"] = max(0.0, float(b["cardsec"] or 0))  # seconds it shows from the start of the clip, 0 = the whole clip
        kw0 = {"title": d.get("title"), "icon": d.get("icon")}
    elif act == "carddefault":  # this clip's icon and layout become the stream's default and are copied to every other clip
        vals = {k: clip.cdef(p, c, k, t) for k, t in (("isize", .28), ("ix", 0.0), ("iy", 0.0), ("isx", 1.0), ("isy", 1.0), ("cs", 1.0), ("cx", 0.0), ("cy", 0.0))}
        p["card_default"] = vals
        for o in p["resolved"]: p["decisions"].setdefault(o, {}).update(vals)
        kw0 = {"clips": len(p["resolved"])}
    elif act == "frame":  # whole-picture offset and scale relative to the clip frame
        for k, lo, hi in (("fx", -.5, .5), ("fy", -.5, .5), ("fs", .3, 2.0)):
            if k in b: d[k] = round(max(lo, min(hi, float(b[k]))), 4)
        kw0 = {k: d.get(k) for k in ("fx", "fy", "fs")}
    elif act == "pops":  # tool pop-ups on / off for every Short of the stream
        p["pops"] = bool(b["value"]); kw0 = {"pops": p["pops"]}
    elif act == "broll":  # B-roll cards on / off for every Short of the stream
        p["broll"] = bool(b["value"]); kw0 = {"broll": p["broll"]}
    elif act == "brolladd":
        if old:
            dur = round(placement["t"] - old["t"], 2)
            edit_broll(p, c, old, {"src": old["src"], "t": old["t"], "dur": dur} if dur > 0 else None)
        p.setdefault("broll_add", {}).setdefault(c, []).append(placement)
        kw0 = {"file": Path(placement["file"]).stem, "src": placement["src"], "dur": placement["dur"]}
    elif act in ("brolltrim", "brollmove"):
        cards = clip.broll_of(p, c)
        if act == "brollmove":
            old = next((x for x in cards if x.get("plan_id") == b["plan_id"]), None)
        else:
            old = next((x for x in cards if x["key"] == b["key"]), None)
        if old is None: raise ValueError("This B-roll changed. Refresh the timeline.")
        segs = clip.eff_segs(p, c)
        lo = max([0] + [round(x["t"] + x["dur"], 2) for x in cards if x["t"] < old["t"]])
        hi = min([round(sum(e - s for s, e in segs), 2)] + [x["t"] for x in cards if x["t"] > old["t"]])
        target = float(b["t"]) if "t" in b else clip.clip_time(p, c, float(b["src"]), near=old["t"], snap=True)[0]
        duration = float(b.get("dur", old["dur"]))
        if not all(math.isfinite(v) for v in (target, duration)): raise ValueError("Use a valid B-roll time.")
        minimum = min(.1, old["dur"])
        dur = min(max(minimum, round(duration, 2)), round(hi - lo, 2), broll.seconds(old["file"]))
        moving = act == "brollmove" or b.get("edge") == "move"
        latest = hi - (dur if moving else minimum)
        t = round(max(lo, min(latest, target)), 2)
        dur = round(min(dur, hi - t), 2)
        start = clip.clip_source_at(segs, t)
        edit_broll(p, c, old, {"src": start, "dur": dur, "t": t})
        kw0 = {"src": start, "dur": dur}
    elif act == "brollcut":
        old = next((x for x in clip.broll_of(p, c) if x["key"] == b["key"]), None)
        if old is None: raise ValueError("This B-roll changed. Refresh the timeline.")
        edit_broll(p, c, old)
        kw0 = {"file": Path(old["file"]).stem}
    elif act == "brollreset":  # forget the changes made by hand in this clip
        (p.get("broll_add") or {}).pop(c, None); (p.get("broll_skip") or {}).pop(c, None); d.pop("broll_plan_edits", None)
        d.pop("broll_positions", None)
    elif act == "brollpos":
        d.setdefault("broll_positions", {})[key] = position
        kw0 = {"shot": key, **position}
    elif act == "lut":  # the colour look of THIS clip: a .cube file from the LUT folder ("" = none) and how strongly (0-1); "inherit" goes back to the default of the stream
        if b.get("inherit"): d.pop("lut", None); kw0 = {"lut": "default"}
        else:
            f = b.get("file", ""); L = {"file": f, "mix": max(0.0, min(1.0, float(b.get("mix", 1.0))))} if f else {}
            if f and not (Path(f).is_file() and Path(f).suffix.lower() == ".cube"): raise ValueError("that is not a .cube file")
            d["lut"] = L; kw0 = {"lut": Path(f).stem if f else None}
    elif act == "lutdefault":  # this clip's look becomes the stream's default: every clip uses it, and new clips start with it
        p["lut"] = clip.lut_raw(p, c) or None
        for o in p["decisions"].values(): o.pop("lut", None)
        kw0 = {"clips": len(p["resolved"])}
    elif act == "framedefault":  # this clip's picture placement becomes the stream's default and is copied to every clip; new clips start with it
        vals = dict(zip(("fx", "fy", "fs"), clip.frame_of(p, c)))
        p["frame_default"] = vals
        for o in p["resolved"]: p["decisions"].setdefault(o, {}).update(vals)
        kw0 = {"clips": len(p["resolved"])}
    elif act == "fromxml":  # cut points (and new clips) read from a Premiere XML; the plan is made again here from the same text, never trusted from the page
        todo = [x for x in premiere_plan(a, b["xml"])["items"] if x["status"] != "same" and x["name"] in b["take"]]
        if not todo: raise ValueError("nothing to take over")
        for x in todo:
            segs = [{"s": round(s, 2), "e": round(e, 2), "first": "(from Premiere)", "last": "(from Premiere)", "flags": [], "i0": None, "i1": None} for s, e in x["segs"]]
            if x["clip"]:
                p["resolved"][x["clip"]].update(segments=segs, total=x["secs"]); dd = p["decisions"].setdefault(x["clip"], {}); dd.pop("nudge", None); dd.pop("removed", None)  # the new pieces are exact
                c = ret = ret or x["clip"]
            else:
                nn = new_name(p, x["name"]); p["resolved"][nn] = {"kind": "", "why": "from Premiere", "applied": [], "needs_call": [], "flags": [], "total": x["secs"], "title": x["name"], "segments": segs}
                p["decisions"][nn] = {"include": True, **inherit_vol(p, c)}; c = ret = ret or nn
        d = p["decisions"][c]; kw0 = {"changed": sum(1 for x in todo if x["clip"]), "new": sum(1 for x in todo if not x["clip"])}
    elif act == "vol":  # loudness in the export, 1 = as recorded: the same for the whole stream, so every clip gets it (one undo step); clips made later start with it (inherit_vol)
        v = max(0.0, min(5.0, float(b["value"])))
        for o in p["resolved"]: p["decisions"].setdefault(o, {})["vol"] = v
        d["vol"] = v; kw0 = {"vol": v, "clips": len(p["resolved"])}
    elif act == "blurdefault":  # the look (position, size, strength, feather) of one blur box becomes the stream's default: every existing box gets it (keeping its segment) and new boxes start with it
        x = d["blurs"][int(b["index"])]; vals = {k: x[k] for k in ("x", "y", "w", "h", "s", "f")}
        p["blur_default"] = vals
        for o in p["resolved"]:
            for y in p["decisions"].get(o, {}).get("blurs") or []: y.update(vals)
        kw0 = {"boxes": sum(len(p["decisions"].get(o, {}).get("blurs") or []) for o in p["resolved"])}
    elif act == "blurs":  # the whole list of blur boxes of this clip (fractions of the frame, strength 1-100); an empty list removes them all
        L = []
        for x in b.get("blurs") or []:
            w, h = max(.01, min(1.0, float(x["w"]))), max(.01, min(1.0, float(x["h"])))
            t0, t1 = x.get("t0"), x.get("t1")  # source seconds of the segment the box belongs to; none = the whole clip
            r = {"x": round(max(0.0, min(1 - w, float(x["x"]))), 4), "y": round(max(0.0, min(1 - h, float(x["y"]))), 4), "w": round(w, 4), "h": round(h, 4), "s": int(max(1, min(100, round(float(x["s"]))))), "f": int(max(0, min(100, round(float(x.get("f") or 0)))))}
            if t0 is not None and t1 is not None and float(t1) > float(t0): r["t0"], r["t1"] = round(float(t0), 2), round(float(t1), 2)
            L.append(r)
        if L: d["blurs"] = L
        else: d.pop("blurs", None)
        kw0 = {"blurs": len(L)}
    elif act == "move":
        i, j = b["seg"], b["seg"] + b["dir"]
        if not 0 <= j < len(segs) or i == j: raise ValueError("already at the end")
        for k in range(i, j, 1 if j > i else -1): swap_segs(p, c, k, k + (1 if j > i else -1))  # the segment moves to place j, the ones in between shift by one
        kw0 = {"seg": i, "dir": b["dir"]}
    elif act == "combine":
        o = b["other"]
        if o == c or o not in p["resolved"]: raise ValueError("pick a different clip")
        move_segs(p, o, c, list(range(len(p["resolved"][o]["segments"])))); del p["resolved"][o]; p["decisions"].pop(o, None); kw0 = {"other": o}
    elif act == "split":  # at time t: the segment holding t is cut in two and everything from the second half on moves to a new clip
        t = b["t"]; i = next((i for i in range(len(segs)) if i not in d.get("removed", []) and seg_times(p, c, i)[0] + .3 < t < seg_times(p, c, i)[1] - .3), None)
        if i is None: raise ValueError("put the playhead inside a kept part, away from its edges")
        nn = new_name(p, c); r = p["resolved"][c]
        p["resolved"][nn] = {**{k: v for k, v in r.items() if k not in ("segments", "flags", "broll", "broll_match_names")}, "segments": [], "flags": [], "total": 0}; p["decisions"][nn] = {"include": True, **inherit_vol(p, c)}
        if not clip.broll_matches_names(r): p["resolved"][nn]["broll"] = []
        do_cut(p, c, i, t, t + .01)  # splits at t; the sliver t..t+.01 is dropped below by moving [i+1:] after fixing its start
        p["resolved"][c]["segments"][i + 1]["s"] = round(t, 2) - 0  # second half starts exactly at t
        n = d.get("nudge", {}); n.pop(str(i + 1), None)
        move_segs(p, c, nn, list(range(i + 1, len(p["resolved"][c]["segments"])))); kw0 = {"at": t, "new_clip": nn}; ret = nn
    elif act == "segclip":  # this segment leaves the clip and becomes a clip of its own, named by you
        if len([k for k in range(len(segs)) if k not in d.get("removed", [])]) < 2: raise ValueError("a clip needs at least one segment left")
        nn = new_name(p, b["name"].strip() or "New clip"); r = p["resolved"][c]
        p["resolved"][nn] = {**{k: v for k, v in r.items() if k not in ("segments", "flags", "title", "broll", "broll_match_names")}, "segments": [], "flags": [], "applied": [], "needs_call": [], "total": 0, "why": f"made from a segment of {c}"}
        if not clip.broll_matches_names(r): p["resolved"][nn]["broll"] = []
        p["decisions"][nn] = {"include": True, **inherit_vol(p, c)}; move_segs(p, c, nn, [b["seg"]]); kw0 = {"new_clip": nn}; ret = nn
    elif act == "segto":  # this segment moves (or, with copy, is copied) to the end of another clip
        o = b["other"]
        if o == c or o not in p["resolved"]: raise ValueError("pick a different clip")
        if b.get("copy"):
            copy_segment_broll(p, c, o, [b["seg"]])
            n = len(p["resolved"][o]["segments"]); p["resolved"][o]["segments"].append(copy.deepcopy(segs[b["seg"]]))
            if str(b["seg"]) in d.get("nudge", {}): p["decisions"].setdefault(o, {}).setdefault("nudge", {})[str(n)] = dict(d["nudge"][str(b["seg"])])
        else:
            if len([k for k in range(len(segs)) if k not in d.get("removed", [])]) < 2: raise ValueError("a clip needs at least one segment left")
            move_segs(p, c, o, [b["seg"]])
        kw0 = {"other": o, "copy": bool(b.get("copy"))}
    elif act == "newclip":
        nn = new_name(p, b["name"].strip() or "New clip"); p["resolved"][nn] = {"kind": b.get("kind", ""), "why": "added by hand", "applied": [], "needs_call": [], "flags": [], "total": round(b["e"] - b["s"], 1),
                                                                                   "segments": [{"s": round(b["s"], 2), "e": round(b["e"], 2), "first": "(added)", "last": "(added)", "flags": [], "i0": None, "i1": None}]}
        p["decisions"][nn] = {"include": True, **inherit_vol(p, c)}; c = ret = nn; d = p["decisions"][nn]; kw0 = {"s": b["s"], "e": b["e"]}
    kw = {k: b[k] for k in ("reason", "scope", "seg", "value") if b.get(k) is not None} | kw0
    if act in ("include", "exclude"): d["include"] = act == "include"
    elif act in ("includeall", "excludeall"):  # one click ticks / unticks every clip; one undo step, one log row
        val = act == "includeall"
        changed = [o for o in p["resolved"] if p["decisions"].get(o, {}).get("include", True) != val]
        for o in changed: p["decisions"].setdefault(o, {})["include"] = val
        kw["clips"] = len(changed)
    elif act == "rename": d["name"] = b["value"].strip() or c
    elif act == "nudge":  # exactly the shape eff_segs reads: nudge[str(i)] = {"ds": s, "de": s}, seconds, cumulative
        n = d.setdefault("nudge", {}).setdefault(str(b["seg"]), {"ds": 0, "de": 0})
        n["ds"], n["de"] = round(n["ds"] + b.get("ds", 0), 2), round(n["de"] + b.get("de", 0), 2)
        x = p["resolved"][c]["segments"][b["seg"]]
        if not n["ds"] and not n["de"]: del d["nudge"][str(b["seg"])]  # back to exact: eff_idx may use SRT word positions again
        if x["e"] + n["de"] - x["s"] - n["ds"] < .2: raise ValueError("segment would be shorter than 0.2 s")
        kw.update(ds=b.get("ds", 0), de=b.get("de", 0))
    elif act == "remove": d["removed"] = sorted(set(d.get("removed", [])) | {b["seg"]})
    elif act == "restore": d["removed"] = [i for i in d.get("removed", []) if i != b["seg"]]
    elif act == "reject": d["include"], d["approved"] = False, False
    elif act == "approve":
        d["include"], d["approved"] = True, True
        d["approved_cuts"] = clip.eff_segs(p, c)
    after = round(sum(e - s for s, e in clip.eff_segs(p, c)), 1) if c in p["resolved"] else 0
    kw.update(length_before=before, length_after=after)
    if act == "nudge": act = "extend" if after > before else "shorten" if after < before else "nudge"
    clip.log_decision(a, p, c, act, **kw)
    clip.save(a, p)
    return ret


class H(BaseHTTPRequestHandler):
    def log_message(self, *x): pass

    def send(self, code, body, ctype="application/json"):
        body = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(body)

    def do_GET(self):
        u = urlparse(self.path); q = {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            if u.path == "/": return self.send(200, (HERE / "ui.html").read_bytes(), "text/html; charset=utf-8")
            if u.path == "/pt-motions.js":
                return self.send(200, (HERE / "pt-motions.js").read_bytes(), "text/javascript")
            if u.path.startswith("/pt-vendor/") and u.path[11:] in motions.VENDOR:
                return self.send(200, (motions.EDIT / "vendor" / u.path[11:]).read_bytes(), "text/javascript")
            if u.path == "/api/ed/sfx-asset":
                return self.file(motions.creation_sound.asset_path(q.get("id")))
            if u.path == "/api/ed/media":
                return self.file(motions.creation_media.asset_path(q.get("id")))
            if u.path == "/api/motions":
                catalog = motions.catalog(motions.catalog_stamp())
<<<<<<< HEAD
                return self.send(200, [{"id": k, "name": t["name"], "wordLimit":motions.word_limit(t["doc"],catalog["motions"])} for k,t in catalog["templates"].items() if k.startswith("creation/")])
=======
                return self.send(200, [{"id": k, "name": t["name"], "wordLimit":motions.word_limit(t["doc"],catalog["motions"])} for k,t in catalog["templates"].items()
                                       if k.startswith("creation/") and any(piece.get("type") != "sound" for piece in t["doc"]["pieces"])])
>>>>>>> 378e9d3
            if u.path == "/api/motionfont":
                filename = q["font"]
                folder = Path(motions.catalog(motions.catalog_stamp())["fonts_dir"]).resolve()
                font = (folder / filename).resolve()
                if font.parent != folder or font.suffix.lower() not in {".ttf",".otf",".ttc",".otc"} or not font.is_file():
                    return self.send(404, {"error": "Font unavailable"})
                return self.send(200, font.read_bytes(), "application/octet-stream")
            if u.path == "/api/projects": return self.send(200, [{**x, "name": Path(x["folder"]).name, "where": where(x["folder"]), **project_info(x)} for x in registry()])
            if u.path == "/api/tracker": return self.send(200, tracker())
            if u.path == "/api/learn": return self.send(200, learn.listing())
            if u.path == "/api/lutfile":  # the text of one colour look of the LUT folder: the review screen applies it to the preview itself
                f = Path(q.get("file", ""))
                if not (f.suffix.lower() == ".cube" and f.is_file() and f.parent == clip.LUTS): return self.send(404, {"error": "not a look"})
                return self.send(200, f.read_bytes(), "text/plain; charset=utf-8")
            if u.path == "/api/luts": return self.send(200, {"folder": str(clip.LUTS), "ok": clip.LUTS.is_dir(), "files": [{"file": str(f), "name": f.stem} for f in sorted(clip.LUTS.glob("*.cube"))] if clip.LUTS.is_dir() else []})
            if u.path == "/api/brollcatalog":
                files = broll.assets()
                descriptions = broll.descriptions()
                return self.send(200, [{"file": f, "description": descriptions.get(f, ""), "category": category}
                                       for category, _, group in broll.library_entries(files) for f in group])
            a = args_for(q.get("out", ""))
            if u.path == "/api/music":
                p = clip.load(a); c = q["clip"]
                if c not in p["resolved"]: raise ValueError("Unknown clip")
                return self.file(clip.music.bed(p,c,clip.eff_segs(p,c)))
            if u.path == "/api/wordstatus":
                job = WORD_JOBS.get(a.out)
                log = clip.pdir(a)/"words.log"
                failed = job and job.poll() not in (None,0)
                return self.send(200,{"ready":(clip.pdir(a)/".cache"/"words.json").exists(),
                                      "failed":log.read_text(errors="replace")[-450:] if failed and log.exists() else ""})
            if u.path == "/api/captionfont":
                path = captions.imported(clip.APPDATA/"caption-fonts")[q["font"]]
                return self.send(200,path.read_bytes(),"font/otf" if path.suffix==".otf" else "font/ttf")
            if u.path == "/api/status": return self.send(200, status(a))
            if u.path == "/api/exportstatus": return self.send(200, export_status(a))
            if u.path == "/api/exportinfo": return self.send(200, export_info(a))
            if u.path == "/api/plan": return self.send(200, plan_of(a))
            if u.path == "/api/chatgpt": return self.send(200, {"text": clip.chatgpt_text(a)})
            if u.path == "/api/project":
                with LOCK: return self.send(200, payload(a))
            if u.path == "/api/wave": return self.send(200, wave(a, float(q["t0"]), float(q["t1"]), min(int(q.get("n", 800)), 3000)))
            if u.path == "/video": return self.video(a, q.get("v"))
            if u.path == "/api/titlecard":  # live preview of the card for one clip; the query can override what is saved (unsaved slider moves)
                p = clip.load(a); c = q["clip"]
                icon = clip.card_icon(p, c, q.get("icon"))
                o = clip.card_opts(p, c); buf = io.BytesIO()
                im = titlecard.render(q.get("title", clip.card_title(p, c)), icon, float(q.get("size", o[0])), float(q.get("dx", o[1])), float(q.get("dy", o[2])), float(q.get("isx", o[3])), float(q.get("isy", o[4])))
                if q.get("crop"):  # only the top part, where the icon and the title are: full width, down to the last box
                    bb = im.getchannel("A").getbbox(); im = im.crop((0, 0, titlecard.W, min(titlecard.H, (bb[3] if bb else 280) + 24)))
                im.save(buf, "PNG")
                return self.send(200, buf.getvalue(), "image/png")
            if u.path == "/api/icon":  # the icon this clip's card will use, as a small rounded image (empty = none)
                p = clip.load(a); ic = clip.card_icon(p, q["clip"])
                if not ic: return self.send(204, b"")
                buf = io.BytesIO(); titlecard.logo_tile(ic, 96, "").save(buf, "PNG"); return self.send(200, buf.getvalue(), "image/png")
            if u.path == "/api/brollfile":
                file = q.get("file", "")
                p = clip.load(a)
                added = any(shot["file"] == file for shots in p.get("broll_add", {}).values() for shot in shots)
                if not ((added or file in broll.assets().values()) and broll.media_file(file)):
                    return self.send(404, {"error": "not a B-roll"})
                return self.file(Path(file))
            if u.path == "/api/cliptext": return self.send(200, {"text": icons.clip_text(clip.load(a), q["clip"], *clip_src(a))})
            if u.path == "/api/brolls":  # every B-roll card of the stream (ticked clips), for the timeline: where each one sits in the source video
                p = clip.load(a)
                return self.send(200, [{"clip": c, "key": x["key"], "t": x["t"], "file": x["file"], "limit": broll.seconds(x["file"]), "src": x["src"], "dur": x["dur"], "name": x["name"], "manual": bool(x.get("manual")), "planned": "plan_id" in x} for c in p["resolved"] if p["decisions"].get(c, {}).get("include", True) for x in clip.broll_of(p, c)])
            if u.path == "/api/broll":
                p, c = clip.load(a), q["clip"]
                cards = []
                for x in clip.broll_of(p, c):
                    w, h = broll.shape(x["file"])
                    cards.append({**x, "image": broll.is_image(x["file"]), "ar": w / h})
                files = broll.assets()
                return self.send(200, {"broll": cards, "broll_on": p.get("broll", False), "broll_planned": not clip.broll_matches_names(p["resolved"][c]),
                                       "words": bool(clip.words_of(p)), "broll_folder": str(broll.FOLDER), "broll_files": len(files),
                                       "broll_list": [{"file": files[name], "name": broll.base_name(name), "category": category, "takes": len(group)}
                                                      for category, name, group in broll.library_entries(files)]})
            if u.path == "/api/icons":
                p = clip.load(a); det = icons.detect(icons.clip_text(p, q["clip"], *clip_src(a)))
                return self.send(200, {"detected": [d for d in det if d["file"]], "missing": [d for d in det if not d["file"]],
                                       "folder": str(icons.FOLDER), "folder_ok": icons.FOLDER.is_dir(), "count": len(icons.catalog())})
            self.send(404, {"error": "not found"})
        except Exception as e: self.send(400, {"error": str(e)})

    def do_POST(self):
        try:
            b = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            if self.path == "/api/learn": return self.send(200, learn.propose())
            if self.path == "/api/proposal": return self.send(200, learn.decide_proposal(b["id"], b["approve"], b.get("text")))
            if self.path == "/api/rollback": return self.send(200, learn.rollback(b["v"]))
            if self.path == "/api/pick": return self.send(200, pick_folder(bool(b.get("file")), b.get("kind"), b.get("start")))
            if self.path == "/api/extractaudio": return self.send(200, extract_audio(b["video"]))
            if self.path == "/api/revealaudio": return self.send(200, reveal_audio(b["path"]) or {})
            if self.path == "/api/uploaded": return self.send(200, set_uploaded(b["path"], bool(b["value"])))
            if self.path == "/api/opendest": return self.send(200, open_dest(b["path"]) or {})
            if self.path == "/api/openfolder": return self.send(200, open_folder(b["path"]) or {})
            if self.path == "/api/donestream":
                with LOCK: return self.send(200, done_stream(b["folder"]))
            if self.path == "/api/relink":
                with LOCK: return self.send(200, relink(b["out"], b["folder"]))
            if self.path == "/api/new":
                with LOCK: return self.send(200, new_project(b["folder"], long_clips=b.get("long_clips", False)))
            if self.path == "/api/brollcatalog":
                with LOCK: broll.save_descriptions(b.get("descriptions"))
                return self.send(200, {})
            a = args_for(b.get("out", ""))
            if self.path == "/api/musicdefault":
                pool = clip.load(a).get("music") or {}
                if not pool.get("folder"): raise ValueError("Choose a music folder first.")
                (clip.APPDATA / "music-folder.json").write_text(json.dumps(pool["folder"]),encoding="utf-8")
                return self.send(200,{})
            if self.path == "/api/motionpreview":
                p = clip.load(a); c = b["clip"]
                _, item = selected_motion(p, b)
                rows = clip.caption_rows(p,c,[*clip.clip_motions(p,c),item]) if captions.style(p,c)["enabled"] else []
                return self.send(200, {"item": item, "defs": motion_defs([item]), "caption_rows": rows})
            if self.path == "/api/importfont":
                return self.send(200,{"font":captions.import_font(b["file"],clip.APPDATA/"caption-fonts")})
            if self.path == "/api/retrysetup":
                with LOCK: start_setup(a)
                return self.send(200,{})
            if self.path == "/api/reviewpacket":
                return self.send(200, chatgpt_review.packet(a))
            if self.path == "/api/importfixes":
                reply = json.loads(Path(b["file"]).read_text(encoding="utf-8-sig"))
                result = chatgpt_review.apply(a, reply)
                if result["ready"]:
                    with LOCK:
                        clip.register_project(argparse.Namespace(folder=a.folder, out=result["folder"]))
                return self.send(200, result)
            if self.path == "/api/trimsilence": return self.send(200, trim_silence(a, b["clip"]))
            if self.path == "/api/export":
                return self.send(200, start_export(a, b["clips"], b.get("nvenc", False), b.get("quiet", True), b.get("at"), b.get("dest"), b.get("copy")) or {})
            if self.path == "/api/exportxml":
                with LOCK: return self.send(200, clip.export_xml(a, b.get("dest") or str(clip.default_dest(a.folder, clip.load(a).get("mode")))))
            if self.path == "/api/xmlinfo":
                with LOCK: return self.send(200, premiere_plan(a, b["xml"]))
            if self.path == "/api/exportcancel": return self.send(200, cancel_export(a) or {})
            if self.path == "/api/open": return self.send(200, show_in_folder(a, b["path"]) or {})
            if self.path == "/api/transcribe":
                with LOCK:
                    job = WORD_JOBS.get(a.out)
                    if not job or job.poll() is not None:
                        with (clip.pdir(a)/"words.log").open("w") as log:
                            WORD_JOBS[a.out] = subprocess.Popen([sys.executable,"-u",str(HERE/"clip.py"),"transcribe",a.folder,"--out",a.out],
                                stdout=log,stderr=subprocess.STDOUT)
                return self.send(200, {})
            if self.path == "/api/footages": return self.send(200, subprocess.Popen(["explorer", str(icons.FOLDER)]) and {})
            if self.path == "/api/editbroll": return self.send(200, (broll.rules(), os.startfile(broll.ALIASES))[1] or {})  # (the rules call makes the file the first time)
            if self.path == "/api/brollfolder": return self.send(200, subprocess.Popen(["explorer", str(broll.FOLDER)]) and {})
            if self.path == "/api/editaliases": return self.send(200, os.startfile(icons.CFG) or {})
            if self.path == "/api/terminal": return self.send(200, open_terminal(a) or {})
            if self.path == "/api/recut": return self.send(200, start_recut(a, b["clip"]) or {})
            if self.path == "/api/gentitle": return self.send(200, gen_title(a, b["clip"], b.get("engine", "codex")))
            if self.path == "/api/replan": return self.send(200, replan(a))
            if self.path == "/api/loadplan": return self.send(200, load_plan(a))
            if self.path == "/api/claude": return self.send(200, start_claude(a, bool(b.get("dry")), b.get("ts") if b.get("ts") and Path(b["ts"]).is_file() else None, b.get("fix")))
            if self.path == "/api/saveplan":
                f = Path(b["file"]) if b.get("file") else None
                if f and (f.suffix.lower() != ".json" or not f.is_file()): raise ValueError("That is not a .json file.")
                with LOCK: return self.send(200, save_plan(a, f.read_text(encoding="utf-8-sig") if f else b["text"]))
            if self.path == "/api/settitles":  # only the titles change (dry = just report what would change)
                f = Path(b["file"]) if b.get("file") else None
                if f and (f.suffix.lower() != ".json" or not f.is_file()): raise ValueError("That is not a .json file.")
                import retitle
                with LOCK:
                    ch, warn = retitle.apply_titles(a, json.loads(f.read_text(encoding="utf-8-sig")), write=not b.get("dry"))
                    return self.send(200, {"changes": [{"clip": k, "old": o, "new": n} for k, o, n in ch], "warnings": warn})
            if self.path == "/api/adoptplan":
                with LOCK: return self.send(200, adopt_plan(a, b.get("file")))
            if self.path == "/api/resolve": return self.send(200, start_resolve(a) or {})
            with LOCK:
                if self.path == "/api/decide": u = decide(a, b)
                else: return self.send(404, {"error": "not found"})
                self.send(200, {**payload(a), "undone": u} if self.path == "/api/decide" else payload(a))
        except Exception as e: self.send(400, {"error": f"{type(e).__name__}: {e}"})

    def video(self, a, which):
        p = clip.load(a)
        return self.file(Path(p["source"] if which == "orig" else clip.pdir(a) / ".cache" / "proxy.mp4"))

    def file(self, f):  # a video file, with the range requests the browser's player makes
        if not f.exists(): return self.send(404, {"error": "no such video"})
        size = f.stat().st_size
        m = re.match(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
        s = int(m[1]) if m and m[1] else 0
        e = min(int(m[2]), size - 1) if m and m[2] else size - 1
        if m and not m[1] and m[2]: s, e = max(0, size - int(m[2])), size - 1  # suffix range
        if s > e or s >= size:
            self.send_response(416); self.send_header("Content-Range", f"bytes */{size}"); self.end_headers(); return
        self.send_response(206 if m else 200)
        import mimetypes; self.send_header("Content-Type", mimetypes.guess_type(f.name)[0] or "video/mp4"); self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(e - s + 1))
        if m: self.send_header("Content-Range", f"bytes {s}-{e}/{size}")
        self.end_headers()
        try:
            with open(f, "rb") as fh:
                fh.seek(s); left = e - s + 1
                while left > 0:
                    buf = fh.read(min(1 << 20, left))
                    if not buf: break
                    self.wfile.write(buf); left -= len(buf)
        except (ConnectionError, OSError): pass  # the player closes the connection on every seek


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    if port == 8765 and (HERE / "desktop.py").is_file():
        from desktop import serve
        serve("clip")
        sys.exit(0)
    print(f"clip tool review: http://localhost:{port}/")
    ThreadingHTTPServer.allow_reuse_address = False  # on Windows SO_REUSEADDR lets a second copy share the port
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
