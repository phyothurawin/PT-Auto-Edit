"""Edit Tool: the layered editor (subtitles, text, PNG overlays on one video). Served by server.py at /editor.
Everything the page shows is made by the same code that makes the export, so the preview and the export match.
Times in layers and subtitles are SOURCE seconds; `segs` maps them to the exported video (Phase 1: the whole video)."""
import base64, hashlib, io, json, math, os, re, subprocess, sys, tempfile, threading, time, urllib.parse
from pathlib import Path
import clip
import creation_media
import creation_sound
from motion_links import parent_chain

HERE = Path(__file__).parent
APPDATA = clip.APPDATA
SETTINGS = APPDATA / "editor.json"
CACHE = APPDATA / "editor-cache"
DEFAULTS = {"fonts_dir": r"D:\Claude\Video-Editor\Fonts", "image_dir": r"D:\VIDEO EDITING Items\BG and Overlay",
            "broll_dir": r"D:\VIDEO EDITING Items\BG and Overlay\Portrait Footages", "out_dir": "", "recent": []}
IMG_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
VID_EXT = {".mp4", ".mov", ".mkv", ".m4v", ".webm", ".avi"}
COLOR0 = {"bright": 0.0, "contrast": 1.0, "sat": 1.0, "warm": 0.0}
JOBS = {}  # project dir -> {"proxy": {...}, "transcribe": {...}, "export": {...}}
LOCK = threading.Lock()

PRESETS = {  # looks taken from the reference GIFs: word build-up, italic sentence case, chunky condensed caps, plus a highlight look
    "build": {"label": "Build-up", "font": "Poppins-SemiBold.ttf", "size": .036, "upper": True, "reveal": "build", "words": 5, "hl": False, "color": "#FFFFFF", "hi": "#FFD400", "outline": 0, "ocolor": "#000000", "shadow": 0, "bg": ""},
    "italic": {"label": "Italic", "font": "Poppins-ExtraBoldItalic.ttf", "size": .042, "upper": False, "reveal": "build", "words": 4, "hl": False, "color": "#FFFFFF", "hi": "#FFD400", "outline": .004, "ocolor": "#000000", "shadow": .003, "bg": ""},
    "chunky": {"label": "Chunky", "font": "impact.ttf", "size": .062, "upper": True, "reveal": "all", "words": 2, "hl": False, "color": "#FFFFFF", "hi": "#FFD400", "outline": .004, "ocolor": "#000000", "shadow": .004, "bg": ""},
    "pop": {"label": "Pop highlight", "font": "Poppins-Black.ttf", "size": .048, "upper": True, "reveal": "all", "words": 3, "hl": True, "color": "#FFFFFF", "hi": "#FFD400", "outline": .005, "ocolor": "#000000", "shadow": 0, "bg": ""},
}


# ---------------------------------------------------------------- motion library (animations the user can add, edit, remove)
TEMPLATE_DIR = HERE / "template-library"
TEMPLATE_LOCK = threading.RLock()
MOTION_FILE = TEMPLATE_DIR / "motion-library.json"
TRANS_FILE = APPDATA / "transition-library.json"
STACK_FILE = TEMPLATE_DIR / "text-stacks.json"  # saved sets of text layers
PICK_FILE = TEMPLATE_DIR / "my-library.json"  # creations sent to the main screen
# code = the body of a GSAP function. It gets (gsap, tl, T): tl is a paused timeline, T.el the text box, T.chars / T.words the pieces, T.d the length in seconds.
MOTION_DEFAULT = [
    {"id": "pop", "kind": "text", "name": "Pop", "code": "tl.from(T.chars, {scale: 0, opacity: 0, duration: T.d * .45, ease: 'back.out(2.2)', stagger: T.d * .05});"},
    {"id": "rise-blur", "kind": "text", "name": "Rise and blur", "code": "tl.from(T.words, {y: 40, opacity: 0, filter: 'blur(14px)', duration: T.d * .7, ease: 'power3.out', stagger: T.d * .12});"},
    {"id": "typewriter", "kind": "text", "name": "Typewriter", "code": "tl.from(T.chars, {opacity: 0, duration: .01, stagger: T.d / Math.max(1, T.chars.length)});"},
    {"id": "slide", "kind": "text", "name": "Slide in", "code": "tl.from(T.el, {xPercent: -60, opacity: 0, duration: T.d * .8, ease: 'power3.out'});"},
    {"id": "drop", "kind": "text", "name": "Letters drop", "code": "tl.from(T.chars, {yPercent: -120, opacity: 0, duration: T.d * .5, ease: 'bounce.out', stagger: T.d * .04});"},
    # Theo's After Effects presets, measured from his renders (ffx-presets.js). "fixed" = plays at its own speed, the length slider is ignored.
    {"id": "ffx-rightleft", "kind": "text", "fixed": True, "name": "AE: Right left", "code": "FFX.rightLeft(tl, T.el, 0);"},
    {"id": "ffx-blurup", "kind": "text", "fixed": True, "name": "AE: Blur and up (letters)", "code": "FFX.blurUp(tl, T.el, 0);"},
    {"id": "ffx-blurwide", "kind": "text", "fixed": True, "name": "AE: Blur and wide up (words)", "code": "FFX.blurWideUp(tl, T.el, 0);"},
    {"id": "ffx-chroma", "kind": "text", "fixed": True, "name": "AE: Chroma reveal", "code": "FFX.chromaReveal(tl, T.el, 0);"},
    {"id": "ffx-pop", "kind": "text", "fixed": True, "name": "AE: Pop up", "code": "FFX.popUp(tl, T.el, 0);"},
    {"id": "fade", "kind": "text", "name": "Fade in", "code": "tl.from(T.el, {opacity: 0, duration: T.d, ease: 'power1.out'});"},
    # Rebuilt from the reference clips in "My BEST Edits\Reference\text animation".
    # Stacked white type with one green italic serif word sliding in from the right under a heavy horizontal blur.
    {"id": "stack-accent", "kind": "text", "name": "Stacked words (green accent)",
     "defaults": {"font": "Poppins-ExtraBold.ttf", "size": .075, "align": "left", "lh": 1.02, "color": "#FFFFFF",
                  "stroke": 0, "maxw": .8, "x": .5, "y": .5, "text": "Good things\ntake\ntime",
                  "accent": [{"w": "time", "font": "Awesome Serif Italic VAR-VF.ttf", "color": "#7BD88F", "size": 1.2, "italic": True}]},
     "code": "tl.from(T.words, {x: 170, opacity: 0, filter: 'blur(24px)', duration: T.d * .55, ease: 'power4.out', stagger: T.d * .11});"},
    # Three sizes of one phrase: small label, huge gold italic serif caps, small label pushed to the right.
    {"id": "weight-change", "kind": "text", "name": "Weight change (3 lines)",
     "defaults": {"font": "Poppins-Bold.ttf", "size": .034, "align": "left", "lh": 1.05, "color": "#FFFFFF",
                  "stroke": 0, "maxw": .95, "x": .5, "y": .5, "text": "Weight\nCHANGE\nstyle",
                  "accent": [{"w": "change", "font": "Awesome Serif Italic VAR-VF.ttf", "color": "#F0A22E", "size": 3.4, "italic": True},
                             {"w": "style", "indent": 11}]},
     "code": "tl.from(T.words, {y: 26, opacity: 0, filter: 'blur(16px)', duration: T.d * .45, ease: 'power3.out', stagger: T.d * .13});\ntl.from(T.words[1], {scale: .6, duration: T.d * .6, ease: 'back.out(1.7)'}, T.d * .12);"},
    # Green italic serif lead, plain bold middle line, heavier bottom line.
    {"id": "slight-weight", "kind": "text", "name": "Slight weight (3 lines)",
     "defaults": {"font": "Poppins-Bold.ttf", "size": .046, "align": "left", "lh": 1.08, "color": "#FFFFFF",
                  "stroke": 0, "maxw": .86, "x": .5, "y": .5, "text": "designer\nposition text\nmotion",
                  "accent": [{"w": "designer", "font": "Awesome Serif Italic VAR-VF.ttf", "color": "#5FD08A", "size": 2.2, "italic": True},
                             {"w": "motion", "font": "Poppins-ExtraBold.ttf", "size": 1.5}]},
     "code": "tl.from(T.words, {yPercent: 45, opacity: 0, filter: 'blur(12px)', duration: T.d * .5, ease: 'power2.out', stagger: T.d * .1});"},
    # Pixel-block glitch reveal, one line in red.
    {"id": "glitch-block", "kind": "text", "name": "Pixel glitch block",
     "defaults": {"font": "Poppins-Black.ttf", "size": .062, "align": "center", "lh": 1.1, "color": "#FFFFFF",
                  "stroke": 0, "maxw": .9, "x": .5, "y": .5, "text": "DECISION\nmakes a\nbetter script",
                  "accent": [{"w": "decision", "color": "#FF3B30"}]},
     "code": "tl.from(T.chars, {opacity: 0, duration: .02, stagger: {each: .012, from: 'random'}}, 0);\ntl.from(T.chars, {x: (i) => ((i % 3) - 1) * 18, duration: .07, ease: 'none', stagger: {each: .02, from: 'start'}}, 0);\ntl.from(T.words, {skewX: 12, duration: .12, ease: 'steps(3)', stagger: T.d * .09}, 0);"},
]


# Motion graphics: presets that move one shape (T.el) in. T.ease is the Smooth / Elastic / Bounce / Back choice.
GFX_PRESETS = [
    {"id": "gfx-pop", "kind": "graphic", "name": "Pop", "code": "tl.from(T.el, {scale: 0, duration: T.d, ease: T.ease});"},
    {"id": "gfx-slide-up", "kind": "graphic", "name": "Slide up", "code": "tl.from(T.el, {yPercent: 160, opacity: 0, duration: T.d, ease: T.ease});"},
    {"id": "gfx-slide-left", "kind": "graphic", "name": "Slide left", "code": "tl.from(T.el, {xPercent: 160, opacity: 0, duration: T.d, ease: T.ease});"},
    {"id": "gfx-slide-right", "kind": "graphic", "name": "Slide right", "code": "tl.from(T.el, {xPercent: -160, opacity: 0, duration: T.d, ease: T.ease});"},
    {"id": "gfx-drop", "kind": "graphic", "name": "Drop in", "code": "tl.from(T.el, {yPercent: -220, duration: T.d, ease: T.ease});"},
    {"id": "gfx-spin", "kind": "graphic", "name": "Spin in", "code": "tl.from(T.el, {rotation: -180, scale: 0, duration: T.d, ease: T.ease});"},
    {"id": "gfx-stretch", "kind": "graphic", "name": "Stretch", "code": "tl.from(T.el, {scaleX: 0, transformOrigin: 'left center', duration: T.d, ease: T.ease});"},
    {"id": "gfx-wipe", "kind": "graphic", "name": "Wipe", "code": "tl.fromTo(T.el, {clipPath: 'inset(0% 100% 0% 0%)'}, {clipPath: 'inset(0% 0% 0% 0%)', duration: T.d, ease: T.ease});"},
    {"id": "gfx-fade", "kind": "graphic", "name": "Fade", "code": "tl.from(T.el, {opacity: 0, duration: T.d, ease: T.ease});"},
    # for lines: draws on from its tail, then the tail catches up, so the line shoots forward and is gone (a speed line). Length sets how fast.
    {"id": "gfx-shoot", "kind": "graphic", "name": "Shoot forward", "code": "tl.fromTo(T.el, {clipPath: 'inset(0% 100% 0% 0%)'}, {clipPath: 'inset(0% 0% 0% 0%)', duration: T.d * .5, ease: T.ease}).to(T.el, {clipPath: 'inset(0% 0% 0% 100%)', duration: T.d * .5, ease: 'power2.in'});"},
]


# Particle effects (drawn on a canvas by PFX in motion-core.js), rebuilt from "My BEST Edits/Reference/text animation/Circle Spark.mp4" and "Circle Pixel.mp4".
PFX_PRESETS = [
    {"id": "pfx-circle-spark", "kind": "graphic", "name": "Circle spark (dots)", "code": "PFX.spark(tl, T);",
     "defaults": {"shape": "rect", "sw": .9, "sh": .9, "fill": "#e8102a", "bd": 0, "op": 1, "d": .6}},
    {"id": "pfx-circle-pixel", "kind": "graphic", "name": "Circle pixel (squares)", "code": "PFX.pixel(tl, T);",
     "defaults": {"shape": "rect", "sw": .9, "sh": .9, "fill": "#2f6bff", "bd": 0, "op": 1, "d": .5}},
]


NEW_GFX = {"gfx-shoot"}


def with_presets(items):
    """The motion graphic and particle presets are always there unless the user already has their own copies (ids starting gfx- / pfx-)."""
    ids = [str(m.get("id", "")) for m in items]
    for pre, group in (("gfx-", GFX_PRESETS), ("pfx-", PFX_PRESETS)):
        if not any(i.startswith(pre) for i in ids): items = items + [json.loads(json.dumps(m)) for m in group]
        elif pre == "gfx-": items = items + [json.loads(json.dumps(m)) for m in group if m["id"] in NEW_GFX and m["id"] not in ids]  # presets added later still reach a saved library
    return items


def folder_templates():
    out = {}
    for path in sorted((HERE / "templates").glob("*.js")):
        if not path.is_file(): continue
        try:
            code = path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError):
            continue
        if not code.strip(): continue
        name = re.search(r"^//\s*Name:[ \t]*(.+)$", code, re.M | re.I)
        tag = re.search(r"^//\s*Kind:[ \t]*(text|graphic|scene)\s*$", code, re.M | re.I)
        stem = path.stem.lower()
        kind = ("scene" if re.search(r"\bfunction\s+initMotion\s*\(", code) else
                tag[1].lower() if tag else "graphic" if stem.startswith(("gfx-", "graphic-")) else "text")
        # Keep the IDs already used in projects. Other filenames can contain spaces or Unicode.
        uid = stem if re.fullmatch(r"ui-[a-z0-9_-]+", stem) else "file-" + hashlib.sha256(path.name.casefold().encode()).hexdigest()[:20]
        out[uid] = {"id": uid, "kind": kind, "name": (name[1].strip() if name else path.stem)[:60],
                    "code": code, **({"defaults": {"sc": .8}} if kind == "scene" else {}),
                    "sourcePath": str(path.resolve()), "fileVersion": hashlib.sha256(code.encode()).hexdigest()}
    return out


def read_template_file(path):
    try:
        items = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, ValueError):
        return None
    return items if isinstance(items, list) else None


def write_template_file(path, items):
    write_template_text(path, json.dumps(items, indent=1, ensure_ascii=False) + "\n")


def write_template_text(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
    try:
        temp.write_text(content, encoding="utf-8")
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def template_file(path):
    with TEMPLATE_LOCK:
        if path.exists():
            return read_template_file(path)
        items = read_template_file(APPDATA / path.name)
        if items is not None:
            write_template_file(path, items)
        return items


def save_template_file(path, items):
    with TEMPLATE_LOCK:
        write_template_file(path, items)
    return items


def pick_lib():
    return template_file(PICK_FILE) or []


def clean_picks(items):
    """Each item is a creation sent from the Creation screen: a name and doc = {len, bg, pieces}; each piece is a motion layer whose rt0 / rt1 are its start / end inside the creation."""
    out = []
    for m in items[:300] if isinstance(items, list) else []:
        try:
            doc = m.get("doc") if isinstance(m, dict) and m.get("kind") == "creation" and isinstance(m.get("doc"), dict) else None
            pieces = [dict(x) for x in (doc or {}).get("pieces") or [] if isinstance(x, dict) and x.get("type") in ("motion", "sound")][:40]
            if not pieces or len(json.dumps(pieces)) > 500000: continue
            for x in pieces:
                for k in ("t0", "t1", "path"): x.pop(k, None)
<<<<<<< HEAD
                x["rt0"] = max(0.0, float(x.get("rt0") or 0)); x["rt1"] = max(x["rt0"] + (0 if x.get("sound") else .1), float(x.get("rt1") or x["rt0"] + 1))
=======
                if x["type"] == "sound":
                    sound = x["sound"]
                    duration = float(sound["duration"])
                    offset = float(x.get("in", 0))
                    if not (math.isfinite(duration) and 0 <= offset < duration and
                            re.fullmatch(r"[0-9a-f]{64}\.wav", sound["asset"])):
                        raise ValueError("Invalid template sound.")
                    x["rt0"] = max(0, float(x["rt0"]))
                    x["rt1"] = min(float(x["rt1"]), x["rt0"] + duration - offset)
                    if not x["rt0"] < x["rt1"]:
                        raise ValueError("Empty sound.")
                    continue
                x["rt0"] = max(0.0, float(x.get("rt0") or 0)); x["rt1"] = max(x["rt0"] + .1, float(x.get("rt1") or x["rt0"] + 1))
>>>>>>> 378e9d3
            out.append({"id": re.sub(r"[^a-z0-9_-]+", "-", str(m.get("id") or "pick").lower()).strip("-") or "pick", "kind": "creation", "name": str(m.get("name") or "Creation")[:80],
                        "category": str(m.get("category") or "").strip()[:60],
                        "doc": {"len": min(60.0, max(.5, float(doc.get("len") or 3))), "bg": doc.get("bg") if doc.get("bg") in ("black", "white", "gray") else "black", "pieces": pieces}})
        except (KeyError, TypeError, ValueError): continue
    return out


def save_pick_lib(items, previous=None):
    with TEMPLATE_LOCK:
        if previous is not None and pick_lib() != previous:
            raise ValueError("My Templates changed in another window. Reload before making this change.")
        return save_template_file(PICK_FILE, clean_picks(items))


def save_one_pick(item, previous):
    cleaned = clean_picks([item])
    if not cleaned or len(cleaned[0]["doc"]["pieces"]) != len(item["doc"]["pieces"]):
        raise ValueError("The template exceeds the layer or size limit.")
    entry, = cleaned
    with TEMPLATE_LOCK:
        items = list(pick_lib())
        i = next((i for i, old in enumerate(items) if old["id"] == entry["id"]), None)
        if previous is None and i is None:
            if len(items) >= 300:
                raise ValueError("My Templates is full.")
            items.append(entry)
        elif i is not None and items[i]["doc"] == previous:
            items[i] = {**items[i], "doc": entry["doc"]}
        elif i is None or items[i] != entry:
            raise ValueError("The saved template changed. Reopen it or save a new copy.")
        return save_template_file(PICK_FILE, items)


def delete_template_folder(kind, name, expected_ids):
    """Delete only the confirmed contents, including if two editor windows are open."""
    with TEMPLATE_LOCK:
        if kind == "category" and name:
            items = pick_lib()
            targets = [x for x in items if x.get("category") == name]
            file = PICK_FILE
        elif kind == "stacks":
            items = targets = stack_lib()
            file = STACK_FILE
        elif kind == "styles":
            # Only user-created style records live in this virtual folder.
            items = template_file(MOTION_FILE) or []
            targets = [x for x in items if x.get("styleOf")]
            file = MOTION_FILE
        else:
            raise ValueError("Choose a user template folder.")
        ids = {x["id"] for x in targets}
        if ids != set(expected_ids):
            raise ValueError("Folder contents changed. Reload before deleting.")
        save_template_file(file, [x for x in items if x.get("id") not in ids])


def motion_metadata(item):
    if item.get("id") == "stack-accent" or (
        item.get("kind") == "text" and re.search(r"\bstack(?:ed)?[\s_-]+words\b", item.get("name", ""), re.I)
    ):
        defaults = item.get("defaults") or {}
        if item.get("id") == "stack-accent" and defaults.get("x") == .42 and defaults.get("maxw") == .9:
            defaults = {**defaults, "x": .5, "maxw": .8}
        return {**item, "stackPreset": True, "defaults": defaults}
    return item


def motion_lib(*, migrate=True):
    with TEMPLATE_LOCK:
        files = folder_templates()
        saved = template_file(MOTION_FILE) if migrate else read_template_file(MOTION_FILE if MOTION_FILE.exists() else APPDATA / MOTION_FILE.name)
        items = []
        records = []
        migrated = False
        for record in saved if saved is not None else MOTION_DEFAULT:
            if not isinstance(record, dict): continue
            uid = record.get("id")
            source = files.get(uid)
            # Older releases saved verbatim copies of the bundled JS. Link identical
            # copies once, but keep any personally edited code or defaults.
            if source and not record.get("folderRef") and all(record.get(k) == source.get(k) for k in ("name", "kind", "code", "defaults")):
                record = {"id": uid, "folderRef": True, **({"hidden": True} if record.get("hidden") else {})}
                migrated = True
            records.append(record)
            if record.get("folderRef"):
                if not source: continue
                item = {**source, **record}
            else:
                item = {**record, "sourcePath": str((MOTION_FILE if saved is not None else HERE / "editor.py").resolve())}
            items.append(motion_metadata(item))
        if migrated and migrate: write_template_file(MOTION_FILE, records)
        present = {item["id"] for item in items}
        items = with_presets(items)
        for item in items:
            item.setdefault("sourcePath", str((HERE / "editor.py").resolve()))
        return items + [{**item, "folderRef": True} for uid, item in files.items() if uid not in present]


def stack_lib():
    return template_file(STACK_FILE) or []


def save_stack_lib(items):
    """Each stack: a name and 1-12 text / motion layers; a layer's start and end are kept relative to the stack's first layer (rt0, rt1)."""
    out = []
    for st in items[:100] if isinstance(items, list) else []:
        if not isinstance(st, dict): continue
        ls = [dict(l) for l in (st.get("layers") or []) if isinstance(l, dict) and l.get("type") in ("text", "motion", "sound")][:12]
        for l in ls:
            for k in ("t0", "t1", "path"): l.pop(k, None)
<<<<<<< HEAD
            l["rt0"] = max(0.0, float(l.get("rt0") or 0)); l["rt1"] = max(l["rt0"] + (0 if l.get("sound") else .2), float(l.get("rt1") or l["rt0"] + 1))
=======
            if l["type"] == "sound": continue
            l["rt0"] = max(0.0, float(l.get("rt0") or 0)); l["rt1"] = max(l["rt0"] + .2, float(l.get("rt1") or l["rt0"] + 1))
>>>>>>> 378e9d3
        if ls: out.append({"id": re.sub(r"[^a-z0-9_-]+", "-", str(st.get("id") or "stack").lower()).strip("-") or "stack", "name": str(st.get("name") or "Stack")[:60], "layers": ls})
    return save_template_file(STACK_FILE, out)


def trans_lib():
    if TRANS_FILE.exists():
        try:
            x = json.loads(TRANS_FILE.read_text(encoding="utf-8"))
            if isinstance(x, list): return x
        except Exception: pass
    return [{"name": f.stem, "path": str(f), "w": 1, "blend": "screen", "cat": "transition", "kind": "video"} for f in sorted((HERE / "Assets" / "sfx").glob("*.mp4"))]


def save_trans_lib(items):
    out = []
    for t in items if isinstance(items, list) else []:
        if not isinstance(t, dict) or not t.get("path"): continue
        m = {"name": str(t.get("name") or Path(t["path"]).stem)[:60], "path": str(t["path"]), "w": min(1, max(.1, float(t.get("w", 1)))), "blend": str(t.get("blend") or "screen"), "cat": "effect" if t.get("cat") == "effect" else "transition", "kind": "png" if t.get("kind") == "png" else "video"}
        if t.get("sfx"): m.update({"sfx": str(t["sfx"]), "sfx_vol": float(t.get("sfx_vol", 1)), "sfx_at": max(0, float(t.get("sfx_at", 0))), "sfx_len": max(0, float(t.get("sfx_len", 0)))})
        out.append(m)
    APPDATA.mkdir(parents=True, exist_ok=True); TRANS_FILE.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8"); return out


def save_motion_lib(items):
    out, seen = [], set()
    for m in items if isinstance(items, list) else []:
        if not isinstance(m, dict) or not str(m.get("code", "")).strip(): continue
        i = re.sub(r"[^a-z0-9_-]+", "-", str(m.get("id") or m.get("name") or "anim").lower()).strip("-") or "anim"
        while i in seen: i += "-2"
        seen.add(i); dft = m.get("defaults")
        item = {"id": i, "kind": m.get("kind") if m.get("kind") in ("graphic", "scene") else "text", "name": str(m.get("name") or i)[:60], "code": str(m["code"])[:3000000],
                **({"fixed": True} if m.get("fixed") else {}), **({"defaults": dft} if isinstance(dft, dict) else {})}
        if m.get("styleOf"):
            item.update(styleOf=str(m["styleOf"]), styleName=str(m.get("styleName") or item["name"])[:60])
        if m.get("hidden"): item["hidden"] = True
        # Unmodified disk templates stay live, even if their JS changed since the
        # editor opened. Editing its code explicitly creates a library override.
        if m.get("folderRef") and m.get("id") == i and not m.get("styleOf"):
            item = {"id": i, "folderRef": True, **({"hidden": True} if m.get("hidden") else {})}
        out.append(item)
    with TEMPLATE_LOCK:
        # Keep references to temporarily missing files (including hidden ones).
        out.extend(r for r in template_file(MOTION_FILE) or [] if isinstance(r, dict) and r.get("folderRef") and r.get("id") not in seen)
        save_template_file(MOTION_FILE, out)
        return motion_lib()


# ---------------------------------------------------------------- settings, projects
def settings():
    s = dict(DEFAULTS)
    if SETTINGS.exists():
        try: s.update(json.loads(SETTINGS.read_text(encoding="utf-8")))
        except Exception: pass
    if s["fonts_dir"] == DEFAULTS["fonts_dir"] and not Path(s["fonts_dir"]).is_dir():
        s["fonts_dir"] = str(APPDATA / "fonts")
    return s


def save_settings(s):
    APPDATA.mkdir(parents=True, exist_ok=True); SETTINGS.write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding="utf-8")


def new_subs(preset="build"):
    return {"on": True, "preset": preset, **{k: v for k, v in PRESETS[preset].items() if k != "label"}, "y": .72, "x": .5}


def project_dir(video):
    v = Path(video); return v.parent / f"{v.stem} (edit)"


def open_video(video):
    v = Path(video)
    if not v.is_file(): raise ValueError(f"No such file: {video}")
    d = project_dir(v); d.mkdir(exist_ok=True); f = d / "project.json"
    if f.exists(): p = json.loads(f.read_text(encoding="utf-8-sig"))
    else:
        m = clip.probe(v)
        p = {"v": 1, "source": str(v), "width": m["width"], "height": m["height"], "fps": m["fps"], "duration": m["duration"],
             "segs": [[0.0, round(m["duration"], 3)]], "subs": new_subs(), "layers": []}
        f.write_text(json.dumps(p, indent=1, ensure_ascii=False), encoding="utf-8")
    s = settings(); s["recent"] = [str(d)] + [x for x in s["recent"] if x != str(d)][:11]; save_settings(s)
    return str(d)


def check(proj):
    """The project folder from the page, only if it is one we opened."""
    d = Path(proj)
    if str(d) not in settings()["recent"] or not (d / "project.json").is_file(): raise ValueError("Unknown project: open the video first")
    return d


def load(d):
    p = json.loads((d / "project.json").read_text(encoding="utf-8-sig")); p["color"] = {**COLOR0, **p.get("color", {})}; return p


def save(d, p):
    q = load(d)
    for k in ("subs", "layers", "segs", "color", "audio", "mute_video"):
        if k in p: q[k] = p[k]
    if "segs" in p: q["segs"] = clean_segs(p["segs"], q["duration"])
    (d / "project.json").write_text(json.dumps(q, indent=1, ensure_ascii=False), encoding="utf-8"); return q


def words(d):
    f = d / "words.json"; return json.loads(f.read_text(encoding="utf-8")) if f.exists() else []


def status(d):
    j = JOBS.get(str(d), {}); p = load(d)
    return {"proxy": (d / PROXY).exists(), "words": (d / "words.json").exists(), "nwords": len(words(d)), "jobs": {k: {x: y for x, y in v.items() if x != "proc"} for k, v in j.items()},
            "exports": sorted(str(x) for x in out_folder(d).glob("*.mp4")) if out_folder(d).exists() else [], "out": str(out_folder(d)), "duration": p["duration"]}


def job(d, name, **kw):
    with LOCK: JOBS.setdefault(str(d), {}).setdefault(name, {}).update(kw)


# ---------------------------------------------------------------- proxy + transcript
PROXY = "proxy-hd.mp4"  # fallback preview copy, built only when the browser cannot play the original


def start_proxy(d, p):
    if (d / PROXY).exists() or JOBS.get(str(d), {}).get("proxy", {}).get("state") == "running": return
    def run():
        job(d, "proxy", state="running"); out = d / "proxy-hd.part.mp4"
        w = 1080 if p["height"] > p["width"] else 1920; w = min(w, p["width"]) // 2 * 2
        tail = ["-vf", f"scale={w}:-2:flags=lanczos", "-g", str(max(1, round(p["fps"]))), "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", str(out)]
        try:
            try: subprocess.run(["ffmpeg", "-v", "error", "-y", "-hwaccel", "cuda", "-i", p["source"], "-c:v", "h264_nvenc", "-preset", "p4", "-cq", "21", *tail], check=True)
            except Exception: subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", p["source"], "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", *tail], check=True)
            os.replace(out, d / PROXY); job(d, "proxy", state="done")
        except Exception as e: job(d, "proxy", state="error", error=str(e))
    threading.Thread(target=run, daemon=True).start()


def start_transcribe(d, force=False):
    if JOBS.get(str(d), {}).get("transcribe", {}).get("state") == "running": return
    p = load(d)
    def run():
        job(d, "transcribe", state="running", pct=0)
        try:
            import numpy as np
            raw = subprocess.run(["ffmpeg", "-v", "error", "-i", p["source"], "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True, check=True).stdout
            audio = np.frombuffer(raw, dtype="float32"); W = []
            segs, _ = clip.whisper_model().transcribe(audio, word_timestamps=True, language="en", vad_filter=True, condition_on_previous_text=True)
            for g in segs:
                W += [[x.word.strip(), round(x.start, 2), round(x.end, 2)] for x in g.words if x.word.strip()]
                job(d, "transcribe", pct=round(min(1, g.end / max(1, p["duration"])) * 100))
            (d / "words.json").write_text(json.dumps(W), encoding="utf-8"); job(d, "transcribe", state="done", pct=100, words=len(W))
        except Exception as e: job(d, "transcribe", state="error", error=str(e))
    threading.Thread(target=run, daemon=True).start()


# ---------------------------------------------------------------- fonts
_FONTS = {}


def fonts(include_variable=False):
    """List usable fonts. Browser-rendered motion can also use variable fonts at their default axes."""
    from PIL import ImageFont
    fd = Path(settings()["fonts_dir"]); out = []
    if not fd.is_dir(): return out
    for f in sorted(fd.iterdir(), key=lambda x: x.name.lower()):
        if f.suffix.lower() not in (".ttf", ".otf", ".ttc", ".otc"): continue  # every font file Pillow and the browser both read
        if f.name not in _FONTS:
            try:
                ft = ImageFont.truetype(str(f), 20)
                try: ft.get_variation_names(); var = True
                except Exception: var = False
                fam, sty = ft.getname(); _FONTS[f.name] = {"file": f.name, "family": fam, "style": sty, "variable": var}
                if var:  # a weight axis gets a slider: [lowest, highest, default]
                    for a in ft.get_variation_axes():
                        nm = a["name"].decode() if isinstance(a["name"], bytes) else str(a["name"])
                        if nm.lower().startswith("weight"): _FONTS[f.name]["wght"] = [a["minimum"], a["maximum"], a["default"]]
            except Exception: _FONTS[f.name] = None
        if _FONTS[f.name] and (include_variable or not _FONTS[f.name]["variable"]): out.append(_FONTS[f.name])
    return out


def import_font(name, encoded):
    from PIL import ImageFont
    if not isinstance(name, str) or name != Path(name).name or any(c in name for c in '/\\:') or Path(name).suffix.lower() not in {".ttf", ".otf"}:
        raise ValueError("Choose a TTF or OTF font.")
    if len(encoded) > 45_000_000:
        raise ValueError("Choose a font under 32 MB.")
    raw = base64.b64decode(encoded, validate=True)
    ImageFont.truetype(io.BytesIO(raw), 20)
    folder = Path(settings()["fonts_dir"])
    folder.mkdir(parents=True, exist_ok=True)
    with TEMPLATE_LOCK:
        target = folder / name
        if target.exists() and target.read_bytes() != raw:
            target = target.with_name(f"{target.stem}-{hashlib.sha256(raw).hexdigest()[:12]}{target.suffix}")
        if not target.exists():
            with tempfile.NamedTemporaryFile(dir=folder, delete=False) as f:
                f.write(raw)
            try:
                os.replace(f.name, target)
            finally:
                Path(f.name).unlink(missing_ok=True)
        _FONTS.pop(target.name, None)
    return {"file": target.name, "fonts": fonts(include_variable=True)}


def font_path(name):
    fd = Path(settings()["fonts_dir"]); f = fd / Path(name or "").name
    if f.is_file(): return f
    av = fonts()
    if not av: raise ValueError(f"No fonts found in {fd}")
    return fd / av[0]["file"]


# ---------------------------------------------------------------- time mapping
def clean_segs(segs, dur):
    """Kept pieces of the video, sorted, inside the video, no empty ones. Never empty: falls back to the whole video."""
    out = sorted([round(max(0.0, float(a)), 3), round(min(float(dur), float(b)), 3)] for a, b in segs)
    out = [s for s in out if s[1] - s[0] >= .05]
    return out or [[0.0, round(float(dur), 3)]]


def merged(segs):
    """Neighbouring pieces that touch are one piece for ffmpeg (a split with nothing cut out is not a cut)."""
    out = []
    for s, e in segs:
        if out and abs(out[-1][1] - s) < .02: out[-1][1] = e
        else: out.append([s, e])
    return [tuple(x) for x in out]


_AUDIO = {}


def has_audio(path):
    if path not in _AUDIO:
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", str(path)], capture_output=True)
        _AUDIO[path] = bool(r.stdout.strip())
    return _AUDIO[path]


def to_clip(t, segs):
    """Source second -> exported second (None when that moment is cut out)."""
    off = 0.0
    for s, e in segs:
        if s <= t <= e: return t - s + off
        off += e - s
    return None


def windows(t0, t1, segs):
    """The exported-time stretches during which something that lives from t0 to t1 (source seconds) is on screen."""
    out, off = [], 0.0
    for s, e in segs:
        a, b = max(t0, s), min(t1, e)
        if b > a: out.append((round(a - s + off, 6), round(b - s + off, 6)))
        off += e - s
    return out


# ---------------------------------------------------------------- text -> PNG
def rgba(c, default=(255, 255, 255, 255)):
    c = (c or "").lstrip("#")
    try:
        if len(c) == 6: return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), 255)
        if len(c) == 8: return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), int(c[6:8], 16))
    except ValueError: pass
    return default


def render_text(s, W, H):
    """A text layer as a tight transparent PNG at the video's own size. Returns (path, width, height). The page shows this very file and the export lays it on the video."""
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
    spec = {k: s.get(k) for k in ("text", "font", "wght", "size", "color", "stroke", "scolor", "shadow", "bg", "pad", "upper", "maxw", "align", "grad", "color2", "gang", "gpos", "rot")}
    key = hashlib.md5(json.dumps([spec, W, H], sort_keys=True).encode()).hexdigest()[:16]
    CACHE.mkdir(parents=True, exist_ok=True); out = CACHE / f"t{key}.png"
    px = max(8, round((s.get("size") or .05) * H)); font = ImageFont.truetype(str(font_path(s.get("font"))), px)
    if s.get("wght") is not None:  # variable font: set the weight axis
        try:
            ax = font.get_variation_axes(); vals = [a["default"] for a in ax]
            for i, a in enumerate(ax):
                if (a["name"].decode() if isinstance(a["name"], bytes) else str(a["name"])).lower().startswith("weight"): vals[i] = min(a["maximum"], max(a["minimum"], float(s["wght"])))
            font.set_variation_by_axes(vals)
        except Exception: pass
    sw = round((s.get("stroke") or 0) * H); sh = round((s.get("shadow") or 0) * H); pad = round((s.get("pad") or 0) * H) if s.get("bg") else 0
    text = (s.get("text") or " ").upper() if s.get("upper") else (s.get("text") or " ")
    maxw = max(50, (s.get("maxw") or .8) * W - 2 * (pad + sw)); lines = []
    for para in text.split("\n"):
        cur = ""
        for w in para.split(" "):
            t = (cur + " " + w).strip()
            if cur and font.getlength(t) > maxw: lines.append(cur); cur = w
            else: cur = t
        lines.append(cur)
    asc, desc = font.getmetrics(); lh = round((asc + desc) * 1.08); m = sw + pad + sh + 2
    tw = max(round(font.getlength(l)) for l in lines); cw, ch = tw + 2 * m, lh * len(lines) + 2 * m
    img = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    if s.get("bg"): ImageDraw.Draw(img).rounded_rectangle([m - pad, m - pad, cw - m + pad, ch - m + pad], radius=round(pad * .8), fill=rgba(s["bg"]))
    anchor = {"left": "la", "right": "ra"}.get(s.get("align"), "ma"); ax = {"left": m, "right": cw - m}.get(s.get("align"), cw / 2)
    if sh:
        lay = Image.new("RGBA", (cw, ch), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
        for i, l in enumerate(lines): d.text((ax + sh, m + i * lh + sh), l, font=font, fill=(0, 0, 0, 170), anchor=anchor, stroke_width=sw, stroke_fill=(0, 0, 0, 170))
        img.alpha_composite(lay.filter(ImageFilter.GaussianBlur(max(1, sh / 2))))
    d = ImageDraw.Draw(img)
    for i, l in enumerate(lines): d.text((ax, m + i * lh), l, font=font, fill=rgba(s.get("color")), anchor=anchor, stroke_width=sw, stroke_fill=rgba(s.get("scolor"), (0, 0, 0, 255)))
    if s.get("grad"):  # colour gradient over the letters: draw the plain letter shapes as a mask, fill them from the gradient (the outline stays)
        mk = Image.new("L", (cw, ch), 0); dm = ImageDraw.Draw(mk)
        for i, l in enumerate(lines): dm.text((ax, m + i * lh), l, font=font, fill=255, anchor=anchor)
        img.paste(gradient_image((cw, ch), (m, m, cw - m, ch - m), s.get("color"), s.get("color2"), s.get("gang"), s.get("gpos")), (0, 0), mk)
    if s.get("rot"):
        img = img.rotate(-float(s["rot"]), resample=Image.Resampling.BICUBIC, expand=True)
    img.save(out); return out, *img.size


def gradient_image(size, box, c1, c2, ang, pos):
    """A linear gradient (angle 0 = up, 90 = right; halfway colour at pos%) spread over `box` (x0, y0, x1, y1) of an RGBA image of `size`. The editor draws the same thing with CSS."""
    import numpy as np
    from PIL import Image
    w, h = size; x0, y0, x1, y1 = box; a = math.radians(90 if ang is None else float(ang)); sa, ca = math.sin(a), math.cos(a)
    ln = max(1.0, abs((x1 - x0) * sa) + abs((y1 - y0) * ca)); yy, xx = np.mgrid[0:h, 0:w]
    t = np.clip(((xx + .5 - (x0 + x1) / 2) * sa - (yy + .5 - (y0 + y1) / 2) * ca) / ln + .5, 0, 1)
    hint = min(.95, max(.05, (50 if pos is None else float(pos)) / 100)); t = np.where(t < hint, .5 * t / hint, .5 + .5 * (t - hint) / (1 - hint))  # halfway colour sits at `pos`, like the page's gradient
    p, q = np.array(rgba(c1)[:3], float), np.array(rgba(c2 or c1)[:3], float)
    rgb = p + (q - p) * t[..., None]; out = np.dstack([rgb, np.full((h, w), 255.0)])
    return Image.fromarray(out.round().astype("uint8"), "RGBA")


# ---------------------------------------------------------------- moving text (rendered frame by frame in headless Chrome, cached)
SHADOW_KEYS = ("shadowOn", "shadowColor", "shadowOpacity", "shadowX", "shadowY", "shadowBlur")
TEXT_KEYS = SHADOW_KEYS + ("text", "font", "size", "color", "stroke", "scolor", "shadow", "bg", "pad", "upper", "maxw", "autoWidth", "templateRate", "placeScale", "stretchX", "stretchY", "fillOpacity", "outlineOpacity", "fillTransparent", "align", "lh", "accent", "stack", "allWordStyle", "wordStyles",
             "wght", "grad", "color2", "gang", "gpos", "shape", "sw", "sh", "fill", "bd", "bdc", "rad", "op", "eo", "ea", "textEase", "textEaseStrength", "out", "od", "kf", "kax", "kay", "rot", "tps", "tpe", "mb")  # kax / kay: keyframe pivot within the layer


def motion_clips(p, report=None, *, cache=None, library=None):
    """Transparent PNG frames for every motion layer. Returns {id(layer): (folder, meta)}. A layer is rendered once and reused until its look or animation changes (position is not part of it)."""
    W, H, fps = p["width"], p["height"], round(p.get("fps") or 30); lib = {m["id"]: m for m in (motion_lib() if library is None else library)}
    vend = HERE / "vendor"; stamp = [(vend / f).stat().st_mtime for f in ("gsap.min.js", "ffx-presets.js", "motion-core.js", "motion-player.js", "scene-core.js", "CustomEase.min.js", "ui-kit.js")] + [(HERE / "render_motion.js").stat().st_mtime]
    cache = CACHE if cache is None else cache
    found, todo = {}, []
    for L in p["layers"]:
        if L["type"] != "motion" or L.get("off"): continue
        m = lib.get(L.get("anim"))
        if m is None:
            if not L.get("media") and not L.get("stickBase") and not L.get("stickChain") and not L.get("shape") and not L.get("kf") and not L.get("autoWidth") and all(L.get(k, 1) == 1 for k in ("placeScale", "stretchX", "stretchY", "op")) and not L.get("allWordStyle") and not L.get("wordStyles") and L.get("shadowOn") is None: continue
            m = {"code": ""}
        fixed = bool(m.get("fixed") or m.get("kind") == "scene")
        d = 1 if fixed else round(L.get("d") or 1, 3)
        if not m["code"]: d = .001
        scene = m.get("kind") == "scene"; fixed = fixed or scene
        spec = {"words": [str(x) for x in L.get("words") or []], "allWordStyle": L.get("allWordStyle"), "wordStyles": L.get("wordStyles"), "colors": [str(c) for c in L.get("colors") or []], "sc": float(L.get("sc") or 1)} if scene else {k: L.get(k) for k in TEXT_KEYS}
        if scene:
            spec["templateRate"] = L.get("templateRate") or 1
            spec["rot"] = L.get("rot") or 0
            spec.update({key: L.get(key) for key in (*SHADOW_KEYS, "stretchX", "stretchY", "op", "sceneOutline", "scolor")})
        positioned = bool(L.get("stickChain") or L.get("stickBase") or L.get("media") or L.get("clipTransform"))
        if L.get("media"):
            creation_media.asset_path(L["media"]["asset"])
            spec.update(media=L["media"], mediaOffset=L.get("mediaOffset", 0), maskParent=bool(L.get("maskParent")))
        if positioned:
            # Resolve executable presets exclusively from the installed motion library.
            spec.update({k: L.get(k) for k in ("x", "y", "anim", "stickBase", "stickShift")})
            chain = L.get("stickChain", [])
            spec["stickChain"] = chain
            spec["stickDefinitions"] = {uid: lib[uid] for uid in {L.get("anim"), *(c["parent"].get("anim") for c in chain)} if uid in lib}
        if L.get("clipTransform"):
            spec["clipTransform"] = L["clipTransform"]
        if m.get("stackPreset"):
            spec["stackPreset"] = True
        # with an exit or keyframes, the frames cover the whole time the layer is on screen (cuts removed), so they end where the layer ends
        wins = windows(L["t0"], L["t1"], p["segs"]); total = round(wins[-1][1] - wins[0][0], 3) if wins and (positioned or ((L.get("out") or L.get("kf")) and not scene)) else 0
        if (L.get("media") or {}).get("kind") == "image" and not (L.get("stickChain") or L.get("kf") or L.get("out")):
            total = 0
        key = hashlib.md5(json.dumps([spec, m["code"], fixed, d, W, H, fps, stamp, total], sort_keys=True).encode()).hexdigest()[:16]
        out = cache / f"m{key}"; mf = out / "meta.json"
        if not mf.exists() and not any(t["out"] == str(out) for t in todo): todo.append({"out": str(out), "layer": spec, "code": m["code"], "fixed": fixed, "d": d, "scene": scene, "total": total})
        found[id(L)] = out
    if todo:
        if report: report(f"Rendering {len(todo)} moving text layer" + ("s" if len(todo) > 1 else ""))
        cache.mkdir(parents=True, exist_ok=True); jf = cache / "motion-job.json"
        jf.write_text(json.dumps({"W": W, "H": H, "fps": fps, "fontsDir": str(settings()["fonts_dir"]), "vendor": str(vend), "mediaDir": str(creation_media.FOLDER), "items": todo}), encoding="utf-8")
        env = dict(os.environ); env.setdefault("NODE_PATH", str(Path(os.environ.get("APPDATA", "")) / "npm" / "node_modules"))
        r = subprocess.run(["node", str(HERE / "render_motion.js"), str(jf)], capture_output=True, env=env, creationflags=0x08000000 if os.name == "nt" else 0)
        if r.returncode:
            error = r.stderr.decode(errors="replace")
            if "Cannot find module 'puppeteer'" in error:
                raise RuntimeError("Install Puppeteer for the motion renderer with npm install -g puppeteer.")
            raise RuntimeError("Moving text could not be rendered: " + error[-600:])
    return {k: (v, json.loads((v / "meta.json").read_text())) for k, v in found.items()}


# ---------------------------------------------------------------- subtitles
def sub_events(wds, sb, segs):
    """Subtitle events in exported time: [{s, e, first, parts: [{t: text, st: 'off'|'on'|'cur'}]}]. The page draws these and the ASS file is written from the same list."""
    ws = []
    for w, s, e in wds:
        a = to_clip((s + e) / 2, segs)
        if a is None: continue
        ws.append([w, max(0.0, a - (e - s) / 2), a + (e - s) / 2])
    n = max(1, int(sb.get("words") or 4)); groups, cur = [], []
    for w in ws:
        if cur and (len(cur) >= n or w[1] - cur[-1][2] > .7 or re.search(r"[.?!]$", cur[-1][0])): groups.append(cur); cur = []
        cur.append(w)
    if cur: groups.append(cur)
    up = bool(sb.get("upper")); ev = []
    for gi, g in enumerate(groups):
        nxt = groups[gi + 1][0][1] if gi + 1 < len(groups) else 1e9; gend = min(g[-1][2] + .25, nxt)
        txt = [(x[0].upper() if up else x[0]) for x in g]
        if sb.get("reveal") == "all" and not sb.get("hl"):
            ev.append({"s": g[0][1], "e": max(gend, g[0][1] + .1), "first": True, "parts": [{"t": t, "st": "on"} for t in txt]}); continue
        for i in range(len(g)):
            s0 = g[i][1] if i else g[0][1]; e0 = g[i + 1][1] if i + 1 < len(g) else gend
            if e0 - s0 < .04: e0 = s0 + .04
            parts = [{"t": t, "st": ("off" if (sb.get("reveal") == "build" and j > i) else ("cur" if (j == i and (sb.get("hl") or sb.get("reveal") == "build")) else "on"))} for j, t in enumerate(txt)]
            ev.append({"s": s0, "e": e0, "first": i == 0, "parts": parts})
    for ev_ in ev: ev_["s"], ev_["e"] = round(ev_["s"], 3), round(ev_["e"], 3)
    return ev


def ass_time(t):
    t = max(0, t); h, r = divmod(t, 3600); m, s = divmod(r, 60); return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def ass_col(c, alpha=0):
    r, g, b, a = rgba(c); return f"&H{alpha:02X}{b:02X}{g:02X}{r:02X}"


def ass_font(name):
    fam, sty = next((f["family"], f["style"]) for f in fonts() if f["file"] == font_path(name).name) if any(f["file"] == font_path(name).name for f in fonts()) else (font_path(name).stem, "Regular")
    return fam, int(sty.lower() in ("bold", "bold italic")), int("italic" in sty.lower())


def font_ratio(name):
    """ASS font size is the line height (ascent + descent), the page and the PNGs use the em size: this converts one to the other."""
    from PIL import ImageFont
    a, dsc = ImageFont.truetype(str(font_path(name)), 1000).getmetrics(); return (a + dsc) / 1000


def build_ass(p, sb, segs, wds):
    W, H = p["width"], p["height"]; fam, bold, ital = ass_font(sb.get("font"))
    px = round((sb.get("size") or .03) * H * font_ratio(sb.get("font"))); ol = (sb.get("outline") or 0) * H; sh = (sb.get("shadow") or 0) * H
    box = bool(sb.get("bg")); border = 3 if box else 1
    ocol = ass_col(sb["bg"]) if box else ass_col(sb.get("ocolor"), 0)
    outline = round(.012 * H, 1) if box else round(ol, 1)
    head = (f"[Script Info]\nScriptType: v4.00+\nPlayResX: {W}\nPlayResY: {H}\nWrapStyle: 0\nScaledBorderAndShadow: yes\n\n[V4+ Styles]\n"
            "Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding\n"
            f"Style: Sub,{fam},{px},{ass_col(sb.get('color'))},{ass_col(sb.get('color'))},{ocol},{ass_col('#000000', 0x70)},{bold},{ital},0,0,100,100,0,0,{border},{outline},{round(sh, 1)},5,{round(W * .08)},{round(W * .08)},0,1\n\n"
            "[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n")
    X, Y = round(W * (sb.get("x") or .5)), round(H * (sb.get("y") or .72)); lines = []
    pri, hi = ass_col(sb.get("color")), ass_col(sb.get("hi") or "#FFD400")
    for e in sub_events(wds, sb, segs):
        txt = ""
        for i, pt in enumerate(e["parts"]):
            t = re.sub(r"[{}\\]", "", pt["t"]); sp = " " if i else ""
            if pt["st"] == "off": txt += f"{sp}{{\\alpha&HFF&}}{t}"
            elif pt["st"] == "cur":
                fx = "\\alpha&HFF&\\t(0,90,\\alpha&H00&)" if sb.get("reveal") == "build" else ""
                if sb.get("hl"): fx += f"\\1c{hi}\\fscx112\\fscy112\\t(0,90,\\fscx100\\fscy100)"
                txt += f"{sp}{{\\alpha&H00&\\1c{pri}{fx}}}{t}"
            else: txt += f"{sp}{{\\alpha&H00&\\1c{pri}\\fscx100\\fscy100}}{t}"
        lines.append(f"Dialogue: 0,{ass_time(e['s'])},{ass_time(e['e'])},Sub,,0,0,0,,{{\\an5\\pos({X},{Y})" + ("\\fad(70,0)" if e["first"] else "") + "}" + txt)
    return head + "\n".join(lines) + "\n"


# ---------------------------------------------------------------- the ffmpeg graph (export and exact frame)
def esc(path): return str(path).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


def color_filter(c):
    """ffmpeg filters for the colour sliders (empty when everything is at its neutral value)."""
    f = []
    if abs(c["bright"]) > .001 or abs(c["contrast"] - 1) > .001 or abs(c["sat"] - 1) > .001:
        f.append(f"eq=brightness={c['bright']:.3f}:contrast={c['contrast']:.3f}:saturation={c['sat']:.3f}")
    if abs(c["warm"]) > .001:
        w = c["warm"] * .25; f.append(f"colorbalance=rs={w:.3f}:rm={w:.3f}:rh={w:.3f}:bs={-w:.3f}:bm={-w:.3f}:bh={-w:.3f}")
    return ",".join(f)


FX_KINDS = {"vignette": "Vignette", "blur": "Edge blur", "chroma": "Edge color fringe", "distort": "Edge distortion"}


def edge_mask(W, H, size):
    """A grey picture: black in the middle, white at the edges (size = how far in the white reaches). Made once, then reused."""
    f = CACHE / f"edge-{W}x{H}-{round(size * 100)}.png"
    if not f.exists():
        import numpy as np; from PIL import Image
        CACHE.mkdir(parents=True, exist_ok=True)
        y, x = np.mgrid[0:H, 0:W]; x = (x + .5) / W * 2 - 1; y = (y + .5) / H * 2 - 1
        t = np.clip((np.sqrt(x * x + y * y) / 1.41421 - (1 - size)) / max(1e-3, size), 0, 1); t = t * t * (3 - 2 * t)
        Image.fromarray((t * 255).astype("uint8"), "L").save(f)
    return f


def fx_filters(L, src, out, W, H, ins, n):
    """Filter text turning picture [src] into [out] with one edge effect. Adds the edge mask as an extra input when needed (n = last input number)."""
    kind, s = L.get("kind"), min(1.0, max(0.0, float(L.get("strength", .6)))); size = min(1.0, max(.1, float(L.get("size", .6)))); o = out
    if kind == "vignette": return f"[{src}]vignette=angle={math.pi / 2 - s * (math.pi / 2 - math.pi / 10):.4f}[{o}]", n
    if kind == "distort": return f"[{src}]lenscorrection=k1={-.12 * s:.4f}:k2={-.25 * s:.4f}:i=bilinear[{o}]", n
    if kind == "chroma":
        k = .05 * s  # red is pulled outward twice as far as green, blue stays: coloured fringes that grow toward the edges
        return (f"[{src}]format=gbrp,extractplanes=r+g+b[{o}r][{o}g][{o}b];[{o}g]lenscorrection=k2={-k:.4f}:i=bilinear[{o}g2];[{o}r]lenscorrection=k2={-2 * k:.4f}:i=bilinear[{o}r2];"
                f"[{o}g2][{o}b][{o}r2]mergeplanes=0x001020:gbrp,format=yuv420p[{o}]"), n
    if kind == "blur":
        ins += ["-loop", "1", "-i", str(edge_mask(W, H, size))]; n += 1
        return (f"[{src}]format=gbrp,split[{o}a][{o}b];[{o}b]gblur=sigma={max(1.0, s * .02 * H):.1f}:steps=2[{o}c];[{n}:v]format=gbrp[{o}m];"
                f"[{o}a][{o}c][{o}m]maskedmerge,format=yuv420p[{o}]"), n
    return f"[{src}]null[{o}]", n


TIMED_FX = {"flash": "Flash", "lensblur": "Lens blur", "burn": "Film burn", "shake": "Shake", "zoomin": "Smooth zoom in", "zoomout": "Smooth zoom out"}
FX_KINDS.update(TIMED_FX)
FX_LEN = {"flash": .4, "lensblur": 1.0, "burn": 1.2, "shake": 1.0, "zoomin": 2.0, "zoomout": 2.0}  # default length in seconds when added


def fx_timed(L, src, out, wins, W, H, fps):
    """Effects that play over a stretch of time (transitions, shake, zoom). Filter text turning [src] into [out].
    Times are exported seconds: the effect runs from A to B (the layer's first and last visible moment)."""
    kind, s = L.get("kind"), min(1.0, max(0.0, float(L.get("strength", .6))))
    A, B = wins[0][0], wins[-1][1]; D = max(.05, B - A); en = visible_during(wins); o = out
    pe = f"min(1,max(0,(t-{A:.3f})/{D:.3f}))"; ease = f"({pe}*{pe}*(3-2*{pe}))"
    mid = f"[{src}]split[{o}k][{o}s];[{o}s]trim=start={A:.3f}:end={B:.3f},setpts=PTS-STARTPTS+{A:.3f}/TB"
    back = f"[{o}k][{o}z]overlay=eof_action=pass:enable='{en}'[{o}]"

    def fade(tv, quick_in):  # opacity of the effect: eases out over the second half (slow at the end), optionally a quick fade in
        q = f"min(1,max(0,({tv}-{A:.3f})/{D:.3f}))"; x = f"min(1,max(0,({q}-.5)*2))"
        return f"{'min(1,2*' + q + ')*' if quick_in else ''}(1-{x})*(1-{x})"
    geq = lambda a: f"format=yuva444p,geq=lum='lum(X,Y)':cb='cb(X,Y)':cr='cr(X,Y)':a='255*{a}'"
    if kind == "flash":  # a white sheet that pops in fast and fades out slowly
        return (f"color=c=white:s={W}x{H}:r={fps:g}:d={D + .2:.3f},format=yuva420p,colorchannelmixer=aa={max(.05, s):.2f},fade=t=in:st=0:d={D * .15:.3f}:alpha=1,"
                f"fade=t=out:st={D * .15:.3f}:d={D * .85:.3f}:alpha=1,setpts=PTS+{A:.3f}/TB[{o}f];[{src}][{o}f]overlay=eof_action=pass:enable='{en}'[{o}]")
    if kind == "lensblur":  # blur builds to the middle of the layer, then clears
        return f"{mid},gblur=sigma={max(2.0, s * .03 * H):.1f}:steps=2,{geq(fade('T', True))}[{o}z];{back}"
    if kind == "burn":  # orange-yellow light leak, mixed in with 'screen' so black adds nothing
        return (f"gradients=s={max(2, W // 4)}x{max(2, H // 4)}:r={fps:g}:d={D + .2:.3f}:c0=0xff2200:c1=0xff9a1a:c2=0xffe38a:c3=0x1a0000:nb_colors=4:type=spiral:speed=.35:seed=7,scale={W}:{H}:flags=bilinear,"
                f"noise=alls=22:allf=t,format=yuv420p,fade=t=in:st=0:d={D * .35:.3f},fade=t=out:st={D * .4:.3f}:d={D * .6:.3f},colorlevels=rimax={.5 + .5 * s:.2f}:gimax={.5 + .5 * s:.2f}:bimax={.5 + .5 * s:.2f}[{o}b];"
                f"[{src}]split[{o}k][{o}s];[{o}s]trim=start={A:.3f}:end={B:.3f},setpts=PTS-STARTPTS[{o}w];[{o}b][{o}w]blend=all_mode=screen:shortest=1,setpts=PTS+{A:.3f}/TB[{o}z];{back}")
    if kind == "shake":  # the picture is a little bigger and jitters around inside the frame
        am = .03 * max(.05, s); k = 1 + 2 * am * 2.0; sw, sh = int(W * k) // 2 * 2, int(H * k) // 2 * 2
        dx = f"{am * W:.1f}*(sin(47*t)+.6*sin(91*t+1))"; dy = f"{am * W:.1f}*(cos(53*t)+.5*sin(83*t+2))"
        return f"{mid},scale={sw}:{sh},crop={W}:{H}:x='(iw-ow)/2+{dx}':y='(ih-oh)/2+{dy}',{geq(fade('T', False))}[{o}z];{back}"
    if kind in ("zoomin", "zoomout"):
        m = .35 * max(.05, s); z = f"(1+{m:.3f}*{ease})" if kind == "zoomin" else f"(1+{m:.3f}*(1-{ease}))"
        # scale() only takes whole pixels, so the zoom used to move in 2 px steps that stall and jump (the shaking).
        # Work at 2x in 4:4:4 (steps become 0.5 px, chroma doesn't snap) and shrink back.
        # crop's own (iw-ow)/2 uses the size the picture had at the first frame, not the current one, so the view drifted off centre and
        # back (the zig-zag). Give crop the centre offsets from the same size formula the scale uses.
        zw, zh = f"trunc({2 * W}*{z})", f"trunc({2 * H}*{z})"
        return (f"{mid},format=yuv444p,scale=w='{zw}':h='{zh}':eval=frame:flags=bicubic,"
                f"crop={2 * W}:{2 * H}:x='({zw}-{2 * W})/2':y='({zh}-{2 * H})/2',scale={W}:{H}:flags=bicubic,format=yuv420p[{o}z];{back}")
    return f"[{src}]null[{o}]"


BLEND = {"screen": "screen", "add": "addition", "lighten": "lighten", "multiply": "multiply", "darken": "darken"}  # layer blend modes (ffmpeg blend filter names)


def audio_filter(a):
    """The main sound's clean-up and volume (dB), or '' when nothing is asked."""
    a = a or {}; f = []
    if a.get("clean"): f.append("highpass=f=80,afftdn=nr=14:nf=-35")
    g = float(a.get("gain") or 0)
    if abs(g) > .05: f.append(f"volume={g:.1f}dB")
    if g > 0: f.append("alimiter=limit=0.95")
    return ",".join(f)


def find_silences(src, db=-35, minlen=.4):
    """Silent stretches (start, end) in the source's own seconds."""
    r = subprocess.run(["ffmpeg", "-v", "info", "-nostats", "-i", str(src), "-vn", "-af", f"silencedetect=noise={db}dB:d={minlen}", "-f", "null", "-"], capture_output=True, text=True)
    st = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", r.stderr)]; en = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
    return [(max(0, a), b) for a, b in zip(st, en)]


def cut_silences(p, db=-35, minlen=.4, keep=.12):
    """The kept pieces with the silent stretches taken out; `keep` seconds of breathing room stay on each side."""
    sil = [(a + keep, b - keep) for a, b in find_silences(p["source"], db, minlen) if b - a > 2 * keep + .05]
    out = []
    for s, e in merged(p["segs"]):
        cur = s
        for a, b in sil:
            if b <= cur or a >= e: continue
            if a > cur: out.append([cur, a])
            cur = max(cur, b)
        if e > cur: out.append([cur, e])
    return [[round(a, 3), round(b, 3)] for a, b in out if b - a >= .15]


def render_layers(p):
    """Expand each timeline template instance into a contiguous group for the compositor."""
    layers = []
    for layer in p["layers"]:
        if layer["type"] != "template":
            layers.append(layer)
            continue
        if layer.get("off"):
            continue
        spans = [(max(a, layer["t0"]), min(b, layer["t1"])) for a, b in p["segs"]
                 if min(b, layer["t1"]) > max(a, layer["t0"])]
        duration = sum(b - a for a, b in spans)

        def source_at(offset, end=False):
            for a, b in spans:
                size = b - a
                if offset < size or (end and offset <= size + 1e-8):
                    return min(b, a + offset)
                offset -= size
            return spans[-1][1]

        def end_for(piece):
            return duration if piece.get("type") != "sound" and piece["rt1"] >= layer["length"] else min(duration, piece["rt1"])

        for piece in layer["pieces"]:
            start, stop = piece["rt0"], end_for(piece)
            if piece.get("off") or start >= stop:
                continue
<<<<<<< HEAD
            if piece.get("sound"):
                stop = min(stop, piece["rt1"], start + piece["sound"]["duration"] - piece.get("sourceOffset", 0))
                if stop > start:
                    layers.append({**piece, "type":"sound", "path":str(creation_media.asset_path(piece["sound"]["asset"])),
                                   "t0":source_at(start), "t1":source_at(stop, end=True), "mute":layer.get("mute") or piece.get("mute")})
=======
            if piece.get("type") == "sound":
                layers.append({**piece, "t0": source_at(start), "t1": source_at(stop, end=True),
                               "row": layer.get("row"), "mute": layer.get("mute") or piece.get("mute")})
>>>>>>> 378e9d3
                continue
            layers.append({**piece, "type": "motion", "t0": source_at(start), "t1": source_at(stop, end=True),
                           "row": layer.get("row"), "mute": layer.get("mute") or piece.get("mute"),
                           "stickChain": parent_chain(piece, layer["pieces"], end_for=end_for),
                           "stickShift": [layer.get("x", .5) - .5, layer.get("y", .5) - .5],
                           "x": piece.get("x", .5) + layer.get("x", .5) - .5,
                           "y": piece.get("y", .5) + layer.get("y", .5) - .5})
    return layers


def visible_during(wins):
    # Compare in microseconds so a frame on a fractional-FPS end boundary is excluded.
    return "+".join(f"gte(round(t*1e6),{round(a*1e6)})*lt(round(t*1e6),{round(b*1e6)})" for a, b in wins)


def build_cmd(d, p, audio=True):
    """ffmpeg command (without the output part): the kept pieces joined, colour, B-roll, then pictures and text, then subtitles on top."""
    p = {**p, "layers": render_layers(p)}
    W, H, segs = p["width"], p["height"], merged(p["segs"]); src = p["source"]
    ins, fc, n = ["-i", src], [], 0
    mv = bool(p.get("mute_video")); ha = audio and not mv and has_audio(src); amap = []
    if len(segs) == 1 and segs[0][0] <= .01 and segs[0][1] >= p["duration"] - .05:
        cur = "0:v"; amap = ["-map", "0:a?"] if audio and not mv else []
    else:
        for i, (s, e) in enumerate(segs):
            fc.append(f"[0:v]trim=start={s:.3f}:end={e:.3f},setpts=PTS-STARTPTS[v{i}]")
            if ha: fc.append(f"[0:a]atrim=start={s:.3f}:end={e:.3f},asetpts=PTS-STARTPTS[a{i}]")
        fc.append("".join(f"[v{i}]" + (f"[a{i}]" if ha else "") for i in range(len(segs))) + f"concat=n={len(segs)}:v=1:a={int(ha)}[vc]" + ("[ac]" if ha else ""))
        cur = "vc"; amap = ["-map", "[ac]"] if ha else []
    af = audio_filter(p.get("audio"))
    if ha and af:  # cleaner / louder main sound
        fc.append(f"[{'ac' if len(amap) == 2 and amap[1] == '[ac]' else '0:a'}]{af}[mx]"); amap = ["-map", "[mx]"]
    cf = color_filter(p["color"])
    if cf: fc.append(f"[{cur}]{cf}[cg]"); cur = "cg"
    order = sorted([L for L in p["layers"] if L["type"] == "broll"], key=lambda L: L.get("track", 1))
    order += [L for L in p["layers"] if L["type"] == "fx"] + [L for L in p["layers"] if L["type"] not in ("broll", "fx")]  # effects sit on top of the picture and B-roll, under text and pictures
    if p["layers"] and all(isinstance(L.get("row"), (int, float)) for L in p["layers"]):  # rows decide the stacking: a higher row sits on top, effects included
        # like Premiere: a higher row sits on top, and an effect acts on everything composited before it (the rows under it), text animations included
        order = [L for _, L in sorted(enumerate(p["layers"]), key=lambda x: (x[1]["row"], x[0]))]
    total = sum(e - s for s, e in segs); mclips = motion_clips(p); aud = []
    for L in order:
        n = ins.count("-i") - 1
        if L.get("off"): continue
        wins = windows(L["t0"], L["t1"], segs)
        if not wins: continue
        if L["type"] == "sound":  # a sound effect: plays from its start, cut at its end, mixed with the main sound below
<<<<<<< HEAD
            if not audio or L.get("mute") or not Path(L["path"]).is_file(): continue
            ins += ["-ss", str(L.get("sourceOffset", 0)), "-i", L["path"]]; n += 1; ln = wins[-1][1] - wins[0][0]
            fc.append(f"[{n}:a]atrim=0:{ln:.3f},asetpts=PTS-STARTPTS,volume={float(L.get('vol', 1)):.3f},adelay={round(wins[0][0] * 1000)}:all=1[a{n}]"); aud.append(f"a{n}")
=======
            if not audio or L.get("mute"): continue
            file = creation_sound.asset_path(L["sound"]["asset"]) if L.get("sound") else Path(L["path"])
            if not file.is_file(): continue
            ins += ["-i", str(file)]; n += 1
            fc.append(creation_sound.filter_audio(n, float(L.get("in", 0)), wins[-1][1] - wins[0][0],
                                                  wins[0][0], float(L.get("vol", 1)), f"a{n}",
                                                  L.get("fadeIn", 0), L.get("fadeOut", 0)))
            aud.append(f"a{n}")
>>>>>>> 378e9d3
            continue
        if L["type"] == "fx":
            if L.get("off"): continue
            tag = f"x{len(fc)}"
            if L.get("kind") in TIMED_FX: fc.append(fx_timed(L, cur, tag, wins, W, H, p.get("fps") or 30)); cur = tag; continue
            whole = len(wins) == 1 and wins[0][0] <= 1e-6 and wins[0][1] >= total - 1e-6
            if whole:
                g, n = fx_filters(L, cur, tag, W, H, ins, n); fc.append(g); cur = tag
            else:
                g, n = fx_filters(L, f"{tag}s", tag, W, H, ins, n); en = visible_during(wins)
                fc += [f"[{cur}]split[{tag}k][{tag}s]", g, f"[{tag}k][{tag}]overlay=enable='{en}'[{tag}o]"]; cur = f"{tag}o"
            continue
        ox = oy = None; opts = ":shortest=1"
        if L["type"] == "motion" and id(L) in mclips:
            mdir, mm = mclips[id(L)]; ins += ["-framerate", str(mm["fps"]), "-start_number", "1", "-i", str(mdir / "%04d.png")]; n += 1; opts = ""  # the frames play once from where the layer starts, then the last one stays
            prep = f"[{n}:v]format=rgba,settb=AVTB,setpts=PTS-STARTPTS+{wins[0][0]:.3f}/TB[l{n}]"; ox, oy = L.get("x", .5) * W + mm["dx"], L.get("y", .5) * H + mm["dy"]
        elif L["type"] in ("text", "motion"):  # a motion layer whose animation was removed shows plain text
            f, w, h = render_text(L, W, H); ins += ["-loop", "1", "-i", str(f)]; n += 1; prep = f"[{n}:v]format=rgba[l{n}]"; ox, oy = L.get("x", .5) * W - w / 2, L.get("y", .5) * H - h / 2
        elif L["type"] == "screen":  # a plain solid rectangle (black / white screen), sized and placed like any layer
            sw, sh = max(2, round(float(L.get("w", 1)) * W) // 2 * 2), max(2, round(float(L.get("h", 1)) * H) // 2 * 2)
            ins += ["-f", "lavfi", "-i", f"color=c=0x{str(L.get('color') or '#000000').lstrip('#')[:6]}:s={sw}x{sh}:r={p.get('fps') or 30:g}:d={total + 1:.3f}"]; n += 1
            angle = math.radians(float(L.get("rot") or 0) % 360)
            turn = f",rotate={angle}:ow=ceil(rotw({angle})):oh=ceil(roth({angle})):c=none" if angle else ""
            prep = f"[{n}:v]format=rgba,colorchannelmixer=aa={min(1.0, max(0.0, float(L.get('op', 1)))):.3f}{turn},setpts=PTS-STARTPTS[l{n}]"
        elif L["type"] == "broll":
            if not Path(L["path"]).is_file(): continue
            ins += (["-c:v", "libvpx-vp9"] if L.get("alpha") else []) + ["-i", L["path"]]; n += 1; bw = L.get("w", 1); opts = ""; ln = wins[-1][1] - wins[0][0]
            fit = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}" if bw >= .999 else f"scale={round(bw * W) // 2 * 2}:-2"
            if bw >= .999 and abs(bw - 1) > .001: fit += f",scale={round(bw * W) // 2 * 2}:{round(bw * H) // 2 * 2}"
            prep = f"[{n}:v]trim=start={L.get('in', 0):.3f},setpts=PTS-STARTPTS+{wins[0][0]:.3f}/TB,{fit},setsar=1,format={'yuva420p' if L.get('alpha') else 'yuv420p'}[l{n}]"
            if audio and not L.get("mute") and has_audio(L["path"]):  # the B-roll clip's own sound, unless its track is muted
                fc.append(f"[{n}:a]atrim=start={L.get('in', 0):.3f}:duration={ln:.3f},asetpts=PTS-STARTPTS,volume={float(L.get('vol', 1)):.3f},adelay={round(wins[0][0] * 1000)}:all=1[a{n}]"); aud.append(f"a{n}")
        elif L["type"] == "transition":  # a ready-made overlay clip (black background, screen blend); its own sound plays with it
            if not Path(L["path"]).is_file(): continue
            ins += ["-i", L["path"]]; n += 1; bw = L.get("w", 1); opts = ""; ln = wins[-1][1] - wins[0][0]
            fit = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}" if bw >= .999 else f"scale={round(bw * W) // 2 * 2}:-2"
            prep = f"[{n}:v]trim=start=0:duration={ln:.3f},setpts=PTS-STARTPTS+{wins[0][0]:.3f}/TB,{fit},setsar=1,format=rgba[l{n}]"
            if audio and not L.get("mute") and has_audio(L["path"]):
                fc.append(f"[{n}:a]atrim=0:{ln:.3f},asetpts=PTS-STARTPTS,adelay={round(wins[0][0] * 1000)}:all=1[a{n}]"); aud.append(f"a{n}")
        else:
            if not Path(L["path"]).is_file(): continue
            ins += ["-loop", "1", "-i", L["path"]]; n += 1; prep = f"[{n}:v]format=rgba,scale={round(L.get('w', .4) * W) // 2 * 2}:-2[l{n}]"
        if L["type"] in ("motion", "transition") and audio and not L.get("mute") and L.get("sfx") and Path(L["sfx"]).is_file():
            start = wins[0][0] + float(L.get("sfx_at") or 0)
            available = wins[-1][1] - start
            length = min(float(L.get("sfx_len") or available), available)
            if length > 0:
                ins += ["-i", L["sfx"]]; sidx = ins.count("-i") - 1
                fc.append(f"[{sidx}:a]atrim=0:{length:.3f},asetpts=PTS-STARTPTS,volume={float(L.get('sfx_vol', 1)):.3f},adelay={round(start * 1000)}:all=1[a{sidx}s]")
                aud.append(f"a{sidx}s")
        en = visible_during(wins)
        if L["type"] in ("broll", "transition") and L.get("w", 1) >= .999 and (L["type"] == "transition" or (abs(L.get("w", 1) - 1) < .001 and abs(L.get("x", .5) - .5) < .001 and abs(L.get("y", .5) - .5) < .001)): pos = "x=0:y=0"
        else: pos = f"x={ox:.1f}:y={oy:.1f}" if ox is not None else f"x=W*{L.get('x', .5):.4f}-w/2:y=H*{L.get('y', .5):.4f}-h/2"
        mode = BLEND.get(L.get("blend", "screen" if L["type"] == "transition" else None)) if L["type"] != "broll" else None
        if mode:  # the layer is mixed with the picture under it (screen, multiply...): build it on a neutral canvas so the blend changes nothing outside the layer
            neutral = "white" if mode in ("multiply", "darken") else "black"
            fc += [prep, f"color=c={neutral}:s={W}x{H}:r={p.get('fps') or 30:g}:d={total:.3f},format=rgba[k{n}]", f"[k{n}][l{n}]overlay={pos}:enable='{en}'[c{n}]",
                   f"[{cur}]format=gbrp[b{n}]", f"[c{n}]format=gbrp[f{n}]", f"[b{n}][f{n}]blend=all_mode={mode}:shortest=1[m{n}]", f"[m{n}]format=yuv420p[o{n}]"]
            cur = f"o{n}"; continue
        fc += [prep, f"[{cur}][l{n}]overlay={pos}{opts}:enable='{en}'[o{n}]"]; cur = f"o{n}"
    if audio and aud:  # the main sound and every sound layer, mixed into one track
        main = {"[ac]": "ac", "0:a?": "0:a", "[mx]": "mx"}.get(amap[1]) if amap and ha else None
        labels = ([f"[{main}]"] if main else []) + [f"[{x}]" for x in aud]
        fc.append("".join(labels) + f"amix=inputs={len(labels)}:duration={'first' if main else 'longest'}:dropout_transition=0:normalize=0[am]"); amap = ["-map", "[am]"]
    sb, wds = p["subs"], words(d)
    if sb.get("on") and wds:
        CACHE.mkdir(parents=True, exist_ok=True); af = CACHE / f"subs-{hashlib.md5(str(d).encode()).hexdigest()[:10]}.ass"  # a path with no apostrophes: video folders often have them
        af.write_text(build_ass(p, sb, segs, wds), encoding="utf-8")
        fc.append(f"[{cur}]ass='{esc(af)}':fontsdir='{esc(settings()['fonts_dir'])}'[os]"); cur = "os"
    if cur == "0:v": fc.append(f"[{cur}]null[os]"); cur = "os"
    return ["ffmpeg", "-v", "error", "-nostats", "-y", *ins, "-filter_complex", ";".join(fc), "-map", f"[{cur}]", *amap, "-t", f"{sum(e - s for s, e in segs):.3f}"]


def frame(d, t):
    """One exact frame (what the export would show at second t), for the 'Exact frame' check."""
    p = load(d); segs = merged(p["segs"]); t = float(t); te = to_clip(t, segs)
    if te is None: te = next((to_clip(s, segs) for s, e in segs if s > t), 0.0)
    out = CACHE / f"frame-{hashlib.md5((str(d) + str(time.time())).encode()).hexdigest()[:8]}.png"; CACHE.mkdir(parents=True, exist_ok=True)
    cmd = build_cmd(d, p, audio=False) + ["-ss", f"{te:.3f}", "-frames:v", "1", str(out)]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode or not out.exists(): raise RuntimeError(r.stderr.decode(errors="replace")[-600:] or "ffmpeg failed")
    return out


def out_folder(d):
    """Where exports go: the folder chosen in Settings, or an `export` folder inside the project."""
    o = settings().get("out_dir") or ""; return Path(o) if o else d / "export"


def start_export(d):
    if JOBS.get(str(d), {}).get("export", {}).get("state") == "running": return
    p = load(d)
    def run():
        job(d, "export", state="running", pct=0, error=None); ex = out_folder(d); ex.mkdir(parents=True, exist_ok=True)
        dst = ex / f"{Path(p['source']).stem} - edited.mp4"; tmp = ex / "part.mp4"; dur = sum(e - s for s, e in merged(p["segs"]))
        try:
            motion_clips({**p, "layers": render_layers(p)}, lambda m: job(d, "export", step=m))
            for enc in (["-c:v", "h264_nvenc", "-cq", "19", "-preset", "p2"], ["-c:v", "libx264", "-crf", "18", "-preset", "fast"]):
                cmd = build_cmd(d, p) + [*enc, "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", "-progress", "pipe:1", str(tmp)]
                pr = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=0x08000000 if os.name == "nt" else 0); job(d, "export", proc=pr)
                for line in pr.stdout:
                    m = re.match(rb"out_time_us=(\d+)", line)
                    if m: job(d, "export", pct=min(99, round(int(m[1]) / 1e6 / dur * 100)))
                err = pr.stderr.read().decode(errors="replace")
                if pr.wait() == 0: break
                job(d, "export", log=err[-500:])
            else: raise RuntimeError(err[-600:])
            os.replace(tmp, dst); job(d, "export", state="done", pct=100, file=str(dst))
        except Exception as e: job(d, "export", state="error", error=str(e))
        finally: tmp.unlink(missing_ok=True)
    threading.Thread(target=run, daemon=True).start()


# ---------------------------------------------------------------- B-roll (list, thumbnails, light preview copies)
def brolls():
    bd = Path(settings()["broll_dir"]); out = []
    if bd.is_dir():
        for f in sorted(bd.rglob("*"), key=lambda x: str(x).lower()):
            if f.suffix.lower() in VID_EXT and f.is_file():
                rel = f.relative_to(bd); out.append({"path": str(f), "name": f.name, "folder": str(rel.parent) if str(rel.parent) != "." else ""})
            if len(out) >= 3000: break
    return out


def in_broll_dir(path):
    try: Path(path).resolve().relative_to(Path(settings()["broll_dir"]).resolve()); return True
    except Exception: return False


def clip_ok(d, path, allow_folder=True):
    """A video the page may ask for: inside the B-roll folder, or already used by this project."""
    f = Path(path)
    return f.suffix.lower() in VID_EXT and f.is_file() and ((allow_folder and in_broll_dir(f)) or str(f) in [L.get("path") for L in load(d)["layers"]])


SND_EXT = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".mp4", ".mov", ".webm", ".mkv"}


def sound_ok(d, path):
    """A sound the preview may play: a file in the Assets folder, or one already used by this project."""
    f = Path(path)
    if f.suffix.lower() not in SND_EXT or not f.is_file(): return False
    try: f.resolve().relative_to((HERE / "Assets").resolve()); return True
    except Exception: pass
    return any(str(f) in (L.get("path"), L.get("sfx")) or
               (L["type"] == "template" and any(str(f) == piece.get("sfx") for piece in L["pieces"]))
               for L in load(d)["layers"])


def clip_info(path):
    m = clip.probe(path); return {"dur": round(m["duration"], 2), "w": m["width"], "h": m["height"]}


def cached(path, kind, ext, make):
    f = Path(path); key = hashlib.md5(f"{f}|{f.stat().st_mtime_ns}|{kind}".encode()).hexdigest()[:16]; out = CACHE / f"{kind}-{key}.{ext}"
    with LOCK: lock = _MAKE.setdefault(str(out), threading.Lock())
    with lock:
        if not out.exists():
            CACHE.mkdir(parents=True, exist_ok=True); tmp = out.with_name("tmp-" + out.name); make(f, tmp); os.replace(tmp, out)
    return out


_MAKE = {}


def thumb(path):
    def make(f, tmp):
        for ss in ("0.5", "0"):
            r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", ss, "-i", str(f), "-frames:v", "1", "-vf", "scale=180:-2", "-q:v", "5", str(tmp)], capture_output=True)
            if r.returncode == 0 and tmp.exists(): return
        raise RuntimeError("no thumbnail")
    return cached(path, "th", "jpg", make)


WAVE = {}


def wave(src, rate=50):
    """Loudness (0-100) of the source sound, `rate` values per second, for the timeline's wave picture."""
    import numpy as np
    key = (src, os.path.getmtime(src))
    if key not in WAVE:
        r = subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-vn", "-ac", "1", "-ar", "4000", "-f", "s16le", "-"], capture_output=True)
        a = np.abs(np.frombuffer(r.stdout, dtype=np.int16).astype(np.float32)) / 32768; n = 4000 // rate; a = a[:len(a) // n * n].reshape(-1, n).max(axis=1)
        WAVE[key] = [int(round(min(1, v * 1.4) * 100)) for v in a]
    return WAVE[key]


RMBG = {}
RMBG_DIR = Path(r"D:\Tools\removebg")


def start_rmbg(d, f, start, end):
    """Cut [start, end] of a video and run the background remover on only that piece, in the background. Poll /api/ed/rmbgstatus."""
    py = RMBG_DIR / "venv" / "Scripts" / "python.exe"
    if not py.is_file(): return {"state": "error", "error": "The background remover is not at D:\\Tools\\removebg"}
    jid = hashlib.md5(f"{f}{start}{end}{time.time()}".encode()).hexdigest()[:10]; RMBG[jid] = {"state": "working", "id": jid, "note": "Cutting the piece…"}
    out_dir = d / "nobg"; out_dir.mkdir(exist_ok=True); stem = re.sub(r"[^\w-]+", "_", f.stem)[:30] + f"_{round(start * 100)}_{round(end * 100)}"

    def run():
        try:
            cut = out_dir / f"{stem}.mp4"; res = out_dir / f"{stem}_nobg.webm"
            if not res.is_file():
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{start:.3f}", "-t", f"{end - start:.3f}", "-i", str(f), "-an", "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", str(cut)], check=True, capture_output=True)
                RMBG[jid]["note"] = "Removing the background (about 5 frames a second, so be patient)…"
                r = subprocess.run([str(py), str(RMBG_DIR / "removebg.py"), str(cut), "--format", "webm"], capture_output=True, text=True, cwd=str(RMBG_DIR))
                if not res.is_file(): raise RuntimeError((r.stderr or r.stdout)[-300:] or "the remover made no file")
                cut.unlink(missing_ok=True)
            RMBG[jid].update({"state": "done", "path": str(res)})
        except Exception as e: RMBG[jid].update({"state": "error", "error": str(e)[:300]})
    threading.Thread(target=run, daemon=True).start()
    return RMBG[jid]


def broll_proxy(path):
    """A small, quick-to-seek, silent copy of a B-roll clip for the page to play."""
    def make(f, tmp):
        tail = ["-vf", "scale='if(gt(iw,ih),960,540)':-2", "-g", "15", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(tmp)]
        try: subprocess.run(["ffmpeg", "-v", "error", "-y", "-hwaccel", "cuda", "-i", str(f), "-c:v", "h264_nvenc", "-preset", "p4", "-cq", "21", *tail], check=True, capture_output=True)
        except Exception: subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(f), "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", *tail], check=True, capture_output=True)
    return cached(path, "bpa", "mp4", make)


# ---------------------------------------------------------------- native file dialogs
def pick(kind, start=""):
    ft = {"video": "[('Video', '*.mp4 *.mov *.mkv *.m4v *.webm')]", "image": "[('Images', '*.png *.jpg *.jpeg *.webp *.gif')]", "clip": "[('Video', '*.mp4 *.mov *.mkv *.m4v *.webm *.avi')]",
          "transition": "[('Video', '*.mp4 *.mov *.webm *.mkv')]", "sound": "[('Audio', '*.mp3 *.wav *.m4a *.aac *.ogg')]"}.get(kind)
    ini = start or {"image": settings()["image_dir"], "clip": settings()["broll_dir"], "transition": str(HERE / "Assets" / "sfx"), "sound": str(HERE / "Assets" / "Transitions")}.get(kind, "")
    ask = f"f.askdirectory(initialdir={ini!r} or None)" if kind == "folder" else f"f.askopenfilename(filetypes={ft}, initialdir={ini!r} or None)"
    code = f"import tkinter as t, tkinter.filedialog as f\nr = t.Tk(); r.withdraw(); r.attributes('-topmost', True)\nprint({ask})"
    return {"path": os.path.normpath(result) if (result := subprocess.check_output([sys.executable, "-c", code], text=True).strip()) else ""}


# ---------------------------------------------------------------- HTTP (called by server.py)
def serve_file(h, f, ctype):
    size = f.stat().st_size; m = re.match(r"bytes=(\d*)-(\d*)", h.headers.get("Range", ""))
    s = int(m[1]) if m and m[1] else 0; e = min(int(m[2]), size - 1) if m and m[2] else size - 1
    if m and not m[1] and m[2]: s, e = max(0, size - int(m[2])), size - 1
    if s > e or s >= size: h.send_response(416); h.send_header("Content-Range", f"bytes */{size}"); h.end_headers(); return
    h.send_response(206 if m else 200); h.send_header("Content-Type", ctype); h.send_header("Accept-Ranges", "bytes"); h.send_header("Content-Length", str(e - s + 1))
    if m: h.send_header("Content-Range", f"bytes {s}-{e}/{size}")
    h.end_headers()
    try:
        with open(f, "rb") as fh:
            fh.seek(s); left = e - s + 1
            while left > 0:
                buf = fh.read(min(1 << 20, left))
                if not buf: break
                h.wfile.write(buf); left -= len(buf)
    except (ConnectionError, OSError): pass


def get(h, path, q):
    if path == "/editor": return h.send(200, (HERE / "editor.html").read_bytes(), "text/html; charset=utf-8")
    if path == "/api/ed/sfx-preview":
        folder = settings().get("sfx_dir")
        if not folder or folder != q.get("folder"): raise ValueError("The SFX folder changed. Refresh the list.")
        source = creation_sound.source_path(folder, q["file"])
        wav = cached(source, "sfx-preview", "wav", creation_sound.decode_audio)
        return serve_file(h, wav, "audio/wav")
    if path == "/api/ed/sfx-asset":
        return serve_file(h, creation_sound.asset_path(q.get("id")), "audio/wav")
    if path == "/api/ed/sfx-folder":
        return h.send(200, creation_sound.list_folder(settings().get("sfx_dir")))
    if path == "/api/ed/media":
        asset = creation_media.asset_path(q.get("id"))
        return serve_file(h, asset, "image/png" if asset.suffix == ".png" else "audio/wav" if asset.suffix == ".wav" else "video/webm")
    if path == "/api/ed/sfxfolder":
        folder = settings().get("sfx_dir", "")
        return h.send(200, {"folder":folder, "files":creation_media.sound_files(folder)})
    if path == "/api/ed/recent":
        out = []
        for x in settings()["recent"]:
            try: p = load(Path(x)); out.append({"proj": x, "name": Path(p["source"]).name, "source": p["source"]})
            except Exception: pass
        return h.send(200, out)
    if path == "/api/ed/fonts":
        available = fonts(include_variable=True)
        return h.send(200, {"fonts": available, "motionFonts": available, "presets": PRESETS, "settings": settings()})
    if path == "/api/ed/mocore": return serve_file(h, HERE / "vendor" / "motion-core.js", "text/javascript")
    if path == "/api/ed/ffx": return serve_file(h, HERE / "vendor" / "ffx-presets.js", "text/javascript")
    if path == "/api/ed/scenecore": return serve_file(h, HERE / "vendor" / "scene-core.js", "text/javascript")
    if path == "/api/ed/uikit": return serve_file(h, HERE / "vendor" / "ui-kit.js", "text/javascript")
    if path == "/api/ed/customease": return serve_file(h, HERE / "vendor" / "CustomEase.min.js", "text/javascript")
    if path == "/api/ed/player": return serve_file(h, HERE / "vendor" / "motion-player.js", "text/javascript")
    if path == "/api/ed/gsap": return serve_file(h, HERE / "vendor" / "gsap.min.js", "text/javascript")
    if path == "/api/ed/motionlib": return h.send(200, {"items": motion_lib(), "defaults": MOTION_DEFAULT,
        "paths": {k: str(p.resolve()) for k, p in (("folder", HERE / "templates"), ("motion", MOTION_FILE), ("stacks", STACK_FILE), ("picks", PICK_FILE))}})
    if path == "/api/ed/stacks": return h.send(200, {"items": stack_lib()})
    if path == "/api/ed/mylib": return h.send(200, {"items": pick_lib()})
    if path == "/api/ed/fontfile":
        f = font_path(q.get("f")); return serve_file(h, f, "font/otf" if f.suffix.lower() == ".otf" else "font/ttf")
    d = check(q.get("proj", ""))
    if path == "/api/ed/state": return h.send(200, {"project": load(d), "status": status(d)})
    if path == "/api/ed/status": return h.send(200, status(d))
    if path == "/api/ed/words": return h.send(200, words(d))
    if path == "/api/ed/mkproxy": start_proxy(d, load(d)); return h.send(200, {"ok": True})
    if path == "/api/ed/video":
        if q.get("src") == "orig":  # the original, as the livestream cut tool does; the page falls back to the proxy if the browser cannot decode it
            f = Path(load(d)["source"]); return serve_file(h, f, "video/mp4") if f.is_file() else h.send(404, {"error": "source video not found"})
        f = d / PROXY
        return serve_file(h, f, "video/mp4") if f.exists() else h.send(404, {"error": "preview video is still being made"})
    if path == "/api/ed/textpng":
        p = load(d); f, w, hh = render_text(json.loads(q["spec"]), p["width"], p["height"]); return h.send(200, f.read_bytes(), "image/png")
    if path == "/api/ed/textsize":
        p = load(d); f, w, hh = render_text(json.loads(q["spec"]), p["width"], p["height"]); return h.send(200, {"w": w, "h": hh})
    if path == "/api/ed/file":
        f = Path(q["path"])
        if str(f) not in [L.get("path") for L in load(d)["layers"]] or f.suffix.lower() not in IMG_EXT or not f.is_file(): return h.send(403, {"error": "not an image of this project"})
        return h.send(200, f.read_bytes(), "image/" + f.suffix.lower().lstrip(".").replace("jpg", "jpeg"))
    if path == "/api/ed/frame": return h.send(200, frame(d, q.get("t", 0)).read_bytes(), "image/png")
    if path == "/api/ed/brolls": return h.send(200, {"dir": settings()["broll_dir"], "clips": brolls()})
    if path == "/api/ed/thumb":
        if not (in_broll_dir(q["path"]) and clip_ok(d, q["path"])): return h.send(403, {"error": "not in the B-roll folder"})
        return h.send(200, thumb(q["path"]).read_bytes(), "image/jpeg")
    if path == "/api/ed/brollvideo":
        if not clip_ok(d, q["path"]): return h.send(403, {"error": "not a clip of this project"})
        if q["path"].lower().endswith(".webm"): return serve_file(h, Path(q["path"]), "video/webm")  # background-removed clips keep their see-through video
        return serve_file(h, broll_proxy(q["path"]), "video/mp4")
    if path == "/api/ed/sound":  # the original file, so the preview can play its sound
        if not sound_ok(d, q["path"]): return h.send(403, {"error": "not a sound of this project"})
        return serve_file(h, Path(q["path"]), "audio/mpeg" if q["path"].lower().endswith(".mp3") else "application/octet-stream")
    if path == "/api/ed/translib": return h.send(200, {"items": trans_lib()})
    if path == "/api/ed/rmbgstatus": return h.send(200, RMBG.get(q.get("id"), {"state": "unknown"}))
    if path == "/api/ed/wave": return h.send(200, {"rate": 50, "peaks": wave(load(d)["source"])})
    if path == "/api/ed/exportstatus": return h.send(200, status(d))
    h.send(404, {"error": "not found"})


def post(h, path, b):
    if path == "/api/ed/sfx-folder":
        folder = Path(b["folder"]).expanduser()
        if not folder.is_dir(): raise ValueError("Choose an existing SFX folder.")
        cfg = settings()
        cfg["sfx_dir"] = str(folder.resolve())
        save_settings(cfg)
        return h.send(200, creation_sound.list_folder(cfg["sfx_dir"]))
    if path == "/api/ed/delete-template-folder":
        delete_template_folder(b["kind"], b.get("name"), b["ids"])
        return h.send(200, {"ok": True})
    if path == "/api/ed/import-sfx":
        folder = settings().get("sfx_dir")
        if not folder or folder != b.get("folder"): raise ValueError("The SFX folder changed. Refresh the list.")
        return h.send(200, creation_sound.import_sound(folder, b["file"]))
    if path == "/api/ed/savepick": return h.send(200, {"items": save_one_pick(b["item"], b.get("previous"))})
    if path == "/api/ed/importfont": return h.send(200, import_font(b["name"], b["data"]))
    if path == "/api/ed/template-code":
        with TEMPLATE_LOCK:
            item = folder_templates().get(b.get("id"))
            if not item: return h.send(404, {"error": "The template file is missing. Reload the library."})
            target = Path(item["sourcePath"])
            if target.parent != (HERE / "templates").resolve(): return h.send(400, {"error": "The template file is outside the templates folder."})
            if item["fileVersion"] != b.get("fileVersion"): return h.send(409, {"error": "The file changed on disk. Reload it before saving."})
            code = b.get("code")
            name = " ".join(str(b.get("name") or "").split())[:60]
            if not isinstance(code, str) or not code.strip() or len(code) > 3000000 or not name:
                return h.send(400, {"error": "Enter a name and JavaScript code (up to 3 million characters)."})
            if name != item["name"]:
                header = re.compile(r"^//\s*Name:[^\n]*", re.M | re.I)
                code = header.sub(lambda _: "// Name: " + name, code, count=1) if header.search(code) else "// Name: " + name + "\n" + code
            write_template_text(target, code)
            return h.send(200, {"items": motion_lib()})
    if path == "/api/ed/sfxfolder":
        s = settings()
        folder = pick("folder", s.get("sfx_dir", ""))["path"]
        if folder:
            s["sfx_dir"] = folder
            save_settings(s)
        folder = s.get("sfx_dir", "")
        return h.send(200, {"folder":folder, "files":creation_media.sound_files(folder)})
    if path == "/api/ed/importsound":
        folder = settings().get("sfx_dir", "")
        if b["folder"] != folder:
            raise ValueError("The SFX folder changed. Select the sound again.")
        return h.send(200, creation_media.import_sound(folder, b["name"]))
    if path == "/api/ed/pick": return h.send(200, pick(b.get("kind", "video"), b.get("start", "")))
    if path == "/api/ed/open": return h.send(200, {"proj": open_video(b["video"])})
    if path == "/api/ed/motionlib": return h.send(200, {"items": save_motion_lib(b.get("items"))})
    if path == "/api/ed/translib": return h.send(200, {"items": save_trans_lib(b.get("items"))})
    if path == "/api/ed/stacks": return h.send(200, {"items": save_stack_lib(b.get("items"))})
    if path == "/api/ed/mylib": return h.send(200, {"items": save_pick_lib(b.get("items"), b.get("previous"))})
    if path == "/api/ed/settings":
        s = settings(); s.update({k: b[k] for k in ("fonts_dir", "image_dir", "broll_dir") if b.get(k)})
        if "out_dir" in b: s["out_dir"] = b["out_dir"] or ""
        save_settings(s); _FONTS.clear(); return h.send(200, s)
    d = check(b.get("proj", ""))
    if path == "/api/ed/words":
        if isinstance(b.get("words"), list):
            out = []
            for x in b["words"]:
                if not isinstance(x, (list, tuple)) or len(x) < 3: return h.send(400, {"error": "Each word needs its text, start and end"})
                out.append([str(x[0]), round(float(x[1]), 3), round(float(x[2]), 3)])
            (d / "words.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
            return h.send(200, {"words": len(out)})
        return h.send(200, words(d))
    if path == "/api/ed/clipinfo":
        f = Path(b["path"])
        if f.suffix.lower() not in VID_EXT or not f.is_file(): return h.send(400, {"error": "That is not a video file"})
        return h.send(200, clip_info(f))
    if path == "/api/ed/save": return h.send(200, {"ok": True, "project": save(d, b["project"])})
    if path == "/api/ed/silence":
        p = load(d); return h.send(200, {"segs": cut_silences(p, float(b.get("db", -35)), float(b.get("min", .4)))})
    if path == "/api/ed/rmbg":
        f = Path(b["path"]); p = load(d)
        if f.suffix.lower() not in VID_EXT or not f.is_file() or (str(f) != p["source"] and not clip_ok(d, str(f))): return h.send(400, {"error": "That is not a video of this project"})
        return h.send(200, start_rmbg(d, f, float(b["start"]), float(b["end"])))
    if path == "/api/ed/transcribe": start_transcribe(d); return h.send(200, status(d))
    if path == "/api/ed/events":
        p = load(d); sg = clean_segs(b["segs"], p["duration"]) if b.get("segs") else p["segs"]
        return h.send(200, sub_events(words(d), b["subs"], [tuple(x) for x in sg]))
    if path == "/api/ed/export": start_export(d); return h.send(200, status(d))
    if path == "/api/ed/exportcancel":
        pr = JOBS.get(str(d), {}).get("export", {}).get("proc")
        if pr: pr.kill()
        return h.send(200, {})
    if path == "/api/ed/openfolder":
        last = (JOBS.get(str(d), {}).get("export", {}) or {}).get("file"); o = out_folder(d)
        if last and Path(last).exists(): subprocess.Popen(["explorer", f"/select,{last}"])
        else: o.mkdir(parents=True, exist_ok=True); os.startfile(str(o))
        return h.send(200, {})
    h.send(404, {"error": "not found"})
